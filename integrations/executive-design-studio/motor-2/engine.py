"""Local, editable scene renderer for EXECUTIVE DESIGN STUDIO.

The engine checks explicit defects and relationships. It does not grade aesthetic
excellence. Nothing in this module opens URLs, executes embedded content, or
contacts a service. Units are points on a 960 by 540 canvas.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import math
import os
from pathlib import Path

from PIL import Image, ImageOps, ImageStat
import pypdfium2 as pdf
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_AUTO_SIZE, MSO_ANCHOR
from pptx.oxml.xmlchemy import OxmlElement
from pptx.oxml.ns import qn
from pptx.util import Pt
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

W, H = 960, 540
VERSION = "2.1.0"


class QualityError(ValueError):
    """A critical scene defect prevents approval and final output."""


def _fonts():
    """Resolve real fonts without shipping proprietary font files."""
    configured = os.environ.get("EDS_FONTS")
    roots = ([Path(configured)] if configured else []) + [
        Path("C:/Windows/Fonts"), Path("/usr/share/fonts/truetype/dejavu"),
        Path("/usr/share/fonts/truetype/liberation2"),
    ]
    candidates = {
        "r": [("arial.ttf", "Arial"), ("DejaVuSans.ttf", "DejaVu Sans"),
              ("LiberationSans-Regular.ttf", "Liberation Sans")],
        "b": [("arialbd.ttf", "Arial"), ("DejaVuSans-Bold.ttf", "DejaVu Sans"),
              ("LiberationSans-Bold.ttf", "Liberation Sans")],
        "s": [("georgia.ttf", "Georgia"), ("DejaVuSerif.ttf", "DejaVu Serif"),
              ("LiberationSerif-Regular.ttf", "Liberation Serif")],
        "i": [("georgiai.ttf", "Georgia"), ("DejaVuSerif-Italic.ttf", "DejaVu Serif"),
              ("LiberationSerif-Italic.ttf", "Liberation Serif")],
    }
    fallbacks = {"r": "Helvetica", "b": "Helvetica-Bold",
                 "s": "Times-Roman", "i": "Times-Italic"}
    resolved = {}
    for key, choices in candidates.items():
        found = next(((root / file, family) for root in roots for file, family in choices
                      if (root / file).is_file()), None)
        if found:
            path, family = found
            registered = "EDS_" + key
            if registered not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(registered, str(path)))
            resolved[key] = {"pdf": registered, "family": family,
                             "file": str(path), "verified": True}
        else:
            # Built-in PDF fonts are explicit fallbacks. PowerPoint substitution
            # must still be checked in its own renderer before final delivery.
            resolved[key] = {"pdf": fallbacks[key], "family": "Arial" if key in "rb" else "Times New Roman",
                             "file": None, "verified": False}
    return resolved


FONTS = _fonts()


def _hex(value):
    value = str(value).lstrip("#").upper()
    if len(value) != 6 or any(c not in "0123456789ABCDEF" for c in value):
        raise ValueError("Expected a six-digit RGB color")
    return value


def _rgb(value):
    return RGBColor.from_string(_hex(value))


def _remove_theme_effects(shape):
    """Do not let the default Office theme add unrequested shadows/effects."""
    style = shape._element.find(qn("p:style"))
    if style is not None:
        shape._element.remove(style)
    properties = shape._element.find(qn("p:spPr"))
    if properties is not None and properties.find(qn("a:effectLst")) is None:
        properties.append(OxmlElement("a:effectLst"))


def contrast_ratio(first, second):
    def luminance(value):
        channels = [int(_hex(value)[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        channels = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in channels]
        return sum(v * weight for v, weight in zip(channels, (.2126, .7152, .0722)))
    a, b = sorted((luminance(first), luminance(second)))
    return (b + .05) / (a + .05)


def wrap(text, width, font, size):
    """Measure actual glyph widths; an overlong token is left for the fit gate."""
    result = []
    for row in str(text).split("\n"):
        line = ""
        for word in row.split():
            candidate = (line + " " + word).strip()
            if line and pdfmetrics.stringWidth(candidate, FONTS[font]["pdf"], size) > width:
                result.append(line)
                line = word
            else:
                line = candidate
        result.append(line)
    return result


class Page:
    def __init__(self, bg, notes="", relation="generic"):
        self.bg = _hex(bg)
        self.notes = str(notes)
        self.relation = relation
        self.ops = []
        self.audit = []
        self.text_regions = []
        self.nodes = {}
        self.edges = []
        self.metadata = {}
        self.reference_layout = None
        self.reference_tolerance = None

    def text(self, x, y, w, h, text, size, font, color, align="l", minimum=14, *, role="body", background=None):
        if not text:
            return
        if font not in FONTS:
            raise ValueError("Unknown font key")
        if min(w, h, size) <= 0:
            raise ValueError("Text dimensions and font size must be positive")
        initial = float(size)
        minimum = min(initial, float(minimum))
        size = initial
        while True:
            lines = wrap(text, w * .966, font, size)
            line_height = size * 1.18
            widest = max(pdfmetrics.stringWidth(line, FONTS[font]["pdf"], size) for line in lines)
            if len(lines) * line_height <= h + .5 and widest <= w * .98:
                break
            if size <= minimum:
                self.audit.append({"code": "OVERFLOW", "severity": "critical", "text": str(text)[:80]})
                break
            size = max(minimum, size - .5)
        if size < initial:
            self.audit.append({"code": "FIT", "severity": "note", "initial": initial, "actual": size,
                               "text": str(text)[:80]})
        self.text_regions.append({"box": [x, y, w, h], "text": str(text), "size": size,
                                  "initial_size": initial, "font": font, "role": role,
                                  "color": _hex(color), "background": _hex(background or self.bg),
                                  "line_count": len(lines)})
        for i, line in enumerate(lines):
            if not line:
                continue
            text_width = pdfmetrics.stringWidth(line, FONTS[font]["pdf"], size)
            left = x + {"r": w - text_width, "c": (w - text_width) / 2}.get(align, 0)
            self.ops.append(["t", left, y + i * line_height, text_width, size, line, font, _hex(color), role])

    def line(self, x, y, u, v, color, width=1, *, arrow=False):
        self.ops.append(["l", x, y, u, v, _hex(color), width, bool(arrow)])

    def box(self, x, y, w, h, color, round=False, *, name=None):
        operation = ["o" if round else "b", x, y, w, h, _hex(color)]
        if name:
            operation.append(str(name))
        self.ops.append(operation)

    def pic(self, x, y, w, h, path, *, fit="contain"):
        path = Path(path).resolve()
        if fit not in ("contain", "cover") or not path.is_file():
            raise ValueError("A local image and explicit contain/cover policy are required")
        if path.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
            raise ValueError("Unsupported image format")
        with Image.open(path) as image:
            image.verify()
        self.ops.append(["p", x, y, w, h, str(path), fit])

    def node(self, key, x, y, w, h, label, *, kind="input", fill="F4F1EB", color="17333C", size=20, detail=None):
        if key in self.nodes:
            raise ValueError("Duplicate semantic node")
        self.nodes[key] = {"box": [x, y, w, h], "kind": kind, "label": str(label)}
        self.box(x, y, w, h, fill, name="node:" + key)
        if detail:
            self.text(x + 10, y + 4, w - 20, 25, label, min(size, 18), "b", color,
                      align="c", minimum=16, role="node", background=fill)
            self.text(x + 10, y + 29, w - 20, h - 34, detail, 14, "r", color,
                      align="c", minimum=13, role="node-detail", background=fill)
        else:
            self.text(x + 12, y + 10, w - 24, h - 20, label, size, "b", color,
                      align="c", minimum=16, role="node", background=fill)

    def edge(self, source, destination, color="17333C", *, start=None, end=None):
        if source not in self.nodes or destination not in self.nodes:
            raise ValueError("Edge has an unknown endpoint")
        first, second = self.nodes[source]["box"], self.nodes[destination]["box"]
        if start is None and end is None:
            first_center = first[0] + first[2] / 2, first[1] + first[3] / 2
            second_center = second[0] + second[2] / 2, second[1] + second[3] / 2
            dx, dy = second_center[0] - first_center[0], second_center[1] - first_center[1]
            if dx == 0 and dy == 0:
                raise ValueError("Connected nodes cannot share a center")
            source_scale = min(first[2] / (2 * abs(dx)) if dx else math.inf,
                               first[3] / (2 * abs(dy)) if dy else math.inf)
            target_scale = min(second[2] / (2 * abs(dx)) if dx else math.inf,
                               second[3] / (2 * abs(dy)) if dy else math.inf)
            start = first_center[0] + source_scale * dx, first_center[1] + source_scale * dy
            end = second_center[0] - target_scale * dx, second_center[1] - target_scale * dy
        else:
            start = start or (first[0] + first[2], first[1] + first[3] / 2)
            end = end or (second[0], second[1] + second[3] / 2)
        self.edges.append([source, destination])
        self.line(*start, *end, color, 1.8, arrow=True)

    def chart(self, x, y, w, h, labels, values, *, unit, source, color="7A3120", kind="bar"):
        if kind not in ("bar", "line"):
            raise ValueError("Supported native chart types are bar and line")
        values = [float(v) for v in values]
        if not labels or len(labels) != len(values) or not all(math.isfinite(v) for v in values):
            raise ValueError("Chart labels and finite values must match")
        if not isinstance(unit, str) or not unit.strip() or not isinstance(source, str) or not source.strip():
            raise ValueError("Chart unit and source must be nonempty strings")
        unit, source = unit.strip(), source.strip()
        if h <= 38:
            raise ValueError("A chart needs space for data and its visible source/unit")
        self.ops.append(["c", x, y, w, h - 38, list(map(str, labels)), values, unit, source, _hex(color), kind])
        self._data_note(x, y + h - 32, w, "Unit: " + unit + " · Source: " + source)

    def table(self, x, y, w, h, rows, *, source, color="17333C", background="FFF9EF"):
        if not rows or not rows[0] or any(len(row) != len(rows[0]) for row in rows):
            raise ValueError("Table must be rectangular and nonempty")
        if not isinstance(source, str) or not source.strip():
            raise ValueError("Table source must be a nonempty string")
        source = source.strip()
        if h <= 38:
            raise ValueError("A table needs space for data and its visible source")
        self.ops.append(["a", x, y, w, h - 38, [[str(c) for c in row] for row in rows], source,
                         _hex(color), _hex(background)])
        self._data_note(x, y + h - 32, w, "Source: " + source)

    def _data_note(self, x, y, w, text):
        # Reserve a caption band inside each data object, so metadata survives
        # both native PowerPoint and PDF rather than living only in op records.
        color = max(("000000", "FFFFFF"), key=lambda value: contrast_ratio(value, self.bg))
        self.text(x, y, w, 32, text, 14, "r", color, minimum=12, role="source")

    def signature(self):
        # Tags, page numbers, input order and pattern IDs are not selection keys.
        geometry = []
        for op in self.ops:
            if op[0] == "t":
                geometry.append([op[0], *[round(v, 4) for v in op[1:5]], op[6], op[8]])
            else:
                geometry.append([op[0], *[round(v, 4) for v in op[1:5]]])
        encoded = json.dumps({"relation": self.relation, "geometry": geometry}, sort_keys=True).encode()
        return hashlib.sha256(encoded).hexdigest()

    def content_signature(self):
        """Stable final tie for geometrically identical but different candidates."""
        canonical = []
        for operation in self.ops:
            op = list(operation)
            if op[0] == "t" and op[8] == "folio":
                op[5] = "<folio>"
            if op[0] == "p":
                op[5] = hashlib.sha256(Path(op[5]).read_bytes()).hexdigest()
            canonical.append(op)
        encoded = json.dumps({"ops": canonical, "notes": self.notes}, ensure_ascii=False, sort_keys=True).encode()
        return hashlib.sha256(encoded).hexdigest()

    def check(self):
        findings = [dict(row) for row in self.audit]
        for op in self.ops:
            if op[0] == "l":
                coordinates = [op[1], op[2], op[3], op[4]]
                outside = min(coordinates) < -1 or max(op[1], op[3]) > W + 1 or max(op[2], op[4]) > H + 1
            else:
                x, y, w, h = op[1:5]
                outside = min(x, y) < -1 or x + w > W + 1 or y + h > H + 1
            if outside:
                findings.append({"code": "BOUNDS", "severity": "critical", "object": op[0]})
        for region in self.text_regions:
            threshold = 3 if region["size"] >= 24 or (region["font"] == "b" and region["size"] >= 18.66) else 4.5
            ratio = contrast_ratio(region["color"], region["background"])
            if ratio + .001 < threshold:
                findings.append({"code": "CONTRAST", "severity": "critical", "ratio": round(ratio, 3),
                                 "required": threshold, "text": region["text"][:80]})
            if not FONTS[region["font"]]["verified"]:
                findings.append({"code": "FONT_FALLBACK", "severity": "warning", "font": region["font"]})
        texts = [op for op in self.ops if op[0] == "t"]
        for a, b in itertools.combinations(texts, 2):
            if (min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]) > 2 and
                    min(a[2] + a[4], b[2] + b[4]) - max(a[2], b[2]) > 2):
                findings.append({"code": "COLLISION", "severity": "critical", "texts": [a[5], b[5]]})
        titles = [r for r in self.text_regions if r["role"] == "title"]
        bodies = [r for r in self.text_regions if r["role"] == "body"]
        if titles and bodies and min(r["size"] for r in titles) < max(r["size"] for r in bodies):
            findings.append({"code": "HIERARCHY", "severity": "critical"})
        for op in self.ops:
            if op[0] in ("c", "a") and (op[3] < 160 or op[4] < 80):
                findings.append({"code": "DATA_READABILITY", "severity": "critical"})
            if op[0] == "a":
                rows, _, color, background = op[5:]
                cell_w, cell_h = op[3] / len(rows[0]), op[4] / len(rows)
                for row in rows:
                    for value in row:
                        lines = wrap(value, cell_w - 10, "r", 13)
                        if len(lines) > 1 or cell_h < 24:
                            findings.append({"code": "TABLE_OVERFLOW", "severity": "critical",
                                             "text": value[:80], "reason": "native/PDF single-line cell does not fit"})
                if contrast_ratio(color, background) < 4.5:
                    findings.append({"code": "CONTRAST", "severity": "critical", "object": "table"})
        semantic = {"relation": self.relation, "nodes": len(self.nodes), "edges": len(self.edges),
                    "paragraph_independent": False,
                    "node_geometry": [{"id": key, "kind": node["kind"],
                                       "box": [round(v / scale, 8) for v, scale in zip(node["box"], (W, H, W, H))]}
                                      for key, node in sorted(self.nodes.items())],
                    "connections": [{"from": source, "to": target} for source, target in sorted(self.edges)]}
        if self.relation == "convergence":
            inputs = {k for k, n in self.nodes.items() if n["kind"] == "input"}
            decisions = {k for k, n in self.nodes.items() if n["kind"] == "decision"}
            targets = {target for _, target in self.edges}
            valid = (len(inputs) >= 2 and len(decisions) == 1 and targets == decisions and
                     {source for source, _ in self.edges} == inputs and len(self.edges) == len(inputs))
            semantic["paragraph_independent"] = valid
            if not valid:
                findings.append({"code": "RELATION", "severity": "critical", "expected": "multiple inputs converge into one decision"})
        elif self.relation == "branching":
            origins = {source for source, _ in self.edges}
            valid = len(origins) == 1 and len({target for _, target in self.edges}) >= 2
            semantic["paragraph_independent"] = valid
            if not valid:
                findings.append({"code": "RELATION", "severity": "critical", "expected": "one question branches into alternatives"})
        elif self.relation == "dependence":
            # A DAG is a necessary structural condition, not evidence of actual
            # causal dependence. The source and reviewer retain that obligation.
            adjacency = {key: [] for key in self.nodes}
            indegree = {key: 0 for key in self.nodes}
            undirected = {key: set() for key in self.nodes}
            for source, target in self.edges:
                adjacency[source].append(target)
                indegree[target] += 1
                undirected[source].add(target)
                undirected[target].add(source)
            pending = [key for key, value in indegree.items() if value == 0]
            seen = []
            while pending:
                key = pending.pop()
                seen.append(key)
                for neighbor in adjacency[key]:
                    indegree[neighbor] -= 1
                    if indegree[neighbor] == 0:
                        pending.append(neighbor)
            connected = set()
            pending = list(self.nodes)[:1]
            while pending:
                key = pending.pop()
                if key not in connected:
                    connected.add(key)
                    pending.extend(undirected[key] - connected)
            valid = len(self.nodes) >= 2 and bool(self.edges) and len(seen) == len(self.nodes) and len(connected) == len(self.nodes)
            semantic["paragraph_independent"] = valid
            semantic["graph_condition"] = "connected directed acyclic graph; substantive dependence requires source verification"
            if not valid:
                findings.append({"code": "RELATION", "severity": "critical", "expected": "connected acyclic dependence graph"})
        if self.reference_layout is not None:
            actual = [[r["box"][0] / W, r["box"][1] / H, r["box"][2] / W, r["box"][3] / H]
                      for r in self.text_regions]
            if len(actual) != len(self.reference_layout):
                findings.append({"code": "FIDELITY", "severity": "critical", "reason": "region count differs"})
            else:
                delta = max((abs(a - b) for first, second in zip(actual, self.reference_layout)
                             for a, b in zip(first, second)), default=0)
                semantic["reference_geometry_max_delta"] = round(delta, 6)
                if self.reference_tolerance is not None and delta > self.reference_tolerance:
                    findings.append({"code": "FIDELITY", "severity": "critical", "max_delta": delta})
        return {"pass": not any(f["severity"] == "critical" for f in findings), "findings": findings,
                "semantic": semantic, "signature": self.signature(),
                "alignment": {"text_left_axes": sorted({round(r["box"][0] / W, 4) for r in self.text_regions}),
                              "policy": "measured axes; intentional exceptions require visual review"},
                "editability": {"text": True, "charts": sum(o[0] == "c" for o in self.ops),
                                "tables": sum(o[0] == "a" for o in self.ops)}}


def _arrow(pdfout, x, y, u, v):
    angle = math.atan2(v - y, u - x)
    for delta in (-.45, .45):
        pdfout.line(u, H - v, u - 8 * math.cos(angle + delta), H - v + 8 * math.sin(angle + delta))


def _render_chart_pdf(pdfout, op):
    _, x, y, w, h, labels, values, unit, source, color, kind = op
    chart_left, chart_bottom = x + 28, y + h - 35
    chart_width, chart_height = w - 45, h - 60
    lower, upper = min(0, min(values)), max(0, max(values))
    span = upper - lower or 1
    zero = chart_bottom - (0 - lower) / span * chart_height
    pdfout.setStrokeColor(HexColor("#17333C"))
    pdfout.line(chart_left, H - zero, chart_left + chart_width, H - zero)
    centers = [chart_left + chart_width * (i + .5) / len(values) for i in range(len(values))]
    points = []
    pdfout.setFont(FONTS["r"]["pdf"], 11)
    for cx, label, value in zip(centers, labels, values):
        top = chart_bottom - (value - lower) / span * chart_height
        points.append((cx, top))
        pdfout.setFillColor(HexColor("#" + color))
        if kind == "bar":
            pdfout.rect(cx - chart_width / len(values) * .25, H - max(top, zero),
                        chart_width / len(values) * .5, abs(zero - top), stroke=0, fill=1)
        pdfout.setFillColor(HexColor("#17333C"))
        pdfout.drawCentredString(cx, H - chart_bottom - 17, label[:24])
        pdfout.drawCentredString(cx, H - top + 5, f"{value:g}")
    if kind == "line":
        pdfout.setStrokeColor(HexColor("#" + color))
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            pdfout.line(x1, H - y1, x2, H - y2)


def render(pages, target, preview=False):
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    doc = Presentation()
    doc.slide_width, doc.slide_height = Pt(W), Pt(H)
    pdfout = canvas.Canvas(str(target) + ".pdf", pagesize=(W, H), invariant=1)
    pdfout.setTitle("EXECUTIVE DESIGN STUDIO synthetic/local scene")
    for page in pages:
        pdfout.setFillColor(HexColor("#" + page.bg))
        pdfout.rect(0, 0, W, H, stroke=0, fill=1)
        slide = doc.slides.add_slide(doc.slide_layouts[6])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = _rgb(page.bg)
        slide.notes_slide.notes_text_frame.text = page.notes
        for op in page.ops:
            kind, x, y, w, h, *rest = op
            if kind == "t":
                text, font, color, role = rest
                pdfout.setFont(FONTS[font]["pdf"], h)
                pdfout.setFillColor(HexColor("#" + color))
                pdfout.drawString(x, H - y - h * .92, text)
                if not preview:
                    shape = slide.shapes.add_textbox(Pt(x), Pt(y), Pt(min(W - x, w * 1.034 + 1)), Pt(h * 1.18))
                    shape.name = role
                    frame = shape.text_frame
                    frame.word_wrap = False
                    frame.auto_size = MSO_AUTO_SIZE.NONE
                    frame.vertical_anchor = MSO_ANCHOR.TOP
                    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
                    paragraph = frame.paragraphs[0]
                    paragraph.space_before = paragraph.space_after = Pt(0)
                    run = paragraph.add_run()
                    run.text = text
                    run.font.name, run.font.size = FONTS[font]["family"], Pt(h)
                    run.font.bold, run.font.italic = font == "b", font == "i"
                    run.font.color.rgb = _rgb(color)
            elif kind == "l":
                color, width, arrow = rest
                pdfout.setStrokeColor(HexColor("#" + color))
                pdfout.setLineWidth(width)
                pdfout.line(x, H - y, w, H - h)
                if arrow:
                    _arrow(pdfout, x, y, w, h)
                if not preview:
                    shape = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Pt(x), Pt(y), Pt(w), Pt(h))
                    shape.line.color.rgb, shape.line.width = _rgb(color), Pt(width)
                    _remove_theme_effects(shape)
                    if arrow:
                        arrow_xml = OxmlElement("a:tailEnd")
                        arrow_xml.set("type", "triangle")
                        shape.line._get_or_add_ln().append(arrow_xml)
            elif kind == "p":
                path, fit = rest
                with Image.open(path) as original:
                    image = ImageOps.exif_transpose(original).convert("RGB")
                    if fit == "cover":
                        image = ImageOps.fit(image, (max(1, round(w * 2)), max(1, round(h * 2))))
                    else:
                        image = ImageOps.contain(image, (max(1, round(w * 2)), max(1, round(h * 2))))
                    from io import BytesIO
                    buf = BytesIO()
                    image.save(buf, "PNG")
                    buf.seek(0)
                    draw_w, draw_h = (w, h) if fit == "cover" else (image.width / 2, image.height / 2)
                    draw_x, draw_y = x + (w - draw_w) / 2, y + (h - draw_h) / 2
                    from reportlab.lib.utils import ImageReader
                    pdfout.drawImage(ImageReader(buf), draw_x, H - draw_y - draw_h, draw_w, draw_h)
                    if not preview:
                        buf.seek(0)
                        shape = slide.shapes.add_picture(buf, Pt(draw_x), Pt(draw_y), Pt(draw_w), Pt(draw_h))
                        shape.name = "image-" + fit
            elif kind == "c":
                labels, values, unit, source, color, chart_kind = rest
                _render_chart_pdf(pdfout, op)
                if not preview:
                    data = CategoryChartData()
                    data.categories = labels
                    data.add_series(unit, values)
                    chart = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED if chart_kind == "bar" else XL_CHART_TYPE.LINE,
                                                   Pt(x), Pt(y), Pt(w), Pt(h), data).chart
                    chart.has_legend = False
                    chart.plots[0].has_data_labels = True
                    chart.value_axis.minimum_scale = min(0, min(values))
                    if chart_kind == "bar":
                        chart.series[0].format.fill.solid()
                        chart.series[0].format.fill.fore_color.rgb = _rgb(color)
            elif kind == "a":
                rows, source, color, background = rest
                cell_w, cell_h = w / len(rows[0]), h / len(rows)
                for i, row in enumerate(rows):
                    for j, value in enumerate(row):
                        pdfout.setFillColor(HexColor("#" + background))
                        pdfout.setStrokeColor(HexColor("#" + color))
                        pdfout.rect(x + j * cell_w, H - y - (i + 1) * cell_h, cell_w, cell_h, stroke=1, fill=1)
                        pdfout.setFillColor(HexColor("#" + color))
                        pdfout.setFont(FONTS["r"]["pdf"], 13)
                        pdfout.drawString(x + j * cell_w + 5, H - y - i * cell_h - 18, value)
                if not preview:
                    table = slide.shapes.add_table(len(rows), len(rows[0]), Pt(x), Pt(y), Pt(w), Pt(h)).table
                    for i, row in enumerate(rows):
                        for j, value in enumerate(row):
                            cell = table.cell(i, j)
                            cell.text = value
                            cell.fill.solid()
                            cell.fill.fore_color.rgb = _rgb(background)
                            for paragraph in cell.text_frame.paragraphs:
                                for run in paragraph.runs:
                                    run.font.name, run.font.size = FONTS["r"]["family"], Pt(13)
                                    run.font.color.rgb = _rgb(color)
            else:
                color = rest[0]
                pdfout.setFillColor(HexColor("#" + color))
                if kind == "o":
                    pdfout.ellipse(x, H - y - h, x + w, H - y, stroke=0, fill=1)
                else:
                    pdfout.rect(x, H - y - h, w, h, stroke=0, fill=1)
                if not preview:
                    shape = slide.shapes.add_shape(MSO_SHAPE.OVAL if kind == "o" else MSO_SHAPE.RECTANGLE,
                                                   Pt(x), Pt(y), Pt(w), Pt(h))
                    shape.fill.solid()
                    shape.fill.fore_color.rgb = _rgb(color)
                    shape.line.fill.background()
                    _remove_theme_effects(shape)
                    if len(rest) > 1:
                        shape.name = rest[1]
        pdfout.showPage()
    pdfout.save()
    if not preview:
        doc.save(str(target) + ".pptx")


def review(path, count, width=360):
    document = pdf.PdfDocument(str(path) + ".pdf")
    if len(document) != count:
        raise QualityError("Rendered page count differs")
    sheet = Image.new("RGB", (min(4, count) * (width + 8), math.ceil(count / 4) * (round(width * H / W) + 8)), "#CCCACA")
    result = []
    render_dir = Path(str(path) + "-renders")
    render_dir.mkdir(exist_ok=False)
    try:
        for i, page in enumerate(document):
            image = page.render(scale=1.5).to_pil().convert("RGB")
            variance = ImageStat.Stat(image.convert("L")).stddev[0]
            if variance < 1:
                raise QualityError(f"Rendered page {i + 1} is blank")
            image.save(render_dir / f"{i + 1:03}.png")
            sheet.paste(image.resize((width, round(width * H / W))), ((i % 4) * (width + 8), (i // 4) * (round(width * H / W) + 8)))
            result.append({"page": i + 1, "render_present": True, "blank_check_pass": True})
    finally:
        document.close()
    sheet.save(str(path) + "-vista.png")
    return result


def _selection_key(page, report):
    # Explicitly ordered engineering criteria, not a weighted excellence score.
    # A caller must supply semantic eligibility; a nice fit never overrides it.
    reductions = [r["initial_size"] - r["size"] for r in page.text_regions]
    fidelity = report["semantic"].get("reference_geometry_max_delta", 0)
    return (fidelity, max(reductions, default=0), sum(reductions), page.signature(), page.content_signature())


def produce(groups, target):
    """Select eligible scenes independently of candidate order/name; fail closed."""
    target = Path(target)
    if not groups or any(not group for group in groups):
        raise ValueError("At least one candidate is required per page")
    if any(Path(str(target) + ext).exists() for ext in (".pptx", ".pdf", "-qa.json")):
        raise FileExistsError("Use a new output prefix")
    target.parent.mkdir(parents=True, exist_ok=True)
    chosen, report = [], []
    for number, options in enumerate(groups, 1):
        inspected = [(tag, page, page.check()) for tag, page in options]
        valid = [row for row in inspected if row[2]["pass"] and row[1].metadata.get("eligible", True)]
        entry = {"page": number, "options": [{"name": tag, **result} for tag, _, result in inspected]}
        if not valid:
            entry["status"] = "blocked"
            report.append(entry)
            Path(str(target) + "-qa.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
            raise QualityError(f"No valid candidate on page {number}; see QA")
        tag, page, result = min(valid, key=lambda row: _selection_key(row[1], row[2]))
        entry.update(status="technical-pass-visual-review-required", chosen=tag, signature=page.signature(),
                     content_signature=page.content_signature(),
                     relation=page.relation, pattern_application=page.metadata.get("pattern_application"),
                     measured_layout=page.metadata.get("measured_layout"),
                     semantic=result["semantic"], editability=result["editability"],
                     selection="semantic eligibility, measured fidelity, least text reduction, stable geometry signature")
        chosen.append(page)
        report.append(entry)
    render(chosen, target)
    rendered = review(target, len(chosen))
    reopened = Presentation(str(target) + ".pptx")
    for page, slide, entry, render_result in zip(chosen, reopened.slides, report, rendered):
        expected = [op[5] for op in page.ops if op[0] == "t"]
        actual = [shape.text for shape in slide.shapes if shape.has_text_frame and shape.text]
        if expected != actual or slide.notes_slide.notes_text_frame.text.strip() != page.notes.strip():
            raise QualityError("Editable text or notes changed during serialization")
        entry.update(render_result)
        native_charts = [shape.chart for shape in slide.shapes if shape.has_chart]
        expected_charts = [op for op in page.ops if op[0] == "c"]
        if len(native_charts) != len(expected_charts):
            raise QualityError("Native chart count differs")
        for chart, op in zip(native_charts, expected_charts):
            if tuple(chart.series[0].values) != tuple(op[6]):
                raise QualityError("Native chart data changed")
        native_tables = [shape.table for shape in slide.shapes if shape.has_table]
        if len(native_tables) != sum(op[0] == "a" for op in page.ops):
            raise QualityError("Native table count differs")
        entry["serialization_verified"] = True
    Path(str(target) + "-qa.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
    return report
