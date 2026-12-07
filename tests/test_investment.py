import importlib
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
