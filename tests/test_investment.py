import importlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp-server/src"))

from agent_platform_mcp import cli, config, events, frontmatter
from agent_platform_mcp.tools import feature, runner


class InvestmentFixture(unittest.TestCase):
    role = "investment"
    module = "investment"
    filename = "INVESTMENT-REPORT.md"
    title = "INVESTMENT REPORT"
    sections = ("Summary", "Evidence, Thesis and Counterevidence", "Strategy and Statistics",
                "Risk: Exposure, Scenarios, Controls", "Counter-review", "Development Handoff", "Skill Usage")

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.directory = self.root / "docs/research/sample"
        self.directory.mkdir(parents=True)
        env = patch.dict(os.environ, {"AGENT_PLATFORM_ALLOWED_PROJECT_ROOTS": str(self.root)})
        env.start()
        self.addCleanup(env.stop)

    def run_report(self, **kwargs):
        module = importlib.import_module(f"agent_platform_mcp.tools.{self.module}")
        return module.run("research/sample", requirements="전략의 근거와 반대 근거 검토",
                          as_of="2026-09-23", cli="codex", root=self.root, **kwargs)

    def report(self):
        return f"# {self.title}: research/sample\n\n" + "".join(
            f"## {i}. {section}\nINSUFFICIENT; not run.\n" for i, section in enumerate(self.sections, 1))


class InvestmentTest(InvestmentFixture):
    def test_cli_accepts_investment_and_dry_run_is_read_only(self):
        self.assertIn(self.role, cli.VALID_RUN_AGENTS)
        with patch.object(cli, "_print_result") as output, patch.object(runner, "run_cli") as execute:
            code = cli.main(["run", self.role, "research/sample", "--root", str(self.root),
                             "--requirements", "검토", "--as-of", "2026-09-23", "--dry-run"])
        self.assertEqual(code, 0)
        result = output.call_args.args[0]
        self.assertEqual(result["project_dir"], str(self.root))
        self.assertEqual(result["command"][result["command"].index("--sandbox") + 1], "read-only")
        source = (ROOT / f"standards/agents/{self.role}.md").read_text().strip()
        self.assertEqual(result["command"][-1].count(source), 1)
        self.assertIn("2026-09-23", result["command"][-1])
        self.assertEqual(list(self.directory.iterdir()), [])
        execute.assert_not_called()

    def test_valid_report_is_draft_and_recognized_by_gate(self):
        with patch.object(runner, "run_cli", return_value=subprocess.CompletedProcess([], 0, self.report(), "")):
            result = self.run_report()
        report = self.directory / self.filename
        self.assertEqual(result["artifact_status"], "draft")
        self.assertEqual(frontmatter.read(report)["agent"], self.role)
        self.assertEqual(frontmatter.read(report)["status"], "draft")
        self.assertEqual(frontmatter.read(report)["as_of"], "2026-09-23")
        self.assertTrue(feature.gate_check("research/sample", root=self.root, agent=self.role)["passed"])
        self.assertIn(self.role, events.ROLES)
        for outputs in config.AGENT_OUTPUTS_BY_TRACK.values():
            self.assertEqual(outputs[self.role], [self.filename])
        for prereqs in config.AGENT_PREREQUISITES_BY_TRACK.values():
            self.assertEqual(prereqs[self.role], [])

    def test_invalid_and_unsuccessful_output_cannot_pass_gate(self):
        for body, code in [("unstructured private output", 0), (self.report(), 1)]:
            with self.subTest(code=code), patch.object(runner, "run_cli", return_value=subprocess.CompletedProcess([], code, body, "")):
                result = self.run_report()
                self.assertTrue(result["artifact_invalid"])
                self.assertFalse(feature.gate_check("research/sample", root=self.root)["passed"])
                self.assertNotIn("unstructured private output", Path(result["output_path"]).read_text())

    def test_invalid_inputs_fail_before_execution(self):
        module = importlib.import_module(f"agent_platform_mcp.tools.{self.module}")
        for requirements, as_of in [("", "2026-09-23"), ("review", "2026-02-30"),
                                    ("review", "20260923"), ("review", "2026-09-23\nstatus: approved")]:
            with self.subTest(as_of=as_of), patch.object(runner, "run_cli") as execute:
                with self.assertRaises(ValueError):
                    module.run("research/sample", requirements=requirements, as_of=as_of, root=self.root)
                execute.assert_not_called()

    def test_output_symlink_is_rejected_after_execution(self):
        outside = self.root / "untouched.md"
        outside.write_text("unchanged")
        def execute(*args):
            (self.directory / self.filename).symlink_to(outside)
            return subprocess.CompletedProcess([], 0, self.report(), "")
        with patch.object(runner, "run_cli", side_effect=execute):
            with self.assertRaisesRegex(ValueError, "symlink"):
                self.run_report()
        self.assertEqual(outside.read_text(), "unchanged")


class InvestmentPartsTest(InvestmentFixture):
    """One investment role: requested parts, the counter-review run and legacy merged-role reports."""

    def read(self):
        return (self.directory / self.filename).read_text()

    def section(self, text, heading):
        body = text.split(f"## {heading}\n", 1)[1]
        return body.split("\n## ", 1)[0].strip()

    def author(self, counter="author wrote a counter-review"):
        report = self.report().replace("## 5. Counter-review\nINSUFFICIENT; not run.", "## 5. Counter-review\n" + counter)
        with patch.object(runner, "run_cli", return_value=subprocess.CompletedProcess([], 0, report, "")):
            return self.run_report()

    def challenge(self, stdout, cli="claude"):
        module = importlib.import_module("agent_platform_mcp.tools.investment")
        with patch.object(runner, "run_cli", return_value=subprocess.CompletedProcess([], 0, stdout, "")) as execute:
            result = module.run("research/sample", requirements="반대 검토", as_of="2026-09-23", cli=cli,
                                root=self.root, parts=["challenge"])
        return result, execute

    def test_requested_parts_reach_the_prompt_and_the_author_cannot_fill_counter_review(self):
        result = self.run_report(dry_run=True, parts=["risk"])
        self.assertEqual(result["parts"], ["risk"])
        prompt = result["command"][-1]
        self.assertIn("요청 관점: risk", prompt)
        self.assertIn("## 2. Evidence, Thesis and Counterevidence, ## 3. Strategy and Statistics", prompt)
        self.author()
        self.assertEqual(self.section(self.read(), "5. Counter-review"), "not_reviewed")
        self.assertTrue(feature.gate_check("research/sample", root=self.root, agent=self.role)["passed"])

    def test_invalid_parts_fail_before_execution(self):
        module = importlib.import_module("agent_platform_mcp.tools.investment")
        for parts in (["challenge", "thesis"], ["quant"], [], "risk"):
            with self.subTest(parts=parts), patch.object(runner, "run_cli") as execute, self.assertRaises(ValueError):
                module.run("research/sample", requirements="r", as_of="2026-09-23", root=self.root, parts=parts)
            execute.assert_not_called()
        with patch.object(cli, "_print_result"), self.assertRaises(SystemExit):
            cli.main(["run", "investment", "research/sample", "--parts", "quant"])

    def test_challenge_fills_only_counter_review_and_resets_approval(self):
        with self.assertRaises(FileNotFoundError):
            self.challenge("unused")
        self.author()
        text = self.read().replace("status: draft", "status: approved")
        (self.directory / self.filename).write_text(text)
        (self.directory / "NOTES.md").write_text("---\nagent: investment\nfeature: research/sample\nstatus: draft\n"
                                                 "created: 2026-09-23\nupdated: 2026-09-23\n---\n# private author notes\n")
        review = "# INVESTMENT COUNTER-REVIEW: research/sample\n## 5. Counter-review\ndispute: source S1 postdates as_of.\n"
        result, execute = self.challenge(review)
        prompt = execute.call_args.args[1][-1]
        self.assertIn(str(self.directory / self.filename), prompt)
        self.assertNotIn("NOTES.md", prompt)
        self.assertNotIn("private author notes", prompt)
        updated = self.read()
        self.assertEqual(self.section(updated, "5. Counter-review"), "dispute: source S1 postdates as_of.")
        for heading in ("2. Evidence, Thesis and Counterevidence", "6. Development Handoff"):
            self.assertEqual(self.section(updated, heading), self.section(text, heading))
        meta = frontmatter.read(self.directory / self.filename)
        self.assertEqual((meta["status"], meta["counter_review_backend"], meta["ai_backend"]), ("draft", "claude", "codex"))
        self.assertEqual(result["warnings"], [])
        _, _ = self.challenge(review.replace("S1", "S2"), cli="codex")
        self.assertIn("S2", self.read())

    def test_same_backend_warns_and_invalid_challenge_leaves_report_unchanged(self):
        self.author()
        before = self.read()
        result, _ = self.challenge("free text without the section", cli="claude")
        self.assertTrue(result["artifact_invalid"])
        self.assertEqual(self.read(), before)
        result, _ = self.challenge("# INVESTMENT COUNTER-REVIEW: research/sample\n## 5. Counter-review\nagree.\n", cli="codex")
        self.assertIn("author's backend", result["warnings"][0])

    def test_merged_roles_are_gone_but_their_reports_stay_valid(self):
        from agent_platform_mcp import server
        for role in ("quant", "investment-risk"):
            self.assertNotIn(role, cli.VALID_RUN_AGENTS)
            self.assertNotIn(role, config.VALID_AGENTS)
            self.assertIn(role, events.ROLES)  # past runs still read
            self.assertFalse((ROOT / f"standards/agents/{role}.md").exists())
        self.assertFalse(hasattr(server, "quant_run") or hasattr(server, "investment_risk_run"))
        from agent_platform_mcp.tools import observation, projects, store
        projects.register(str(self.root), "legacy-roles")
        db_path = self.root / "state.db"
        with patch.dict(os.environ, {"AGENT_PLATFORM_STATE_DB": str(db_path)}):
            for role in ("quant", "investment-risk"):
                with self.assertRaisesRegex(ValueError, "not runnable"):
                    observation.run_start("research/sample", role, "codex", root="legacy-roles")
                with patch.object(cli, "_print_result") as printed, patch("sys.stderr"):
                    self.assertNotEqual(cli.main(["state", "start", "research/sample", "--role", role,
                                                  "--backend", "codex", "--root", "legacy-roles"]), 0)
                printed.assert_not_called()
            # A past run recorded under a merged name stays readable.
            started = observation.run_start("research/sample", "investment", "codex", root="legacy-roles")
            run_id = started["run_id"]
            self.assertTrue(started["observability"]["stored"], started)
            from uuid import uuid4
            with store.open() as db:
                event = events.RunEvent(**{**json.loads(db.connection.execute(
                    "SELECT event_json FROM runs WHERE run_id=?", (run_id,)).fetchone()[0]), "role": "quant",
                    "run_id": str(uuid4()), "event_id": str(uuid4())})
                self.assertTrue(db.record_event(event))
                self.assertEqual(db.run(event.run_id)["role"], "quant")
        for name, agent in (("QUANT-REPORT.md", "quant"), ("INVESTMENT-RISK.md", "investment-risk")):
            (self.directory / name).write_text(f"---\nagent: {agent}\nfeature: research/sample\nstatus: approved\n"
                                               f"created: 2026-09-20\nupdated: 2026-09-20\nas_of: 2026-09-20\n---\n\n# legacy\n")
        gate = feature.gate_check("research/sample", root=self.root)
        legacy = {item["file"]: item for item in gate["files"] if item["file"] in ("QUANT-REPORT.md", "INVESTMENT-RISK.md")}
        self.assertEqual(set(legacy), {"QUANT-REPORT.md", "INVESTMENT-RISK.md"})
        self.assertTrue(all(not item["errors"] for item in legacy.values()), legacy)
        self.assertTrue(gate["passed"], gate)
        listed = feature.list_artifacts("research/sample", root=self.root)
        self.assertEqual({item["agent"] for item in listed["artifacts"] if item["file"] in legacy}, {"quant", "investment-risk"})


class SectionHelpers(InvestmentFixture):
    """Helpers for section-level update tests."""

    def module(self):
        return importlib.import_module("agent_platform_mcp.tools.investment")

    def call(self, stdout, *, parts=None, cli="codex", code=0):
        with patch.object(runner, "run_cli", return_value=subprocess.CompletedProcess([], code, stdout, "")) as execute:
            result = self.module().run("research/sample", requirements="검토", as_of="2026-09-23", cli=cli,
                                       root=self.root, parts=parts)
        return result, execute

    def full(self, marks):
        bodies = {i: marks.get(i, f"body {i}") for i in range(1, 8)}
        return f"# {self.title}: research/sample\n\n" + "".join(
            f"## {i}. {section}\n{bodies[i]}\n\n" for i, section in enumerate(self.sections, 1))

    def path(self):
        return self.directory / self.filename

    def section(self, text, number):
        heading = f"## {number}. {self.sections[number - 1]}"
        lines = text.split("\n")
        start = next(i for i, line in enumerate(lines) if line.rstrip() == heading) + 1
        end = next((i for i in range(start, len(lines)) if lines[i].startswith("## ")), len(lines))
        return "\n".join(lines[start:end])

    def challenge_output(self, text):
        return f"# INVESTMENT COUNTER-REVIEW: research/sample\n## 5. Counter-review\n{text}\n"


class InvestmentSectionUpdateTest(SectionHelpers):
    """H-1, M-1, L-1: section-level updates of an existing report and the shared heading rule."""

    def test_full_then_challenge_then_risk_only_keeps_other_sections_and_marks_counter_review_stale(self):
        self.call(self.full({2: "IMPORTANT THESIS", 3: "STRATEGY V1", 4: "RISK V1", 6: "HANDOFF V1"}))
        self.call(self.challenge_output("REAL COUNTER"), parts=["challenge"], cli="claude")
        before = self.path().read_text()
        result, _ = self.call(self.full({2: "not_reviewed", 3: "not_reviewed", 4: "RISK V2", 6: "HANDOFF V2"}),
                              parts=["risk"])
        after = self.path().read_text()
        for number in (1, 2, 3, 6, 7):
            self.assertEqual(self.section(after, number), self.section(before, number), number)
        self.assertIn("IMPORTANT THESIS", after)
        self.assertIn("RISK V2", self.section(after, 4))
        counter = self.section(after, 5).strip().split("\n")
        self.assertTrue(counter[0].startswith("STALE:") and "Risk: Exposure, Scenarios, Controls" in counter[0], counter)
        self.assertIn("REAL COUNTER", counter)
        self.assertIn("counter-review marked stale", result["warnings"][0])
        self.assertEqual(frontmatter.read(self.path())["status"], "draft")
        # The same content again changes nothing in the reviewed sections: no second STALE line.
        self.call(self.full({4: "RISK V2"}), parts=["risk"])
        self.assertEqual(self.path().read_text().count("STALE:"), 1)
        self.assertTrue(feature.gate_check("research/sample", root=self.root, agent=self.role)["passed"])

    def test_full_run_on_an_existing_report_rewrites_all_author_sections_but_keeps_counter_review(self):
        self.call(self.full({1: "SUMMARY V1", 2: "THESIS V1", 6: "HANDOFF V1", 7: "SKILLS V1"}))
        self.call(self.challenge_output("REAL COUNTER"), parts=["challenge"], cli="claude")
        same = self.full({1: "SUMMARY V1", 2: "THESIS V1", 6: "HANDOFF V1", 7: "SKILLS V1", 5: "author tried"})
        before = self.path().read_text()
        self.call(same)  # identical author sections: nothing to mark
        self.assertEqual(self.section(self.path().read_text(), 5), self.section(before, 5))
        with patch.object(runner, "run_cli", return_value=subprocess.CompletedProcess(
                [], 0, self.full({1: "SUMMARY V2", 2: "THESIS V1", 6: "HANDOFF V2", 7: "SKILLS V2", 5: "author tried"}), "")):
            result = self.module().run("research/sample", requirements="검토", as_of="2026-10-01", cli="codex",
                                       root=self.root)
        text = self.path().read_text()
        for number, value in ((1, "SUMMARY V2"), (2, "THESIS V1"), (6, "HANDOFF V2"), (7, "SKILLS V2")):
            self.assertEqual(self.section(text, number).strip(), value, number)
        counter = self.section(text, 5).strip().split("\n")
        self.assertTrue(counter[0].startswith("STALE:") and "1. Summary" in counter[0] and "6. Development Handoff" in counter[0])
        self.assertIn("REAL COUNTER", counter)
        self.assertNotIn("author tried", text)
        self.assertEqual(result["kept_sections"], ["5. Counter-review"])
        self.assertEqual(str(frontmatter.read(self.path())["as_of"]), "2026-10-01")

    def test_partial_run_keeps_summary_handoff_and_skill_usage_byte_for_byte(self):
        self.call(self.full({1: "SUMMARY V1", 6: "HANDOFF V1", 7: "SKILLS V1"}))
        result, _ = self.call(self.full({1: "SUMMARY V2", 4: "RISK V2", 6: "HANDOFF V2", 7: "SKILLS V2"}), parts=["risk"])
        text = self.path().read_text()
        self.assertEqual([self.section(text, n).strip() for n in (1, 4, 6, 7)], ["SUMMARY V1", "RISK V2", "HANDOFF V1", "SKILLS V1"])
        self.assertNotIn("4. Risk: Exposure, Scenarios, Controls", result["kept_sections"])
        self.assertIn("1. Summary", result["kept_sections"])

    def test_unfilled_counter_review_is_not_marked_and_unchanged_part_keeps_it_clean(self):
        self.call(self.full({4: "RISK V1"}))
        self.call(self.full({4: "RISK V2"}), parts=["risk"])
        self.assertEqual(self.section(self.path().read_text(), 5).strip(), "not_reviewed")

    def test_partial_run_on_a_missing_report_writes_the_whole_report(self):
        result, _ = self.call(self.full({2: "not_reviewed", 3: "not_reviewed", 4: "RISK ONLY"}), parts=["risk"])
        text = self.path().read_text()
        self.assertFalse(result["artifact_invalid"])
        self.assertIn("RISK ONLY", text)
        self.assertEqual(self.section(text, 5).strip(), "not_reviewed")
        self.assertNotIn("kept_sections", result)

    def test_invalid_author_output_leaves_an_existing_report_unchanged(self):
        self.call(self.full({2: "IMPORTANT THESIS"}))
        before = self.path().read_text()
        result, _ = self.call("unstructured", parts=["risk"])
        self.assertTrue(result["artifact_invalid"])
        self.assertEqual(self.path().read_text(), before)

    def test_old_format_and_placeholder_reports_are_refused_before_any_cli_run(self):
        old = ("---\nagent: investment\nfeature: research/sample\nstatus: approved\ncreated: 2026-09-20\n"
               "updated: 2026-09-20\nas_of: 2026-09-20\n---\n\n# INVESTMENT REPORT: research/sample\n\n"
               + "".join(f"## {i}. {name}\nold\n\n" for i, name in enumerate(
                   ("Summary", "Evidence", "Thesis and Counterevidence", "Risks and Validation", "Development Handoff",
                    "Skill Usage"), 1)))
        placeholder = ("---\nagent: investment\nfeature: research/sample\nstatus: draft\ncreated: 2026-09-20\n"
                       "updated: 2026-09-20\nartifact_invalid: true\nmasked_lines: 0\n---\n\n"
                       "# INVESTMENT REPORT: research/sample\n\nReport rejected by format validation. Raw output was not retained.\n")
        for name, text, expected in (("old", old, "missing sections: ## 2. Evidence, Thesis and Counterevidence"),
                                     ("placeholder", placeholder, "failed-validation placeholder")):
            for parts in (["challenge"], ["risk"]):
                with self.subTest(report=name, parts=parts):
                    self.path().write_text(text)
                    with patch.object(runner, "run_cli") as execute, self.assertRaisesRegex(ValueError, expected):
                        self.module().run("research/sample", requirements="r", as_of="2026-09-23", cli="codex",
                                          root=self.root, parts=parts)
                    execute.assert_not_called()
                    self.assertEqual(self.path().read_text(), text)
        # A full author run is the documented way to bring an old report to the current format.
        self.path().write_text(old)
        self.call(self.full({2: "NEW"}))
        self.assertIn("NEW", self.path().read_text())

    def test_trailing_spaces_and_crlf_headings_validate_and_splice_the_same_way(self):
        spaced = self.full({2: "THESIS"}).replace("## 5. Counter-review\n", "## 5. Counter-review   \n")
        result, _ = self.call(spaced)
        self.assertFalse(result["artifact_invalid"])
        self.assertEqual(self.section(self.path().read_text(), 5).strip(), "not_reviewed")
        crlf = self.path().read_text().replace("## 6. Development Handoff\n", "## 6. Development Handoff \r\n")
        self.path().write_bytes(crlf.encode())
        result, _ = self.call("# INVESTMENT COUNTER-REVIEW: research/sample\r\n## 5. Counter-review \r\nagree.\r\n",
                              parts=["challenge"], cli="claude")
        self.assertFalse(result["artifact_invalid"], result)
        text = self.path().read_bytes().decode()
        self.assertIn("agree.", self.section(text, 5))
        self.assertIn("THESIS", self.section(text, 2))
        self.assertIn("## 6. Development Handoff \r\nbody 6", text)  # untouched sections keep their bytes

    def test_challenge_output_with_an_extra_section_heading_is_rejected(self):
        self.call(self.full({2: "THESIS"}))
        before = self.path().read_text()
        result, _ = self.call(self.challenge_output("first finding\n## Disagreements\nSECOND PART"),
                              parts=["challenge"], cli="claude")
        self.assertTrue(result["artifact_invalid"])
        self.assertIn("unexpected heading: ## Disagreements", result["invalid_reason"])
        self.assertEqual(self.path().read_text(), before)
        # A level-3 sub-heading is section content and stays whole.
        self.call(self.challenge_output("first finding\n### Disagreements\nSECOND PART"), parts=["challenge"], cli="claude")
        self.assertIn("SECOND PART", self.section(self.path().read_text(), 5))


class InvestmentReportEdgeTest(SectionHelpers):
    """Second review L-1..L-3: line endings, repeated STALE, failed full runs, missing front-matter."""

    def test_identical_rerun_on_a_crlf_report_is_not_stale_and_keeps_crlf(self):
        self.call(self.full({4: "RISK V1"}))
        self.path().write_bytes(self.path().read_bytes().replace(b"\n", b"\r\n"))
        self.call(self.challenge_output("REAL COUNTER"), parts=["challenge"], cli="claude")
        result, _ = self.call(self.full({4: "RISK V1"}), parts=["risk"])
        data = self.path().read_bytes()
        self.assertNotIn(b"STALE:", data)
        self.assertFalse([w for w in result["warnings"] if "stale" in w])
        self.assertEqual(data.count(b"\n"), data.count(b"\r\n"), "mixed line endings")
        self.call(self.full({4: "RISK V2"}), parts=["risk"])
        data = self.path().read_bytes()
        self.assertIn(b"STALE:", data)
        self.assertEqual(data.count(b"\n"), data.count(b"\r\n"), "mixed line endings after a change")

    def test_a_further_change_on_a_stale_report_is_reported_and_merged_into_one_line(self):
        self.call(self.full({3: "STRATEGY V1", 4: "RISK V1"}))
        self.call(self.challenge_output("REAL COUNTER"), parts=["challenge"], cli="claude")
        self.call(self.full({4: "RISK V2"}), parts=["risk"])
        result, _ = self.call(self.full({3: "STRATEGY V2"}), parts=["strategy"])
        text = self.path().read_text()
        self.assertEqual(text.count("STALE:"), 1)
        stale = next(line for line in text.split("\n") if line.startswith("STALE:"))
        self.assertIn("3. Strategy and Statistics", stale)
        self.assertIn("4. Risk: Exposure, Scenarios, Controls", stale)
        self.assertIn("counter-review marked stale: 3. Strategy and Statistics", result["warnings"])
        self.assertIn("REAL COUNTER", text)

    def test_failed_full_run_leaves_an_old_format_report_untouched(self):
        old = ("---\nagent: investment\nfeature: research/sample\nstatus: approved\ncreated: 2026-09-20\n"
               "updated: 2026-09-20\n---\n\n# INVESTMENT REPORT: research/sample\n\n## 1. Summary\nOLD APPROVED CONTENT\n")
        self.path().write_text(old)
        result, execute = self.call("garbage")
        execute.assert_called_once()
        self.assertTrue(result["artifact_invalid"])
        self.assertIn("unchanged", result["error"])
        self.assertEqual(self.path().read_text(), old)

    def test_report_without_front_matter_is_refused_before_any_cli_run(self):
        body = self.full({2: "THESIS"})
        self.path().write_text(body)
        for parts in (["risk"], ["challenge"]):
            with self.subTest(parts=parts), patch.object(runner, "run_cli") as execute, \
                    self.assertRaisesRegex(ValueError, "front-matter missing"):
                self.module().run("research/sample", requirements="r", as_of="2026-09-23", cli="codex",
                                  root=self.root, parts=parts)
            execute.assert_not_called()
        self.assertEqual(self.path().read_text(), body)
