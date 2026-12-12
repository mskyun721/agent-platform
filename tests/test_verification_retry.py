import sys
import unittest
from unittest.mock import patch

from test_observation import ObservationFixture
from agent_platform_mcp import config
from agent_platform_mcp.tools import feature, store


class VerificationRetryTest(ObservationFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.source = self.root / "app.py"
        self.source.write_text("value = 1\n")
        self.settings = {"verify_profiles": {"fixture": {"argv": [sys.executable, "-c", "import app; assert app.value == 1"]}}}
        for mock in (patch.object(config, "agent_config", return_value=self.settings),
                     patch.object(feature, "agent_config", return_value=self.settings)):
            mock.start()
            self.addCleanup(mock.stop)

    def gate(self, verify=False):
        return feature.gate_check("sample-task", root="test-project", verify=verify, verify_profile="fixture")

    def test_actual_failure_retries_are_bounded_and_waiting(self):
        self.settings["retry"] = {"verification": {"max_attempts": 2, "max_minutes": 1}}
        self.source.write_text("value = 2\n")
        result = self.gate(True)
        self.assertEqual(len(result["retry"]["attempts"]), 2)
        self.assertTrue(result["retry"]["exhausted"])
        self.assertEqual(result["run_state"], "waiting")
        with store.open() as db:
            self.assertEqual(db.connection.execute("SELECT state FROM run_control WHERE run_id=?", (result["verification_run_id"],)).fetchone()[0], "waiting")

    def test_default_is_one_and_success_does_not_repeat(self):
        result = self.gate(True)
        self.assertEqual(len(result["retry"]["attempts"]), 1)
        self.assertFalse(result["retry"]["exhausted"])
        self.assertEqual(result["verification_status"], "passed")
        self.assertNotIn("evidence", result)

    def test_real_timeout_obeys_total_budget(self):
        self.settings["retry"] = {"verification": {"max_attempts": 5, "max_minutes": 0.002}}
        self.settings["verify_profiles"]["fixture"]["argv"] = [sys.executable, "-c", "import time; time.sleep(60)"]
        result = self.gate(True)
        self.assertEqual(len(result["retry"]["attempts"]), 1)
        self.assertTrue(result["retry"]["exhausted"])

    def test_invalid_budget_cannot_execute(self):
        from agent_platform_mcp.tools import verification
        from unittest.mock import patch
        self.settings["retry"] = {"verification": {"max_attempts": 100}}
        with patch.object(verification, "_attempt", side_effect=AssertionError("must not execute")):
            with self.assertRaises(ValueError):
                self.gate(True)


class EvidenceLinkageRemovedTest(ObservationFixture, unittest.TestCase):
    """The evidence linkage was removed; gate verification and handoff policy are unchanged."""

    def test_evidence_argument_and_flag_are_gone(self):
        import contextlib
        import inspect
        import io
        from agent_platform_mcp import cli, server
        from agent_platform_mcp.tools import handoff, verification
        for function in (feature.gate_check, handoff.validate, server.feature_gate_check, server.handoff_validate):
            fn = getattr(function, "fn", function)
            self.assertNotIn("evidence", inspect.signature(fn).parameters)
        for function in (verification.run, verification._attempt):
            self.assertFalse({"collect_evidence", "ac_ids"} & set(inspect.signature(function).parameters))
        self.assertNotIn("tools/evidence.py", " ".join(verification.VERIFIER_FILES))
        for argv in (["gate-check", "sample-task", "--evidence"], ["handoff", "planner", "reviewer", "sample-task", "--evidence"]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.main(argv)

    def test_handoff_output_has_no_evidence_fields(self):
        from agent_platform_mcp.tools import handoff
        output = handoff.validate("backend", "reviewer", "sample-task", root="test-project", verify=False)
        self.assertFalse({"evidence", "approved_fingerprint"} & set(output))
        self.assertNotIn("evidence", output["gate_check"])


class UnsupportedSettingTest(ObservationFixture, unittest.TestCase):
    """L-2: gate.evidence_enforced is reported by the gate and doctor, never silently ignored."""

    def test_gate_and_doctor_report_evidence_enforced(self):
        from agent_platform_mcp.tools import doctor
        base = feature.gate_check("sample-task", root="test-project")
        self.assertNotIn("config_warnings", base)
        settings = {"gate": {"evidence_enforced": True}}
        with patch.object(config, "agent_config", return_value=settings), \
                patch.object(feature, "agent_config", return_value=settings):
            result = feature.gate_check("sample-task", root="test-project")
            with patch.object(doctor.shutil, "which", return_value=None), \
                    patch.object(doctor, "hooks", return_value={}), patch.object(doctor, "hosts", return_value={}), \
                    patch.object(doctor, "observation_status", return_value={}):
                diagnosed = doctor.diagnose("test-project")
        self.assertEqual(len(result["config_warnings"]), 1)
        self.assertIn("gate.evidence_enforced is not supported", result["config_warnings"][0])
        self.assertEqual(result["passed"], base["passed"])  # reported, not enforced either way
        self.assertEqual(diagnosed["config_warnings"], result["config_warnings"])
        with patch.object(config, "agent_config", return_value={}):
            self.assertEqual(config.unsupported_settings(), [])
