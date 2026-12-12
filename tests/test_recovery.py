import os
import subprocess
import sys
import unittest

from test_observation import ObservationFixture
from agent_platform_mcp.tools import observation, recovery, store


class RecoveryTest(ObservationFixture, unittest.TestCase):
    def test_repeated_running_transition_preserves_process_owner(self):
        run = self.start()
        first = recovery.heartbeat(run, os.getpid())
        repeated = recovery.transition(run, "running")
        self.assertEqual(repeated, first)
        self.assertEqual(recovery.resume(run)["verdict"], "running")

    def test_cli_checkpoint_resume_routing(self):
        import contextlib
        import io
        from agent_platform_mcp import cli, server
        from unittest.mock import patch
        run = self.start()
        with patch.object(cli, "_print_result"):
            self.assertEqual(cli.main(["state", "checkpoint", run, "--phase", "implementation", "--next-action", "run tests"]), 0)
            self.assertEqual(cli.main(["state", "transition", run, "interrupted"]), 0)
            self.assertEqual(cli.main(["state", "resume", run]), 0)
        self.assertEqual(server.run_resume(run)["verdict"], "resumable")
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            cli.main(["state", "continue", run, "--pid", str(os.getpid())])  # removed command

    def start(self):
        return observation.run_start("sample-task", "backend", "codex", root="test-project")["run_id"]

    def test_waiting_run_stays_waiting_when_it_ends_completed(self):
        # store.py run_ended: a waiting run that ends `completed` keeps `waiting` and its reason; other ends replace it.
        from agent_platform_mcp import cli
        from unittest.mock import patch
        reason = "verification retry budget exhausted"
        run = self.start()
        with patch.object(cli, "_print_result"):
            self.assertEqual(cli.main(["state", "transition", run, "waiting", "--reason", reason]), 0)
        observation.run_end(run, "completed")
        with store.open() as db:
            recorded = db.run(run)
            self.assertEqual((recorded["outcome"], recorded["state"]), ("completed", "waiting"))
            self.assertEqual(recorded["control"]["reason"], reason)
        self.assertNotEqual(recovery.resume(run)["verdict"], "done")
        failed = self.start()
        recovery.transition(failed, "waiting", reason)
        observation.run_end(failed, "failed")
        with store.open() as db:
            self.assertEqual(db.run(failed)["state"], "failed")

    def test_checkpoint_sequence_and_terminal_transition_guard(self):
        run = self.start()
        first = recovery.checkpoint(run, "implementation", "run verification", decisions=["keep API unchanged"])
        second = recovery.checkpoint(run, "verification", "inspect result")
        self.assertEqual((first["seq"], second["seq"]), (1, 2))
        self.assertIn("run verification", recovery.markdown(first))
        observation.run_end(run, "completed")
        self.assertEqual(recovery.resume(run)["verdict"], "done")
        with self.assertRaises(ValueError):
            recovery.transition(run, "running")

    def test_real_interruption_resume_and_workspace_divergence(self):
        (self.root / "app.py").write_text("value = 1\n")
        run = self.start()
        recovery.checkpoint(run, "verification", "rerun tests")
        process = subprocess.Popen([sys.executable, "-c", "import time; print('ready', flush=True); time.sleep(60)"],
                                   stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(process.stdout.readline().strip(), "ready")
            recovery.heartbeat(run, process.pid)
            self.assertEqual(recovery.resume(run)["verdict"], "running")
            process.terminate()
            process.wait(timeout=5)
            recovery.transition(run, "interrupted", reason="signal")
            result = recovery.resume(run)
            self.assertEqual(result["verdict"], "resumable")
            self.assertFalse(result["auto_executed"])
            self.assertIn("rerun tests", result["resume_prompt"])
            (self.root / "app.py").write_text("value = 2\n")
            result = recovery.resume(run)
            self.assertEqual(result["verdict"], "diverged")
            self.assertEqual(result["workspace_diff"], ["app.py"])
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=5)
            process.stdout.close()

    def test_stale_heartbeat_live_pid_and_missing_checkpoint(self):
        run = self.start()
        recovery.heartbeat(run, os.getpid())
        with store.open() as db, db.connection:
            db.connection.execute("UPDATE run_control SET heartbeat_at=? WHERE run_id=?", ("2000-01-01T00:00:00+00:00", run))
        self.assertEqual(recovery.resume(run)["verdict"], "running")
        recovery.transition(run, "interrupted")
        self.assertEqual(recovery.resume(run)["verdict"], "running")

    def test_cancel_and_metadata_validation(self):
        run = self.start()
        with self.assertRaises(ValueError):
            recovery.checkpoint(run, "implementation", "next", artifacts=["../outside.md"])
        recovery.transition(run, "cancelled")
        self.assertEqual(recovery.resume(run)["verdict"], "done")

    def test_snapshot_round_trip_and_prune_preserve_checkpoints(self):
        from unittest.mock import patch
        from agent_platform_mcp.tools import state_queries
        run = self.start()
        value = recovery.checkpoint(run, "implementation", "inspect tests")
        observation.run_end(run, "interrupted")
        snapshot = state_queries.export_snapshot()
        with patch.dict(os.environ, {"AGENT_PLATFORM_STATE_DB": str(self.root / "restored.db")}):
            state_queries.import_snapshot(snapshot)
            state_queries.import_snapshot(snapshot)
            with store.open() as db:
                rows = recovery.export_rows(db)
                self.assertEqual(len(rows["checkpoints"]), 1)
                self.assertIn(value["snapshot"]["fingerprint"], rows["checkpoints"][0]["payload_json"])
            self.assertEqual(state_queries.prune("2099-01-01T00:00:00Z")["removed_runs"], 0)

    def test_unregistered_project_cannot_resume(self):
        from agent_platform_mcp.tools import projects
        run = self.start()
        recovery.checkpoint(run, "implementation", "test")
        recovery.transition(run, "interrupted")
        projects.unregister("test-project")
        with self.assertRaises(ValueError):
            recovery.resume(run)

    def test_legacy_continuation_row_is_still_reported_and_skipped_on_import(self):
        # `state continue` was removed; rows written by earlier versions stay readable by resume.
        from unittest.mock import patch
        from agent_platform_mcp.tools import state_queries
        parent = self.start()
        recovery.checkpoint(parent, "implementation", "run remaining tests")
        observation.run_end(parent, "interrupted")
        child = self.start()
        recovery.heartbeat(child, os.getpid())
        with store.open() as db, db.connection:
            db.connection.execute("INSERT INTO continuations VALUES(?,?)", (parent, child))
        result = recovery.resume(parent)
        self.assertEqual((result["verdict"], result["continuation_run_id"]), ("running", child))
        snapshot = state_queries.export_snapshot()
        self.assertEqual(snapshot["continuations"], [{"parent_run_id": parent, "child_run_id": child}])
        self.assertEqual(state_queries.prune("2099-01-01T00:00:00Z")["removed_runs"], 0)
        with patch.dict(os.environ, {"AGENT_PLATFORM_STATE_DB": str(self.root / "lineage.db")}):
            self.assertEqual(state_queries.import_snapshot(snapshot)["skipped_legacy"], {"continuations": 1})
            self.assertNotIn("continuation_run_id", recovery.resume(parent))
