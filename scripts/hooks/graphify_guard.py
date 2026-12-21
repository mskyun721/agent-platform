#!/usr/bin/env python3
"""Run `graphify hook-guard <search|read>` only for tool calls that explore this checkout.

`hook-guard search` answers whenever a Bash command runs grep/find, so it also fires on output
filters (`git log | grep fix`) and on searches of other checkouts. This wrapper passes a
call through only when a search tool reads files (not another command's output) and its target is
inside the checkout. graphify still applies its own checks afterwards, so the wrapper only removes
notices. It never blocks by itself: a missing graphify, bad input, a timeout or any error ends
silently with exit 0, and graphify's own answer is forwarded unchanged.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

SEARCH_TOOLS = frozenset({"grep", "egrep", "fgrep", "rg", "ag", "ack", "find", "fd"})
MODES = ("search", "read")
_SUBSTITUTION = re.compile(r"\$\(|<\(|`")
_SEPARATOR = re.compile(r"&&|\|\||;|\n")
_ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
_SHELL_WORDS = frozenset({"(", "{", "then", "do", "else", "if", "while", "!"})
_PREFIXES = frozenset({"sudo", "env", "nice", "nohup", "time", "timeout", "command", "exec"})


def _inside(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
    except (ValueError, OSError):
        return False
    return True


def _at(value: str, here: Path) -> Path:
    path = Path(os.path.expanduser(value))
    return path if path.is_absolute() else here / path


def _tokens(stage: str) -> list[str]:
    try:
        return shlex.split(stage, comments=True)
    except ValueError:  # a quote split by the crude pipe cut
        return stage.split()


def _search_args(tokens: list[str], here: Path) -> tuple[list[str], Path, bool] | None:
    """(arguments, directory, fed by xargs) when the stage runs a search tool, else None."""
    piped = False
    while tokens:
        head = Path(tokens[0]).name
        if tokens[0] in _SHELL_WORDS or _ASSIGNMENT.match(tokens[0]):
            tokens = tokens[1:]
        elif head in _PREFIXES or head == "xargs":
            piped = piped or head == "xargs"
            tokens = tokens[1:]
            while tokens and (tokens[0].startswith("-") or tokens[0].isdigit() or _ASSIGNMENT.match(tokens[0])):
                tokens = tokens[1:]
        else:
            break
    if not tokens:
        return None
    if Path(tokens[0]).name == "git":
        rest = tokens[1:]
        while len(rest) > 1 and rest[0] == "-C":
            here, rest = _at(rest[1], here), rest[2:]
        return (rest[1:], here, piped) if rest and rest[0] == "grep" else None
    return (tokens[1:], here, piped) if Path(tokens[0]).name in SEARCH_TOOLS else None


def _targets_checkout(args: list[str], here: Path, root: Path) -> bool:
    """Arguments naming an existing path decide; without any, the working directory does."""
    paths = [path for a in args if not a.startswith("-") and (path := _at(a, here)).exists()]
    if paths:
        return any(_inside(path, root) for path in paths)
    return _inside(here, root)


def explores(command: str, root: Path, cwd: Path) -> bool:
    """True when a command searches inside `root` rather than filtering another command's output."""
    here = cwd
    for part in _SEPARATOR.split(_SUBSTITUTION.sub("\n", command)):
        for index, stage in enumerate(part.split("|")):
            tokens = _tokens(stage)
            if index == 0 and tokens[:1] == ["cd"]:
                if len(tokens) > 1:
                    here = _at(tokens[1], here)
                break
            found = _search_args(tokens, here)
            if not found:
                continue
            args, where, piped = found
            if index and not piped:  # a later stage only filters the output before it
                continue
            if _targets_checkout([] if piped else args, where, root):
                return True
    return False


def _relevant(mode: str, data: dict, root: Path) -> bool:
    tool = data.get("tool_name")
    tool_input = data.get("tool_input") if isinstance(data.get("tool_input"), dict) else {}
    cwd = Path(data["cwd"]) if isinstance(data.get("cwd"), str) and data["cwd"] else root
    if mode == "search" and tool == "Bash":
        command = tool_input.get("command")
        return isinstance(command, str) and explores(command, root, cwd)
    target = tool_input.get("file_path") or tool_input.get("path")
    if isinstance(target, str) and target:
        path = Path(os.path.expanduser(target))
        return _inside(path if path.is_absolute() else cwd / path, root)
    return _inside(cwd, root)


def main(argv: list[str]) -> int:
    try:
        return _main(argv)
    except Exception:  # advisory hook: an error here must never stop a tool call
        return 0


def _main(argv: list[str]) -> int:
    mode = argv[0] if argv else ""
    if mode not in MODES:
        return 0
    raw = sys.stdin.read()
    try:
        data = json.loads(raw)
    except ValueError:
        return 0
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).resolve().parents[2])
    if not isinstance(data, dict) or not _relevant(mode, data, root):
        return 0
    graphify = shutil.which("graphify")
    if not graphify:
        return 0
    try:
        result = subprocess.run([graphify, "hook-guard", *argv], input=raw, capture_output=True, text=True, timeout=8)
    except (OSError, subprocess.TimeoutExpired):
        return 0
    sys.stdout.write(result.stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
