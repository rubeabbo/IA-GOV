"""Behavioral regressions: relation learning, order independence and editable data."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import Page, QualityError, contrast_ratio, produce
from run import applicable_pattern, main, scene
from pptx import Presentation


class MotorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="EDS-motor-unit-")
        self.root = Path(self.tmp.name)
        self.brief = {"purpose": "decision", "audience": "executive", "slides": [{
            "title": "Several checks support one release decision",
            "relation": "convergence", "section": "Synthetic",
            "items": [["Function", "Acceptance cases complete."],
                      ["Recovery", "A rollback has been rehearsed."],
                      ["Evidence", "Measurements use a stated cut."]],
            "decision": "Decide whether to release", "source": "Synthetic test"
        }]}
        self.pattern = {"id": "P-0123456789abcdef0123", "purpose": "decision", "audience": "executive",
                        "relation": "convergence", "layout": {"template": "convergence", "nodes": 4},
                        "status": "reference", "evidence": {"synthetic": True}}
        self.input = self.root / "brief.json"
        self.input.write_text(json.dumps(self.brief), encoding="utf8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_new_relation_is_only_applied_after_relevant_learning(self):
        before = main(self.input, self.root / "before")
        after = main(self.input, self.root / "after", [self.pattern])
        self.assertEqual(before[0]["relation"], "generic")
        self.assertIsNone(before[0]["pattern_application"])
        self.assertEqual(after[0]["relation"], "convergence")
        self.assertEqual(after[0]["semantic"]["edges"], 3)
        self.assertTrue(after[0]["semantic"]["paragraph_independent"])
        self.assertEqual(after[0]["pattern_application"]["id"], self.pattern["id"])
        self.assertNotEqual(before[0]["signature"], after[0]["signature"])
        deck = Presentation(self.root / "after.pptx")
        self.assertGreater(sum(s.shape_type == 9 for s in deck.slides[0].shapes), 0)

    def test_irrelevant_reference_and_retrieval_order_have_no_effect(self):
        irrelevant = dict(self.pattern, id="P-irrelevant", relation="timeline")
        one = main(self.input, self.root / "one", [irrelevant, self.pattern])
        two = main(self.input, self.root / "two", [self.pattern, irrelevant])
        three = main(self.input, self.root / "three", [irrelevant])
        baseline = main(self.input, self.root / "baseline")
        self.assertEqual(one[0]["signature"], two[0]["signature"])
        self.assertEqual(one[0]["pattern_application"]["id"], two[0]["pattern_application"]["id"])
        self.assertEqual(three[0]["signature"], baseline[0]["signature"])

    def test_candidate_order_and_alias_do_not_choose_a_different_geometry(self):
        slide = self.brief["slides"][0]
        theme = ["17333C", "FFF9EF", "7A3120"]
        rows = scene(slide, 1, "filas", theme)
        columns = scene(slide, 1, "columnas", theme)
        self.assertNotEqual(rows.signature(), columns.signature())
        first = produce([[('A', rows), ('B', columns)]], self.root / "first")
        second = produce([[('renamed-2', columns), ('renamed-1', rows)]], self.root / "second")
        self.assertEqual(first[0]["signature"], second[0]["signature"])

    def test_rejected_withdrawn_incomplete_and_other_context_are_excluded(self):
        for state in ("rejected", "withdrawn", "incomplete"):
            self.assertIsNone(applicable_pattern(self.brief['slides'][0], self.brief, [dict(self.pattern, status=state)]))
        self.assertIsNone(applicable_pattern(self.brief['slides'][0], self.brief, [dict(self.pattern, audience="students")]))
        self.assertIsNone(applicable_pattern(self.brief['slides'][0], self.brief, [dict(self.pattern, purpose="advertising")]))

    def test_equivalent_geometry_still_has_order_independent_content_tie(self):
        first, second = Page("FFFFFF"), Page("FFFFFF")
        first.text(40, 40, 400, 80, "Same measured geometry", 22, "r", "17333C")
        second.text(40, 40, 400, 80, "Same measured geometry", 22, "r", "111111")
        self.assertEqual(first.signature(), second.signature())
        a = produce([[('first', first), ('second', second)]], self.root / "colors-a")
        b = produce([[('renamed', second), ('other', first)]], self.root / "colors-b")
        self.assertEqual(a[0]["content_signature"], b[0]["content_signature"])

    def test_scope_precedence_survives_reversed_order_and_labels(self):
        general = dict(self.pattern, id="P-00000000000000000000", scope="general", name="First-looking model")
        local = dict(self.pattern, id="P-ffffffffffffffffffff", scope="project", name="Local instruction")
        client = dict(self.pattern, id="P-11111111111111111111", scope="client")
        preference = dict(self.pattern, id="P-22222222222222222222", scope="rube")
        forward = [general, preference, client, local]
        reverse = [dict(local, name="A"), dict(client, name="B"), dict(preference, name="C"), dict(general, name="Z")]
        for candidates in (forward, reverse):
            selected = applicable_pattern(self.brief['slides'][0], self.brief, candidates)
            self.assertEqual(selected["id"], local["id"])
        self.assertEqual(applicable_pattern(self.brief['slides'][0], self.brief, [general, preference, client])["id"], client["id"])
        self.assertEqual(applicable_pattern(self.brief['slides'][0], self.brief, [general, preference])["id"], preference["id"])
        a = main(self.input, self.root / "scope-a", forward)
        b = main(self.input, self.root / "scope-b", reverse)
        self.assertEqual(a[0]["pattern_application"]["id"], local["id"])
        self.assertEqual(b[0]["pattern_application"]["id"], local["id"])
        self.assertEqual(a[0]["content_signature"], b[0]["content_signature"])

    def test_four_multiline_input_nodes_fit_the_actual_editable_deck(self):
        brief = copy.deepcopy(self.brief)
        brief["slides"][0]["items"] = [
            ["Function", "Checks complete.\nEvidence recorded."],
            ["Recovery", "Rollback tested.\nOwner confirmed."],
            ["Data", "Units reconciled.\nCut recorded."],
            ["Operations", "Runbook checked.\nCapacity confirmed."],
        ]
        self.input.write_text(json.dumps(brief), encoding="utf8")
        report = main(self.input, self.root / "four-inputs", [self.pattern])
        self.assertEqual(report[0]["semantic"]["edges"], 4)
        self.assertTrue(report[0]["semantic"]["paragraph_independent"])
        self.assertFalse([finding for candidate in report[0]["options"] for finding in candidate["findings"]
                          if finding["severity"] == "critical"])
        deck = Presentation(self.root / "four-inputs.pptx")
        detail_lines = [shape for shape in deck.slides[0].shapes if shape.name == "node-detail"]
        self.assertEqual(len(detail_lines), 8)
        self.assertTrue(all(shape.top + shape.height <= deck.slide_height for shape in detail_lines))
        self.assertTrue((self.root / "four-inputs-renders/001.png").is_file())

    def _measured_layout(self, vertical=False):
        boxes = ([[.05, .34, .30, .13], [.05, .52, .30, .13], [.05, .70, .30, .13], [.60, .43, .34, .22]]
                 if not vertical else
                 [[.05, .32, .28, .15], [.36, .32, .28, .15], [.67, .32, .28, .15], [.32, .68, .36, .18]])
        return {"template": "learned-nodes-v1", "title_box": [.05, .14, .9, .13],
                "nodes": [{"id": "n" + str(i), "slot": "input-" + str(i), "box": boxes[i],
                           "label": "SOURCE TEXT MUST NOT BE COPIED"} for i in range(3)] +
                         [{"id": "result", "slot": "decision", "box": boxes[3]}],
                "edges": [{"from": "n" + str(i), "to": "result"} for i in range(3)],
                "script": "THIS IS INERT DATA, NOT EXECUTABLE"}

    def test_measured_new_geometry_is_used_and_never_source_text(self):
        layouts = [self._measured_layout(), self._measured_layout(vertical=True)]
        results = []
        for i, layout in enumerate(layouts):
            pattern = dict(self.pattern, layout=layout)
            result = main(self.input, self.root / ("measured-" + str(i)), [pattern])
            results.append(result)
            deck = Presentation(self.root / ("measured-" + str(i) + ".pptx"))
            nodes = {shape.name.split(":", 1)[1]: shape for shape in deck.slides[0].shapes if shape.name.startswith("node:")}
            for expected in layout["nodes"]:
                actual = nodes[expected["id"]]
                for value, dimension, planned in zip((actual.left, actual.top, actual.width, actual.height),
                                                     (deck.slide_width, deck.slide_height) * 2, expected["box"]):
                    self.assertAlmostEqual(value / dimension, planned, places=6)
            visible = " ".join(shape.text for shape in deck.slides[0].shapes if shape.has_text_frame)
            self.assertNotIn("SOURCE TEXT", visible)
            self.assertIn("Decide whether to release", visible)
            self.assertEqual(result[0]["chosen"], "learned-template")
            self.assertEqual(result[0]["semantic"]["nodes"], 4)
            self.assertEqual(len(result[0]["pattern_application"]["layout_digest"]), 64)
        self.assertNotEqual(results[0][0]["signature"], results[1][0]["signature"])

    def test_measured_layout_node_edge_and_candidate_order_are_stable(self):
        layout = self._measured_layout()
        pattern = dict(self.pattern, layout=layout, name="Original alias")
        reversed_layout = dict(layout, nodes=list(reversed(layout["nodes"])), edges=list(reversed(layout["edges"])))
        renamed = dict(pattern, name="Renamed alias", layout=reversed_layout)
        irrelevant = dict(pattern, id="P-00000000000000000000", relation="timeline")
        one = main(self.input, self.root / "measured-order-a", [irrelevant, pattern])
        two = main(self.input, self.root / "measured-order-b", [renamed, irrelevant])
        self.assertEqual(one[0]["content_signature"], two[0]["content_signature"])
        self.assertEqual(one[0]["pattern_application"]["layout_digest"], two[0]["pattern_application"]["layout_digest"])

    def test_invalid_measured_layout_cannot_fall_back_to_a_preset(self):
        for mutation in ("missing-slot", "duplicate-id", "outside", "overlap", "unknown-edge"):
            layout = self._measured_layout()
            if mutation == "missing-slot":
                layout["nodes"].pop()
            elif mutation == "duplicate-id":
                layout["nodes"][1]["id"] = layout["nodes"][0]["id"]
            elif mutation == "outside":
                layout["nodes"][0]["box"][0] = 1
            elif mutation == "overlap":
                layout["nodes"][1]["box"] = list(layout["nodes"][0]["box"])
            else:
                layout["edges"][0]["from"] = "not-a-node"
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                main(self.input, self.root / mutation, [dict(self.pattern, layout=layout)])
            self.assertFalse((self.root / (mutation + ".pptx")).exists())

    def test_measured_dependence_graph_is_native_and_cycles_are_blocked(self):
        brief = copy.deepcopy(self.brief)
        brief["slides"][0]["relation"] = "dependence"
        self.input.write_text(json.dumps(brief), encoding="utf8")
        layout = self._measured_layout()
        layout["edges"] = [{"from": "n0", "to": "n1"}, {"from": "n1", "to": "n2"}, {"from": "n2", "to": "result"}]
        pattern = dict(self.pattern, relation="dependence", layout=layout)
        result = main(self.input, self.root / "dependence", [pattern])
        self.assertTrue(result[0]["semantic"]["paragraph_independent"])
        cyclic = copy.deepcopy(layout)
        cyclic["edges"].append({"from": "result", "to": "n0"})
        with self.assertRaises(QualityError):
            main(self.input, self.root / "cycle", [dict(pattern, layout=cyclic)])
        self.assertFalse((self.root / "cycle.pptx").exists())

    def test_context_equivalence_is_case_and_accent_insensitive(self):
        brief = dict(self.brief, audience="EJECUTÍVO")
        self.assertIsNotNone(applicable_pattern(self.brief['slides'][0], brief, [dict(self.pattern, audience="ejecutivo")]))

    def test_invalid_graph_cannot_pass_as_convergence(self):
        page = Page("FFFFFF", relation="convergence")
        page.node("one", 40, 40, 200, 70, "Evidence")
        result = page.check()
        self.assertFalse(result["pass"])
        self.assertIn("RELATION", [f["code"] for f in result["findings"]])

    def test_critical_contrast_prevents_final_output(self):
        page = Page("FFFFFF")
        page.text(40, 40, 400, 80, "Invisible information", 22, "r", "EEEEEE")
        with self.assertRaises(QualityError):
            produce([[('bad', page)]], self.root / "blocked")
        self.assertFalse((self.root / "blocked.pptx").exists())
        self.assertTrue((self.root / "blocked-qa.json").exists())
        self.assertGreater(contrast_ratio("000000", "FFFFFF"), 20)

    def test_geometry_and_fidelity_are_blocking(self):
        page = Page("FFFFFF")
        page.text(-10, 20, 400, 70, "Outside", 20, "r", "000000")
        self.assertFalse(page.check()["pass"])
        page = Page("FFFFFF")
        page.text(40, 40, 400, 70, "Changed geometry", 20, "r", "000000")
        page.reference_layout = [[.5, .5, .2, .2]]
        page.reference_tolerance = .01
        self.assertIn("FIDELITY", [f["code"] for f in page.check()["findings"]])

    def test_chart_and_table_are_native_and_editable(self):
        page = Page("FFF9EF", "Synthetic values only")
        page.chart(40, 40, 420, 260, ["Input", "Review", "Close"], [2, 8, 1], unit="Days", source="Synthetic")
        page.table(510, 50, 390, 200, [["Stage", "Days"], ["Input", "2"], ["Review", "8"]], source="Synthetic")
        report = produce([[('native-data', page)]], self.root / "data")
        deck = Presentation(self.root / "data.pptx")
        chart = next(s.chart for s in deck.slides[0].shapes if s.has_chart)
        self.assertEqual(tuple(chart.series[0].values), (2, 8, 1))
        table = next(s.table for s in deck.slides[0].shapes if s.has_table)
        table.cell(1, 1).text = "3"
        from pptx.chart.data import CategoryChartData
        replacement = CategoryChartData()
        replacement.categories = ["Input", "Review", "Close"]
        replacement.add_series("Days", [3, 8, 1])
        chart.replace_data(replacement)
        deck.save(self.root / "edited.pptx")
        reopened = Presentation(self.root / "edited.pptx")
        self.assertEqual(tuple(next(s.chart for s in reopened.slides[0].shapes if s.has_chart).series[0].values), (3, 8, 1))
        self.assertEqual(next(s.table for s in reopened.slides[0].shapes if s.has_table).cell(1, 1).text, "3")
        self.assertEqual(report[0]["editability"]["charts"], 1)
        self.assertEqual(report[0]["editability"]["tables"], 1)

    def test_nonfinite_or_unsourced_chart_data_is_rejected(self):
        page = Page("FFFFFF")
        with self.assertRaises(ValueError):
            page.chart(0, 0, 400, 200, ["A"], [float('nan')], unit="Days", source="Synthetic")
        with self.assertRaises(ValueError):
            page.chart(0, 0, 400, 200, ["A"], [2], unit="", source="")

    def test_none_or_nonstring_data_evidence_is_not_an_accepted_source(self):
        for invalid in (None, "", "  \n", 0, 7, False):
            with self.subTest(value=invalid):
                with self.assertRaises(ValueError):
                    Page("FFFFFF").chart(40, 40, 400, 200, ["A"], [2], unit="Days", source=invalid)
                with self.assertRaises(ValueError):
                    Page("FFFFFF").chart(40, 40, 400, 200, ["A"], [2], unit=invalid, source="Synthetic")
                with self.assertRaises(ValueError):
                    Page("FFFFFF").table(40, 40, 400, 200, [["A", "2"]], source=invalid)

    def test_main_rejects_absent_or_none_chart_and_table_evidence(self):
        chart = {"labels": ["A"], "values": [2], "unit": "Days", "source": "Synthetic"}
        for absent in ("unit", "source"):
            for form in ("absent", "none"):
                invalid = dict(chart)
                if form == "absent":
                    invalid.pop(absent)
                else:
                    invalid[absent] = None
                brief = {"slides": [{"title": "Synthetic", "chart": invalid}]}
                self.input.write_text(json.dumps(brief), encoding="utf8")
                with self.subTest(field=absent, form=form), self.assertRaises(ValueError):
                    main(self.input, self.root / (absent + form))
        for table in ({"rows": [["A", "2"]]}, {"rows": [["A", "2"]], "source": None}):
            self.input.write_text(json.dumps({"slides": [{"title": "Synthetic", "table": table}]}), encoding="utf8")
            with self.assertRaises(ValueError):
                main(self.input, self.root / "table-unsourced")

    def test_data_specific_source_and_chart_unit_are_visible_without_slide_source(self):
        brief = {"slides": [
            {"title": "Synthetic chart", "chart": {"labels": ["A", "B"], "values": [2, 8],
                                                     "unit": "Days", "source": "CHART-EVIDENCE-123"}},
            {"title": "Synthetic table", "table": {"rows": [["Stage", "Days"], ["A", "2"]],
                                                     "source": "TABLE-EVIDENCE-456"}},
        ]}
        self.input.write_text(json.dumps(brief), encoding="utf8")
        main(self.input, self.root / "visible-evidence")
        deck = Presentation(self.root / "visible-evidence.pptx")
        native_text = [" ".join(s.text for s in slide.shapes if s.has_text_frame) for slide in deck.slides]
        self.assertIn("Unit: Days", native_text[0])
        self.assertIn("CHART-EVIDENCE-123", native_text[0])
        self.assertIn("TABLE-EVIDENCE-456", native_text[1])
        import pypdfium2 as pdf
        doc = pdf.PdfDocument(self.root / "visible-evidence.pdf")
        try:
            text = []
            for page in doc:
                text_page = page.get_textpage()
                text.append(text_page.get_text_range())
                text_page.close()
                page.close()
            self.assertIn("Unit: Days", text[0])
            self.assertIn("CHART-EVIDENCE-123", text[0])
            self.assertIn("TABLE-EVIDENCE-456", text[1])
        finally:
            doc.close()

    def test_duplicate_slide_data_source_is_shown_once(self):
        brief = {"slides": [{"title": "Synthetic", "source": "EVIDENCE-ONCE", "chart": {
            "labels": ["A"], "values": [2], "unit": "Days", "source": "EVIDENCE-ONCE"}}]}
        self.input.write_text(json.dumps(brief), encoding="utf8")
        main(self.input, self.root / "one-source")
        deck = Presentation(self.root / "one-source.pptx")
        text = " ".join(s.text for s in deck.slides[0].shapes if s.has_text_frame)
        self.assertEqual(text.count("EVIDENCE-ONCE"), 1)

    def test_table_content_cannot_overflow_silently(self):
        page = Page("FFFFFF")
        page.table(40, 40, 200, 100, [["Label", "Value"], ["A label that cannot fit this narrow cell", "2"]], source="Synthetic")
        self.assertIn("TABLE_OVERFLOW", [f["code"] for f in page.check()["findings"]])

    def test_output_must_be_new(self):
        main(self.input, self.root / "once")
        with self.assertRaises(FileExistsError):
            main(self.input, self.root / "once")


if __name__ == "__main__":
    unittest.main()
