import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


class HostSyncTest(unittest.TestCase):
    def repo(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        for rel in ("standards/agents", ".claude/agents", ".claude/commands"):
            shutil.copytree(ROOT / rel, tmp / rel)
        for rel in ("AGENTS.md", ".mcp.json", ".agent-config.json"):
            shutil.copy(ROOT / rel, tmp / rel)
        return tmp

    def test_render_covers_every_role_and_command(self):
        import sync_hosts
        repo = self.repo()
        files = sync_hosts.render(repo)
        roles = {p.stem for p in (repo / "standards/agents").glob("*.md")}
        self.assertEqual({p.name.removesuffix(".agent.md") for p in files if p.parts[:2] == (".github", "agents")}, roles)
        self.assertIn(Path("GEMINI.md"), files)
        settings = json.loads(files[Path(".gemini/settings.json")])
        self.assertEqual(settings["mcpServers"]["agent-platform"]["command"], "uv")
        commands = {p.stem for p in (repo / ".claude/commands").glob("*.md")}
        self.assertEqual({p.stem for p in files if p.parts[:2] == (".gemini", "commands")}, commands)
        feature = files[Path(".gemini/commands/new-feature.toml")]
        self.assertIn("{{args}}", feature)
        self.assertNotIn("$ARGUMENTS", feature)
        body = (repo / "standards/agents/reviewer.md").read_text().strip()
        self.assertIn(body, files[Path(".github/agents/reviewer.agent.md")])

    def test_check_detects_manual_edit_and_sync_repairs(self):
        import sync_hosts
        repo = self.repo()
        self.assertTrue(sync_hosts.sync_all(repo, check=True))
        sync_hosts.sync_all(repo, check=False)
        self.assertEqual(sync_hosts.sync_all(repo, check=True), [])
        (repo / ".gemini/commands/handoff.toml").write_text("tampered")
        self.assertEqual(sync_hosts.sync_all(repo, check=True), [".gemini/commands/handoff.toml"])

    def test_orphaned_generated_files_are_reported_and_removed_but_hand_written_files_stay(self):
        import sync_hosts
        import sync_claude_settings
        repo = self.repo()
        sync_hosts.sync_all(repo, check=False)
        sync_claude_settings.prune_orphan_agents(repo)    # start from a clean copy of the live adapters
        (repo / "standards/agents/qa.md").unlink()        # a removed role source
        (repo / ".claude/commands/doctor.md").unlink()    # a removed command source
        hand = {repo / ".github/agents/custom.agent.md": "---\nname: custom\n---\nhand-written\n",
                repo / ".gemini/commands/mine.toml": 'description = "mine"\nprompt = "hand"\n',
                repo / ".claude/agents/custom.md": "---\nname: custom\n---\nhand-written\n",
                # Mentions the marker text but not as the generated header line: still hand-written.
                repo / ".github/agents/notes.agent.md": "---\nname: notes\n---\nsee <!-- generated from standards/agents/gone.md; edit the source, then run scripts/sync_hosts.py -->\n"}
        for path, text in hand.items():
            path.write_text(text)
        expected = [".gemini/commands/doctor.toml", ".github/agents/qa.agent.md"]
        self.assertEqual(sync_hosts.sync_all(repo, check=True), expected)
        self.assertEqual(sync_claude_settings.prune_orphan_agents(repo, check=True), ["qa.md"])
        self.assertTrue(all((repo / rel).exists() for rel in expected))  # --check never deletes
        self.assertEqual(sync_hosts.sync_all(repo, check=False), expected)
        self.assertEqual(sync_claude_settings.prune_orphan_agents(repo, check=False), ["qa.md"])
        self.assertFalse(any((repo / rel).exists() for rel in expected) or (repo / ".claude/agents/qa.md").exists())
        self.assertTrue(all(path.read_text() == text for path, text in hand.items()))
        self.assertEqual(sync_hosts.sync_all(repo, check=True), [])
        self.assertEqual(sync_claude_settings.prune_orphan_agents(repo, check=True), [])

    def test_orphan_scan_skips_directories_undecodable_and_non_regular_files(self):
        import os
        import sync_hosts
        import sync_claude_settings
        repo = self.repo()
        sync_hosts.sync_all(repo, check=False)
        sync_claude_settings.prune_orphan_agents(repo)
        (repo / ".claude/agents/notes.md").write_bytes(b"---\nname: x\n---\n\xff\xfe not utf-8\n")
        (repo / ".github/agents/broken.agent.md").write_bytes(b"\x80\x81")
        (repo / ".gemini/commands/bin.toml").write_bytes(b"\xff")
        (repo / ".github/agents/drafts.agent.md").mkdir()
        (repo / ".claude/agents/folder.md").mkdir()
        (repo / ".gemini/commands/dir.toml").mkdir()
        os.mkfifo(repo / ".claude/agents/pipe.md")
        os.mkfifo(repo / ".github/agents/pipe.agent.md")
        self.assertEqual(sync_hosts.sync_all(repo, check=True), [])
        self.assertEqual(sync_claude_settings.prune_orphan_agents(repo, check=True), [])
        script = [sys.executable, str(ROOT / "scripts/sync_claude_settings.py"), "--repo-root", str(repo), "--agents-only"]
        for extra in ([], ["--check"]):
            done = subprocess.run([*script, *extra], capture_output=True, text=True, timeout=30)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertTrue((repo / ".claude/agents/notes.md").exists() and (repo / ".github/agents/drafts.agent.md").is_dir())

    def test_cli_check_fails_on_an_orphan(self):
        repo = self.repo()
        script = [sys.executable, str(ROOT / "scripts/sync_claude_settings.py"), "--repo-root", str(repo)]
        subprocess.run([*script, "--agents-only"], capture_output=True, timeout=30, check=True)
        (repo / "standards/agents/cicd.md").unlink()
        check = subprocess.run([*script, "--agents-only", "--check"], capture_output=True, text=True, timeout=30)
        self.assertEqual(check.returncode, 1, check.stdout + check.stderr)
        self.assertIn("cicd.md", check.stdout)
        subprocess.run([*script, "--agents-only"], capture_output=True, timeout=30, check=True)
        self.assertFalse((repo / ".claude/agents/cicd.md").exists() or (repo / ".github/agents/cicd.agent.md").exists())
        self.assertEqual(subprocess.run([*script, "--agents-only", "--check"], capture_output=True, timeout=30).returncode, 0)

    def test_mcp_env_values_are_never_copied(self):
        import sync_hosts
        repo = self.repo()
        cfg = json.loads((repo / ".mcp.json").read_text())
        cfg["mcpServers"]["agent-platform"]["env"] = {"TOKEN": "x"}
        (repo / ".mcp.json").write_text(json.dumps(cfg))
        with self.assertRaises(ValueError):
            sync_hosts.render(repo)

    def test_cli_check_exit_code(self):
        repo = self.repo()
        script = ROOT / "scripts/sync_hosts.py"
        self.assertEqual(subprocess.run([sys.executable, str(script), "--repo-root", str(repo), "--check"],
                                        capture_output=True).returncode, 1)
        subprocess.run([sys.executable, str(script), "--repo-root", str(repo)], check=True, capture_output=True)
        self.assertEqual(subprocess.run([sys.executable, str(script), "--repo-root", str(repo), "--check"],
                                        capture_output=True).returncode, 0)

    def test_copilot_agents_keep_claude_tool_restrictions(self):
        import sync_hosts
        files = sync_hosts.render(self.repo())
        investment = files[Path(".github/agents/investment.agent.md")]
        header = investment.split("---", 2)[1]
        self.assertIn('tools: ["read", "edit", "search", "web", "agent-platform/experience_add"]', header)
        self.assertNotIn("execute", header)
        reviewer = files[Path(".github/agents/reviewer.agent.md")].split("---", 2)[1]
        self.assertIn('"execute"', reviewer)
        self.assertIn('"agent-platform/review_run"', reviewer)
        self.assertEqual(sync_hosts.copilot_tools("Read, mcp__whodb__whodb_query"), ["read", "whodb/whodb_query"])
        with self.assertRaises(ValueError):
            sync_hosts.copilot_tools("Read, Teleport")
