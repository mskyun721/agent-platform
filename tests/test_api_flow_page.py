import copy
import importlib.util
import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1] / "skills/packages/api-flow-page"
spec = importlib.util.spec_from_file_location("stepframes", PACKAGE / "scripts/stepframes.py")
stepframes = importlib.util.module_from_spec(spec)
# 패키지 디렉터리에 __pycache__ 를 남기면 스킬 해시가 달라진다
_bytecode, sys.dont_write_bytecode = sys.dont_write_bytecode, True
try:
    spec.loader.exec_module(stepframes)
finally:
    sys.dont_write_bytecode = _bytecode

HL = stepframes.HL


class StepFramesTest(unittest.TestCase):
    def setUp(self):
        self.model = json.loads((PACKAGE / "examples/order-create.json").read_text(encoding="utf-8"))

    def cells(self, xml):
        return {c.get("id"): c for c in ET.fromstring(xml).iter("mxCell")}

    def test_example_model_passes_check(self):
        self.assertEqual(stepframes.check(self.model), [])

    def test_build_writes_full_step_and_flow_files(self):
        with tempfile.TemporaryDirectory() as temp:
            written = stepframes.build(self.model, temp)
            self.assertEqual(len(written), len(self.model["steps"]) + 2)
            self.assertIn("order-create-full.drawio", written)
            self.assertIn("order-create-flow.drawio", written)
            for name in written:
                ids = [c.get("id") for c in ET.parse(Path(temp) / name).iter("mxCell")]
                self.assertEqual(len(ids), len(set(ids)), name)

    def test_step_frame_highlights_only_that_step(self):
        cells = self.cells(stepframes.render_frame(self.model, 5, "f"))  # 05 결제 승인
        highlighted = {i for i, c in cells.items() if f"strokeColor={HL}" in (c.get("style") or "")}
        self.assertEqual(highlighted, {"f-pay", "f-pg", "f-f3", "f-f4"})
        self.assertIn("dashed=1", cells["f-repo"].get("style"))      # 아직 지나지 않은 단계
        self.assertNotIn("dashed=1", cells["f-val"].get("style"))    # 이미 지난 단계
        self.assertEqual(cells["f-badge"].get("value"), "05 단계")

    def test_extra_rehighlights_passed_nodes_and_edges(self):
        cells = self.cells(stepframes.render_frame(self.model, 8, "f"))  # 08 응답
        for cell in ("f-ctl", "f-cli", "f-c1"):
            self.assertIn(f"strokeColor={HL}", cells[cell].get("style"))

    def test_full_frame_has_no_highlight_or_badge(self):
        xml = stepframes.render_frame(self.model, None, "f")
        self.assertNotIn(HL, xml)
        self.assertNotIn("f-badge", xml)

    def test_flow_labels_carry_step_numbers(self):
        cells = self.cells(stepframes.render_flow(self.model, "f"))
        self.assertEqual(cells["f-n5"].get("value"), "05. 결제 승인")
        self.assertIn("rhombus", cells["f-d1"].get("style"))

    def test_check_reports_layout_and_reference_errors(self):
        cases = {
            "상자가 겹칩니다": lambda m: m["nodes"].append({"id": "x", "parent": "app", "x": 70, "y": 120, "w": 50, "h": 20}),
            "밖으로 나갑니다": lambda m: next(n for n in m["nodes"] if n["id"] == "pay").update(x=700),
            "테두리 위에 있지 않습니다": lambda m: m["edges"][1].update(points=[[150, 136], [210, 136]]),
            "직교가 아닙니다": lambda m: m["edges"][0].update(points=[[120, 456], [100, 300], [120, 162]]),
            "선이 상자": lambda m: m["edges"].append({"id": "bad", "from": "ctl", "to": "osv", "points": [[180, 120], [360, 120]]}),
            "steps 에 없습니다": lambda m: m["nodes"][5].update(step="99"),
            "id 중복": lambda m: m["edges"].append(copy.deepcopy(m["edges"][0])),
            "extra": lambda m: m["steps"][0].update(extra=["nope"]),
        }
        for expected, mutate in cases.items():
            model = copy.deepcopy(self.model)
            mutate(model)
            errors = stepframes.check(model)
            self.assertTrue(any(expected in e for e in errors), f"{expected}: {errors}")

    def test_cli_does_not_overwrite_existing_page(self):
        with tempfile.TemporaryDirectory() as temp:
            page = Path(temp) / "page.md"
            args = [str(PACKAGE / "examples/order-create.json"), "-o", temp, "--page", str(page)]
            self.assertEqual(stepframes.main(args), 0)
            self.assertIn("drawio:order-create-05.drawio", page.read_text(encoding="utf-8"))
            page.write_text("edited", encoding="utf-8")
            self.assertEqual(stepframes.main(args), 0)
            self.assertEqual(page.read_text(encoding="utf-8"), "edited")

    def test_cli_fails_on_broken_model(self):
        with tempfile.TemporaryDirectory() as temp:
            self.model["edges"][0]["to"] = "missing"
            broken = Path(temp) / "model.json"
            broken.write_text(json.dumps(self.model), encoding="utf-8")
            self.assertEqual(stepframes.main([str(broken), "--check"]), 1)


if __name__ == "__main__":
    unittest.main()
