"""Document-only role names: past reports and runs still read, but no new run can start under them."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp-server" / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from agent_platform_mcp import cli, config, events, server
from agent_platform_mcp.tools import runner

from test_feature_tools import ActiveProjectTestCase
from test_observation import ObservationFixture

DOCUMENT_ONLY = ("investment", "quant", "investment-risk")
REPORTS = {"investment": "INVESTMENT-REPORT.md", "quant": "QUANT-REPORT.md", "investment-risk": "INVESTMENT-RISK.md"}


class DocumentOnlyNamesTest(unittest.TestCase):
    def test_names_are_document_only_everywhere(self):
        for name in DOCUMENT_ONLY:
            with self.subTest(name=name):
                self.assertIn(name, config.LEGACY_DOCUMENT_AGENTS)
                self.assertIn(name, events.ROLES)  # past run events keep reading
                self.assertNotIn(name, config.VALID_AGENTS)
                self.assertNotIn(name, config.AGENT_OUTPUTS)
                for track in config.AGENT_PREREQUISITES_BY_TRACK.values():
                    self.assertNotIn(name, track)
                self.assertNotIn(name, runner.ROLES)
                self.assertNotIn(name, cli.VALID_RUN_AGENTS)

    def test_no_runnable_entry_points_remain(self):
        import sync_claude_settings

        self.assertFalse(hasattr(server, "investment_run"))
        self.assertNotIn("investment", sync_claude_settings.ROLES)
        self.assertFalse((ROOT / "standards/agents/investment.md").exists())
        with self.assertRaises(SystemExit):
            cli.build_parser().parse_args(["run", "investment", "x", "--requirements", "r"])
        for flag in (["--as-of", "2026-01-01"], ["--parts", "thesis"]):
            with self.assertRaises(SystemExit):
                cli.build_parser().parse_args(["run", "planner", "x", *flag])


class DocumentOnlyReportsTest(ActiveProjectTestCase):
    def test_past_reports_pass_gate_and_list(self):
        from agent_platform_mcp.tools import feature

        for name, report in REPORTS.items():
            self.write_artifact("research/sample", report, agent=name)
        result = feature.gate_check("research/sample")
        self.assertTrue(result["passed"], result)
        listed = {item["file"]: item["agent"] for item in feature.list_artifacts("research/sample")["artifacts"]}
        self.assertEqual(listed, {report: name for name, report in REPORTS.items()})

    def test_document_only_name_is_not_a_gate_role(self):
        from agent_platform_mcp.tools import feature

        self.write_artifact("research/sample", "INVESTMENT-REPORT.md", agent="investment")
        for name in DOCUMENT_ONLY:
            with self.subTest(name=name), self.assertRaises(ValueError):
                feature.gate_check("research/sample", agent=name)


class DocumentOnlyRunsTest(ObservationFixture, unittest.TestCase):
    def test_new_run_under_document_only_name_is_refused(self):
        for name in DOCUMENT_ONLY:
            with self.subTest(name=name), self.assertRaises(ValueError) as caught:
                server.run_start("sample-task", name, "claude", root="test-project")
            self.assertIn("not runnable", str(caught.exception))
            self.assertNotIn("use 'investment'", str(caught.exception))
        with self.assertRaises(ValueError) as caught:
            server.run_start("sample-task", "devops", "claude", root="test-project")
        self.assertEqual(str(caught.exception), "unknown role")
        self.assertEqual(server.runs_list("test-project")["runs"], [])


if __name__ == "__main__":
    unittest.main()
