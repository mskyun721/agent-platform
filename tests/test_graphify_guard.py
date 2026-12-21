from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "hooks"))
sys.path.insert(0, str(ROOT / "scripts"))

import graphify_guard  # noqa: E402


class ExploresTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        base = Path(self._tmp.name).resolve()
        self.root = base / "platform"
        self.other = base / "service-a"
        (self.root / "src").mkdir(parents=True)
        (self.other / "src").mkdir(parents=True)

    def explores(self, command: str, cwd: Path | None = None) -> bool:
        return graphify_guard.explores(command, self.root, cwd or self.root)

    def test_search_heading_a_pipeline_explores(self) -> None:
        for command in ("grep -rn foo src", "rg foo", "find . -name '*.py'", "cd src && grep -rn foo .",
                        "FOO=1 grep -rn foo src | head -3", "git status; find src -type f"):
            with self.subTest(command=command):
                self.assertTrue(self.explores(command))

    def test_search_inside_substitution_explores(self) -> None:
        self.assertTrue(self.explores("for f in $(grep -rl foo src); do echo $f; done"))

    def test_search_used_as_output_filter_does_not(self) -> None:
        for command in ("git log --oneline | grep fix", "git branch -r | grep origin | grep -v HEAD",
                        "uv run pytest -q 2>&1 | grep -c passed", "ls scripts | grep hook"):
            with self.subTest(command=command):
                self.assertFalse(self.explores(command))

    def test_commands_without_search_do_not(self) -> None:
        for command in ("git status", "git commit -m 'fix grep usage'", "uv run pytest -q", "echo 'find me'"):
            with self.subTest(command=command):
                self.assertFalse(self.explores(command))

    def test_search_outside_the_checkout_does_not(self) -> None:
        self.assertFalse(self.explores(f"cd {self.other} && grep -rn foo ."))
        self.assertFalse(self.explores(f"grep -rn foo {self.other}/src"))
        self.assertFalse(self.explores("grep -rn foo .", cwd=self.other))

    def test_search_with_a_path_inside_the_checkout_explores_from_elsewhere(self) -> None:
        self.assertTrue(self.explores(f"grep -rn foo {self.root}/src", cwd=self.other))

    def test_relative_path_into_another_checkout_does_not(self) -> None:
        self.assertFalse(self.explores("rg foo ../service-a"))
        self.assertFalse(self.explores("cd .. && grep -rn foo service-a"))

    def test_pattern_that_looks_like_a_path_still_explores(self) -> None:
        self.assertTrue(self.explores("grep -rn /api/foo src"))

    def test_mixed_targets_explore_when_one_is_inside(self) -> None:
        self.assertTrue(self.explores(f"grep foo src {self.other}"))
        self.assertTrue(self.explores("cd .. && grep -rn foo platform"))

    def test_wrapped_and_git_searches_explore(self) -> None:
        for command in ("git ls-files | xargs grep -n foo", "sudo grep -rn foo src", "timeout 5 grep -rn foo src",
                        "env LC_ALL=C grep -rn foo src", "git grep -n foo", f"git -C {self.root} grep foo"):
            with self.subTest(command=command):
                self.assertTrue(self.explores(command))

    def test_git_grep_in_another_checkout_does_not(self) -> None:
        self.assertFalse(self.explores(f"git -C {self.other} grep foo"))
        self.assertFalse(self.explores("git ls-files | xargs grep foo", cwd=self.other))

    def test_unbalanced_quotes_fall_back_to_plain_split(self) -> None:
        self.assertTrue(self.explores('grep -E "a|b" src/x.py'))


class MainTest(unittest.TestCase):
    def run_main(self, mode: str, payload: dict, *, graphify: str | None = "/usr/local/bin/graphify",
                 returncode: int = 0, error: Exception | None = None, extra: tuple[str, ...] = ()):
        calls: list[list[str]] = []

        def fake_run(argv, **kwargs):
            calls.append(argv)
            if error:
                raise error

            return SimpleNamespace(returncode=returncode,
                                   stdout='{"hookSpecificOutput": {"additionalContext": "use the graph"}}')

        out = io.StringIO()
        with patch.object(graphify_guard.shutil, "which", return_value=graphify), \
                patch.object(graphify_guard.subprocess, "run", side_effect=fake_run), \
                patch.object(sys, "stdin", io.StringIO(json.dumps(payload))), \
                patch.object(sys, "stdout", out), \
                patch.dict(graphify_guard.os.environ, {"CLAUDE_PROJECT_DIR": str(ROOT)}):
            code = graphify_guard.main([mode, *extra])
        return code, out.getvalue(), calls

    GREP = {"tool_name": "Grep", "cwd": str(ROOT), "tool_input": {"pattern": "foo"}}

    def test_graphify_failure_never_blocks(self) -> None:
        self.assertEqual(self.run_main("search", self.GREP, returncode=2)[0], 0)
        for error in (OSError("gone"), graphify_guard.subprocess.TimeoutExpired("graphify", 8), RuntimeError("bug")):
            with self.subTest(error=error):
                self.assertEqual(self.run_main("search", self.GREP, error=error)[:2], (0, ""))

    def test_extra_options_are_forwarded(self) -> None:
        _, _, calls = self.run_main("search", self.GREP, extra=("--strict",))
        self.assertEqual(calls, [["/usr/local/bin/graphify", "hook-guard", "search", "--strict"]])

    def test_exploring_bash_is_passed_to_graphify(self) -> None:
        code, out, calls = self.run_main("search", {"tool_name": "Bash", "cwd": str(ROOT),
                                                    "tool_input": {"command": "grep -rn foo scripts"}})
        self.assertEqual(code, 0)
        self.assertEqual(calls, [["/usr/local/bin/graphify", "hook-guard", "search"]])
        self.assertIn("use the graph", out)

    def test_non_exploring_bash_is_silent(self) -> None:
        code, out, calls = self.run_main("search", {"tool_name": "Bash", "cwd": str(ROOT),
                                                    "tool_input": {"command": "git log | grep fix"}})
        self.assertEqual((code, out, calls), (0, "", []))

    def test_grep_tool_outside_the_checkout_is_silent(self) -> None:
        code, out, calls = self.run_main("search", {"tool_name": "Grep", "cwd": str(ROOT),
                                                    "tool_input": {"pattern": "foo", "path": "/tmp/elsewhere"}})
        self.assertEqual((code, out, calls), (0, "", []))

    def test_grep_tool_inside_the_checkout_is_passed(self) -> None:
        _, out, calls = self.run_main("search", {"tool_name": "Grep", "cwd": str(ROOT),
                                                 "tool_input": {"pattern": "foo"}})
        self.assertEqual(len(calls), 1)
        self.assertIn("use the graph", out)

    def test_read_outside_the_checkout_is_silent(self) -> None:
        code, out, calls = self.run_main("read", {"tool_name": "Read", "cwd": str(ROOT),
                                                  "tool_input": {"file_path": "/tmp/elsewhere/a.txt"}})
        self.assertEqual((code, out, calls), (0, "", []))

    def test_read_inside_the_checkout_is_passed(self) -> None:
        _, _, calls = self.run_main("read", {"tool_name": "Read", "cwd": str(ROOT),
                                             "tool_input": {"file_path": str(ROOT / "README.md")}})
        self.assertEqual(calls, [["/usr/local/bin/graphify", "hook-guard", "read"]])

    def test_missing_graphify_and_bad_input_are_silent(self) -> None:
        payload = {"tool_name": "Grep", "cwd": str(ROOT), "tool_input": {"pattern": "foo"}}
        self.assertEqual(self.run_main("search", payload, graphify=None), (0, "", []))
        with patch.object(sys, "stdin", io.StringIO("not json")):
            self.assertEqual(graphify_guard.main(["search"]), 0)
        self.assertEqual(graphify_guard.main(["unknown-mode"]), 0)


class SyncGraphifyGuardTest(unittest.TestCase):
    def sync(self, pre_tool_use: list[dict]) -> list[dict]:
        from sync_claude_settings import sync_project_hooks

        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / ".claude").mkdir()
            path = repo / ".claude/settings.json"
            path.write_text(json.dumps({"hooks": {"PreToolUse": pre_tool_use}}), encoding="utf-8")
            sync_project_hooks(repo)
            self.assertEqual(sync_project_hooks(repo, check=True), [])
            return json.loads(path.read_text(encoding="utf-8"))["hooks"]["PreToolUse"]

    def test_raw_graphify_entries_are_replaced_in_place_by_the_wrapper(self) -> None:
        first = {"matcher": "Bash", "hooks": [{"type": "command", "command": "echo first"}]}
        entries = self.sync([
            first,
            {"matcher": "Bash|Grep", "hooks": [{"type": "command", "command": "graphify hook-guard search", "timeout": 10}]},
            {"matcher": "Read|Glob", "hooks": [{"type": "command", "command": "graphify hook-guard read", "timeout": 10}]},
        ])
        self.assertEqual(entries[0], first)
        self.assertEqual([e["matcher"] for e in entries[1:3]], ["Bash|Grep", "Read|Glob"])
        commands = [e["hooks"][0]["command"] for e in entries[1:3]]
        self.assertEqual(commands, ['python3 "${CLAUDE_PROJECT_DIR}/scripts/hooks/graphify_guard.py" search',
                                    'python3 "${CLAUDE_PROJECT_DIR}/scripts/hooks/graphify_guard.py" read'])

    WRAPPED = 'python3 "${CLAUDE_PROJECT_DIR}/scripts/hooks/graphify_guard.py" '

    def test_other_hooks_in_the_same_entry_and_their_settings_are_kept(self) -> None:
        guard = {"type": "command", "command": 'python3 "${CLAUDE_PROJECT_DIR}/scripts/hooks/platform_hook.py"', "timeout": 30}
        entries = self.sync([{"matcher": "Bash|Grep", "hooks": [
            guard, {"type": "command", "command": "graphify hook-guard search", "timeout": 25}]}])
        self.assertEqual(entries[0]["hooks"], [guard, {"type": "command", "command": self.WRAPPED + "search", "timeout": 25}])

    def test_absolute_quoted_and_optioned_forms_are_detected(self) -> None:
        forms = {"/opt/homebrew/bin/graphify hook-guard search": "search",
                 '"/Applications/My Tools/graphify" hook-guard read': "read",
                 "graphify hook-guard read --strict": "read --strict"}
        for raw, tail in forms.items():
            with self.subTest(raw=raw):
                entries = self.sync([{"matcher": "Read|Glob", "hooks": [{"type": "command", "command": raw}]}])
                self.assertEqual(entries[0]["hooks"][0]["command"], self.WRAPPED + tail)

    def test_unrelated_commands_are_left_alone(self) -> None:
        hooks = [{"type": "command", "command": command} for command in (
            "graphify update .", "echo graphify hook-guard search", "notgraphify hook-guard search",
            "GRAPHIFY_HOOK_STRICT=1 graphify hook-guard read")]
        self.assertEqual(self.sync([{"matcher": "Bash", "hooks": hooks}])[0]["hooks"], hooks)

    def test_graphify_entries_are_not_added_when_absent(self) -> None:
        entries = self.sync([])
        self.assertFalse(any("graphify" in json.dumps(e) for e in entries))


if __name__ == "__main__":
    unittest.main()
