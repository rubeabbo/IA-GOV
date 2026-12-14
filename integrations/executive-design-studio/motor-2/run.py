"""Local composition entry point. The host prepares the internal brief.

People do not have to author JSON. The coordinator gathers the brief, consults
PPTeador and the private library, then calls main with already-authorized patterns.
"""
from __future__ import annotations

import json
import hashlib
import math
from pathlib import Path
import re
import sys
import unicodedata

try:
    from .engine import Page, W, H, produce
except ImportError:
    from engine import Page, W, H, produce


def _terms(value):
    return set(re.findall(r"\w{3,}", _normal(value)))


def _normal(value):
    return " ".join("".join(c for c in unicodedata.normalize("NFD", str(value).casefold())
                            if not unicodedata.combining(c)).split())


def corpus(folder, query):
    """Read methodological notes only. Private learning lives in SQLite."""
    result = []
    for path in sorted(Path(folder).glob("*.md")):
        body = path.read_text(encoding="utf-8-sig")
        shared = len(_terms(query) & _terms(body))
        if shared:
            result.append((shared, path.name, body))
    return sorted(result, key=lambda row: (-row[0], row[1]))[:3]


def _context_matches(pattern, brief):
    for field in ("purpose", "audience"):
        desired, offered = str(brief.get(field, "")).strip(), str(pattern.get(field, "")).strip()
        if desired and offered and _normal(desired) != _normal(offered):
            return False
    return True


def applicable_pattern(slide, brief, patterns):
    requested = slide.get("relation", brief.get("relation"))
    eligible = [p for p in patterns if requested and p.get("relation") and p.get("id") and _normal(p.get("relation")) == _normal(requested)
                and p.get("status", "reference") in ("reference", "approved")
                and _context_matches(p, {**brief, **slide})]
    # Repeat the library's explicit scope precedence at the execution boundary;
    # retrieval order, labels and IDs must not override a local instruction.
    scope_rank = {"project": 0, "client": 1, "rube": 2, "general": 3}
    return min(eligible, key=lambda p: (scope_rank.get(p.get("scope", "general"), 4), str(p["id"]))) if eligible else None


def _frame(slide, number, kind, theme):
    ink, paper, accent = theme
    dark = kind == "apertura"
    foreground, background = (paper, ink) if dark else (ink, paper)
    focus = paper if dark else accent
    page = Page(background, slide.get("notes", ""))
    page.text(48, 24, 756, 28, str(slide.get("section", "")).upper(), 14, "b", focus, role="section")
    page.text(822, 24, 90, 28, f"{number:02}", 14, "b", foreground, "r", role="folio")
    page.line(48, 58, 912, 58, focus, .8)
    slide_source = slide.get("source", "")
    data = slide.get("chart") or slide.get("table")
    data_source = data.get("source", slide_source) if isinstance(data, dict) else None
    if not data or slide_source != data_source:
        page.text(48, 486, 864, 42, slide_source, 14, "r", foreground, role="source")
    return page, foreground, focus


def measured_template(layout, slide):
    """Validate a small inert graph schema, never instructions or source text."""
    if not isinstance(layout, dict) or not isinstance(layout.get("nodes"), list):
        raise ValueError("A learned template requires a node list")
    items = slide.get("items", [])
    if not 1 <= len(items) <= 5 or not slide.get("decision"):
        raise ValueError("A learned template needs one to five inputs and a task decision")

    def box(value):
        if (not isinstance(value, (list, tuple)) or len(value) != 4 or
                any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in value)):
            raise ValueError("Learned boxes must contain four finite normalized numbers")
        x, y, w, h = map(float, value)
        if min(x, y) < 0 or min(w, h) <= 0 or x + w > 1 + 1e-8 or y + h > 1 + 1e-8:
            raise ValueError("Learned box lies outside the normalized canvas")
        return [x, y, w, h]

    nodes, ids, slots = [], set(), set()
    for node in layout["nodes"]:
        if not isinstance(node, dict):
            raise ValueError("A learned node must be a declarative object")
        key, slot = node.get("id"), node.get("slot")
        if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", key):
            raise ValueError("Invalid learned node identifier")
        if not isinstance(slot, str) or (slot != "decision" and not re.fullmatch(r"input-[0-4]", slot)):
            raise ValueError("A learned slot must be input-N or decision")
        if key in ids or slot in slots:
            raise ValueError("Learned node IDs and slots must be unique")
        ids.add(key)
        slots.add(slot)
        nodes.append({"id": key, "slot": slot, "box": box(node.get("box"))})
    required = {"decision"} | {f"input-{i}" for i in range(len(items))}
    if slots != required:
        raise ValueError("Learned slots must cover every task input and its decision exactly once")
    for first_index, first in enumerate(nodes):
        x, y, w, h = first["box"]
        for second in nodes[first_index + 1:]:
            u, v, width, height = second["box"]
            if min(x + w, u + width) - max(x, u) > 1e-8 and min(y + h, v + height) - max(y, v) > 1e-8:
                raise ValueError("Learned node boxes overlap; a measured graph requires distinct visible nodes")
    edges, pairs = [], set()
    if not isinstance(layout.get("edges"), list) or not layout["edges"]:
        raise ValueError("A learned template requires measured directed edges")
    for edge in layout["edges"]:
        if not isinstance(edge, dict):
            raise ValueError("A learned edge must be a declarative object")
        source, target = edge.get("from"), edge.get("to")
        if (not isinstance(source, str) or not isinstance(target, str) or source not in ids or target not in ids
                or source == target or (source, target) in pairs):
            raise ValueError("Learned edges require known distinct endpoints and cannot repeat")
        pairs.add((source, target))
        edges.append({"from": source, "to": target})
    title_box = box(layout.get("title_box", [.05, .14444444, .9, .1574074]))
    # Only these validated fields cross the extraction/production boundary.
    # Embedded strings such as labels, script, URL or notes are never consumed.
    return {"template": "learned-nodes-v1", "nodes": sorted(nodes, key=lambda n: n["slot"]),
            "edges": sorted(edges, key=lambda e: (e["from"], e["to"])), "title_box": title_box}


def _apply_template(page, slide, number, theme, pattern, foreground, focus):
    template = measured_template(pattern["layout"], slide)
    relation = _normal(pattern["relation"])
    if relation not in ("convergence", "dependence"):
        raise ValueError("Measured templates currently support convergence and dependence; other relations require a verified producer")
    page.relation = relation
    title = [v * scale for v, scale in zip(template["title_box"], (W, H, W, H))]
    page.text(*title, slide["title"], 34, "b", foreground, minimum=25, role="title")
    for node in template["nodes"]:
        geometry = [v * scale for v, scale in zip(node["box"], (W, H, W, H))]
        if node["slot"] == "decision":
            label, detail, kind, fill, color = slide["decision"], None, "decision", focus, theme[1]
        else:
            label, detail = slide["items"][int(node["slot"].split("-")[1])]
            kind, fill, color = "input", theme[1], foreground
            if detail:
                page.notes += f"\n{label}: {detail}"
        page.node(node["id"], *geometry, label, kind=kind, fill=fill, color=color,
                  size=25 if kind == "decision" else 20, detail=detail)
    for edge in template["edges"]:
        page.edge(edge["from"], edge["to"], focus)
    digest = hashlib.sha256(json.dumps(template, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    page.metadata["measured_layout"] = template
    page.metadata["pattern_application"] = {
        "id": pattern["id"], "page": number, "relation": relation,
        "effect": "measured normalized node boxes and directed edges instantiated with new-task text",
        "layout_digest": digest, "scope": pattern.get("scope", "general"),
        "evidence": pattern.get("evidence"), "status": pattern.get("status", "reference"),
        "interpretation": "abstract measured geometry transferred; no source labels, prose, images or identity copied",
    }


def scene(slide, number, kind, theme, pattern=None):
    page, foreground, focus = _frame(slide, number, kind, theme)
    items = slide.get("items", [])
    if kind == "learned-template":
        _apply_template(page, slide, number, theme, pattern, foreground, focus)
    elif kind == "convergencia":
        if len(items) < 2 or len(items) > 4 or not slide.get("decision"):
            raise ValueError("Convergence needs two to four inputs and an explicit decision")
        page.relation = "convergence"
        page.text(48, 78, 864, 85, slide["title"], 34, "b", foreground, minimum=25, role="title")
        gap = 278 / len(items)
        height = min(82, gap - 2)
        for index, (label, explanation) in enumerate(items):
            y = 176 + gap * index
            key = "input-" + str(index)
            page.node(key, 48, y, 270, height, label, fill=theme[1], color=foreground,
                      size=21, detail=explanation)
            page.line(48, y + height + 1, 318, y + height + 1, focus, .8)
            # Keep decisive explanations visible and retain them in notes. The
            # node/edge relationship also remains legible with prose hidden.
            if explanation:
                page.notes += f"\n{label}: {explanation}"
        page.node("decision", 570, 239, 342, 115, slide["decision"], kind="decision",
                  fill=focus, color=theme[1], size=25)
        for index in range(len(items)):
            page.edge("input-" + str(index), "decision", focus,
                      end=(570, 251 + 91 * index / max(1, len(items) - 1)))
        page.metadata["pattern_application"] = {
            "id": pattern["id"], "page": number, "relation": "convergence",
            "effect": "multiple editable input nodes point into one editable decision node",
            "evidence": pattern.get("evidence"), "status": pattern.get("status", "reference"),
            "scope": pattern.get("scope", "general"),
            "interpretation": "transferable relationship; source content and client identity are not copied",
            "context_filter": "host retrieval; coordinator must supply missing purpose/audience" if not slide.get("purpose") or not slide.get("audience") else "exact normalized purpose/audience",
        }
    elif kind == "ramas":
        page.relation = "branching"
        page.text(48, 78, 864, 85, slide["title"], 34, "b", foreground, minimum=25, role="title")
        page.node("question", 48, 236, 270, 112, slide["question"], kind="question", fill=theme[1], color=foreground)
        gap = 278 / len(items)
        for index, (label, explanation) in enumerate(items):
            key, y = "option-" + str(index), 176 + gap * index
            page.node(key, 570, y, 342, min(82, gap - 2), label, kind="alternative", fill=theme[1],
                      color=foreground, detail=explanation)
            page.edge("question", key, focus, start=(318, 250 + 84 * index / max(1, len(items) - 1)))
            page.notes += f"\n{label}: {explanation}"
    elif slide.get("chart"):
        chart = slide["chart"]
        page.relation = "comparison" if chart.get("kind", "bar") == "bar" else "time-series"
        page.text(48, 78, 864, 85, slide["title"], 34, "b", foreground, minimum=25, role="title")
        page.chart(48, 181, 570, 272, chart["labels"], chart["values"], unit=chart.get("unit"),
                   source=chart.get("source", slide.get("source")), color=focus, kind=chart.get("kind", "bar"))
        page.text(656, 199, 256, 230, slide.get("body", ""), 22, "r", foreground, minimum=17)
    elif slide.get("table"):
        table = slide["table"]
        page.relation = "exact-values"
        page.text(48, 78, 864, 85, slide["title"], 34, "b", foreground, minimum=25, role="title")
        page.table(48, 185, 864, 260, table["rows"], source=table.get("source", slide.get("source")),
                   color=foreground, background=theme[1])
    elif not items:
        page.text(48, 115, 864, 191, slide["title"], 50 if kind == "apertura" else 46,
                  "s" if kind == "apertura" else "b", foreground, minimum=28, role="title")
        page.text(48, 326, 821, 130, slide.get("body", ""), 25, "r", foreground, minimum=17)
    else:
        page.text(48, 78, 864, 85, slide["title"], 34, "b", foreground, minimum=25, role="title")
        if kind == "columnas":
            width = 884 / len(items)
            for index, (label, explanation) in enumerate(items):
                x = 48 + width * index
                page.line(x, 192, x + width - 20, 192, focus, 2)
                page.text(x, 207, width - 24, 76, label, 24, "b", focus, minimum=17, role="label")
                page.text(x, 294, width - 24, 164, explanation, 20, "r", foreground, minimum=16)
        else:
            gap = 292 / len(items)
            for index, (label, explanation) in enumerate(items):
                y = 172 + index * gap
                page.line(48, y, 912, y, focus, .65)
                page.text(48, y + 9, 246, gap - 18, label, 20, "b", focus, role="label")
                page.text(310, y + 9, 602, gap - 18, explanation, 20, "r", foreground, minimum=16)
        if slide.get("decision"):
            page.notes += "\nDecision to explain: " + str(slide["decision"])
    if slide.get("reference_layout") is not None:
        page.reference_layout = slide["reference_layout"]
        page.reference_tolerance = slide.get("reference_tolerance", .01)
    page.metadata["requested_relation"] = slide.get("relation")
    if slide.get("relation") == "convergence" and not pattern:
        page.metadata["limitation"] = "No applicable learned convergence pattern; generic baseline remains."
    return page


def main(input_json, out_prefix, retrieved_patterns=None):
    data = json.loads(Path(input_json).read_text(encoding="utf-8-sig"))
    slides = data.get("slides")
    if not isinstance(slides, list) or not slides:
        raise ValueError("A nonempty slide list is required")
    theme = data.get("palette", ["17333C", "FFF9EF", "7A3120"])
    if len(theme) != 3:
        raise ValueError("Palette requires ink, paper and accent")
    patterns = list(retrieved_patterns or [])
    groups = []
    for number, slide in enumerate(slides, 1):
        if not slide.get("title"):
            raise ValueError("Every page needs a title")
        items = slide.get("items", [])
        if any(not isinstance(item, (list, tuple)) or len(item) != 2 for item in items):
            raise ValueError("Items must be label/explanation pairs")
        if len(items) > 5:
            raise ValueError(f"Split page {number} before composing more than five items")
        if slide.get("question") and not items:
            raise ValueError("A branching question needs alternatives")
        pattern = applicable_pattern(slide, data, patterns)
        if pattern and isinstance(pattern.get("layout"), dict) and isinstance(pattern["layout"].get("nodes"), list):
            kinds = ["learned-template"]
        elif pattern and pattern["relation"] == "convergence":
            kinds = ["convergencia"]
        elif slide.get("question"):
            kinds = ["ramas"]
        elif slide.get("chart") or slide.get("table"):
            kinds = ["datos"]
        else:
            kinds = ["filas", "columnas"] if items else ["apertura", "cita"]
        context = {key: data[key] for key in ("purpose", "audience", "relation") if key in data}
        groups.append([(kind, scene({**context, **slide}, number, kind, theme, pattern)) for kind in kinds])
    report = produce(groups, out_prefix)
    Path(str(out_prefix) + "-referencias.json").write_text(json.dumps([
        row["pattern_application"] for row in report if row.get("pattern_application")
    ], ensure_ascii=False, indent=2), encoding="utf8")
    return report


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "buscar":
        print(json.dumps(corpus(Path(__file__).parent / "references", " ".join(sys.argv[2:])), ensure_ascii=False))
    elif len(sys.argv) == 3:
        result = main(sys.argv[1], sys.argv[2])
        print(json.dumps({"pages": len(result), "technical_pass": True,
                          "visual_review": "required", "output": sys.argv[2]}, ensure_ascii=False))
    else:
        raise SystemExit("Usage: python run.py input.json new-output-prefix | buscar query")
