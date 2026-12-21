#!/usr/bin/env python3
"""Sync Claude local settings and subagent models from agent-platform config.

- permissions: .agent-projects.json workspaces + registered project paths -> .claude/settings.local.json
  (the deprecated AGENT_PLATFORM_ALLOWED_PROJECT_ROOTS only while the registry has no workspaces
  and was never migrated; a migrated checkout without a registry gets none). Stale generated
  grants are pruned, `/`, the checkout and its ancestors are never granted, and Edit
  deny rules protect the boundary files.
  A registry that exists but cannot be parsed is an error, never an env fallback.
- models: .agent-config.json `role_tiers` x `model_tiers.<tier>.claude`, then the legacy per-role
  `claude_models` overrides -> `model:` in .claude/agents/<role>.md
- hooks: the Stop/SessionEnd `observe collect` launcher, the `observe_capture`/`publish_spec` PreToolUse guards and the
  graphify guard wrapper (replacing a raw `graphify hook-guard` entry in place, never added when absent) in the
  tracked .claude/settings.json, and the Codex Stop launcher (absolute, quoted path) in the local, ignored
  .codex/hooks.json (created with the default graphify `hook-check` + Stop entries when missing)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

ENV_FILE_NAME = ".env"
LEGACY_ENV_FILE_NAMES = (".agent-platform.env", ".env.local")  # read-only fallback
LOCAL_SETTINGS = Path(".claude/settings.local.json")
ALLOW_ENV = "AGENT_PLATFORM_ALLOWED_PROJECT_ROOTS"
REGISTRY = Path(".agent-projects.json")
AGENT_CONFIG = Path(".agent-config.json")
AGENTS_DIR = Path(".claude/agents")
_MODEL_LINE = re.compile(r"^model:[ \t]*\S+[ \t]*$", re.M)
ROLES = ("orchestrator", "planner", "backend", "reviewer", "security", "dba", "qa", "cicd")
MARKER = "<!-- generated from standards/agents/{role}.md; edit the source, then run scripts/sync_claude_settings.py --agents-only -->"
_FM = re.compile(r"\A---\r?\n.*?\r?\n---(?:\r?\n|$)", re.S)


def _safe_role_file(repo: Path, relative: Path) -> Path:
    repo = repo.resolve()
    path = repo / relative
    node = path
    while node != repo:
        if node.is_symlink():
            raise ValueError(f"role symlink not allowed: {relative}")
        node = node.parent
    return path


def canonical_body(repo: Path, role: str) -> str:
    if role not in ROLES:
        raise ValueError(f"unknown role: {role}")
    path = _safe_role_file(repo, Path("standards/agents") / f"{role}.md")
    body = path.read_text(encoding="utf-8").strip()
    if not body:
        raise ValueError(f"empty role source: {role}")
    return body + "\n"


def generated_body(repo: Path, role: str) -> str:
    if role not in ROLES:
        raise ValueError(f"unknown role: {role}")
    path = _safe_role_file(repo, AGENTS_DIR / f"{role}.md")
    text = path.read_text(encoding="utf-8")
    header = _FM.match(text)
    marker = MARKER.format(role=role) + "\n"
    if not header or not text[header.end():].startswith(marker):
        raise ValueError(f"missing generated marker or front-matter: {role}")
    return text[header.end() + len(marker):]


def sync_agent_bodies(repo: Path, *, check: bool = False) -> list[str]:
    pending = []
    for role in ROLES:
        source = _safe_role_file(repo, Path("standards/agents") / f"{role}.md")
        if not source.exists():
            continue
        path = _safe_role_file(repo, AGENTS_DIR / f"{role}.md")
        text = path.read_text(encoding="utf-8")
        header = _FM.match(text)
        if header is None:
            raise ValueError(f"agent front-matter missing: {role}")
        rendered = header.group(0).rstrip() + "\n" + MARKER.format(role=role) + "\n" + canonical_body(repo, role)
        if rendered != text:
            pending.append((path, rendered))
    # Validate all sources and adapter headers before changing any file.
    if not check:
        for path, rendered in pending:
            path.write_text(rendered, encoding="utf-8")
    return sorted(path.name for path, _ in pending)


_MARKER_RE = re.compile(r"<!-- generated from standards/agents/([a-z0-9-]+)\.md; edit the source, "
                        r"then run scripts/sync_claude_settings\.py --agents-only -->")


def _generated_candidate(path: Path) -> str | None:
    """Text of a regular, UTF-8 file; None for symlinks, directories, other non-regular or undecodable files.

    Such a file cannot carry a readable generated header, so it is treated as hand-written and never fails a sync.
    """
    if path.is_symlink() or not path.is_file():
        return None
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def orphan_agents(repo: Path) -> list[Path]:
    """Claude adapters whose generated marker names a role source that no longer exists.

    Only a file whose line right after the front-matter is exactly the generated marker counts;
    a hand-written file in .claude/agents/ is never selected.
    """
    directory = _safe_role_file(repo, AGENTS_DIR)
    orphans = []
    for path in sorted(directory.glob("*.md")) if directory.is_dir() else []:
        text = _generated_candidate(path)
        if text is None:
            continue
        header = _FM.match(text)
        first = text[header.end():].split("\n", 1)[0] if header else ""
        marker = _MARKER_RE.fullmatch(first.rstrip("\r"))
        if marker and marker.group(1) == path.stem and \
                not _safe_role_file(repo, Path("standards/agents") / f"{path.stem}.md").exists():
            orphans.append(path)
    return orphans


def prune_orphan_agents(repo: Path, *, check: bool = False) -> list[str]:
    orphans = orphan_agents(repo)
    if not check:
        for path in orphans:
            path.unlink()
    return [path.name for path in orphans]


PROJECT_SETTINGS = Path(".claude/settings.json")
COLLECT_SCRIPT = "scripts/hooks/observe_collect.py"
# Session-end collection: the launcher detaches `observe collect --root <platform>` and returns at once.
COLLECT_HOOK = {"hooks": [{"type": "command", "timeout": 5,
                           "command": f'python3 "${{CLAUDE_PROJECT_DIR}}/{COLLECT_SCRIPT}"'}]}
COLLECT_EVENTS = ("Stop", "SessionEnd")
# Claude hook matchers see MCP tool names: `observe_capture(mode="on", confirm=true)` and
# `publish_spec(confirm=true | allow_draft=true)` ask the user (Security 4b RA-L3).
PLATFORM_HOOK = [{"type": "command", "timeout": 10,
                  "command": 'python3 "${CLAUDE_PROJECT_DIR}/scripts/hooks/platform_hook.py"'}]
CAPTURE_GUARD = {"matcher": "mcp__agent-platform__observe_capture", "hooks": PLATFORM_HOOK}
PUBLISH_SPEC_GUARD = {"matcher": "mcp__agent-platform__publish_spec", "hooks": PLATFORM_HOOK}
MCP_GUARDS = (CAPTURE_GUARD, PUBLISH_SPEC_GUARD)
# `graphify claude install` writes raw `graphify hook-guard <mode>` entries; the wrapper narrows them to
# calls that explore this checkout (scripts/hooks/graphify_guard.py).
GRAPHIFY_GUARD_SCRIPT = "scripts/hooks/graphify_guard.py"
# Raw (`graphify hook-guard search`, also with an absolute or quoted binary path) or already wrapped; trailing
# options such as `--strict` are kept.
# A command that starts with anything else (an env prefix, `echo ...`) is left as it is.
_GRAPHIFY_GUARD = re.compile(
    r"""^\s*(?:(?:"[^"]*/|'[^']*/|\S*/)?graphify["']?\s+hook-guard|python3\s+\S*graphify_guard\.py["']?)\s+((?:search|read)\b.*)$""")
CODEX_HOOKS = Path(".codex/hooks.json")  # local, ignored: it holds this checkout's absolute path
# Created only when .codex/hooks.json is missing; an existing file keeps its other entries as they are.
CODEX_DEFAULT_HOOKS = {"PreToolUse": [{"matcher": "Bash",
                                       "hooks": [{"type": "command", "command": "graphify hook-check"}]}]}


def _is_collect(entry: Any) -> bool:
    return isinstance(entry, dict) and any(isinstance(hook, dict) and COLLECT_SCRIPT in str(hook.get("command"))
                                           for hook in entry.get("hooks") or [])


def _wrap_graphify_guard(entry: Any) -> Any:
    """Point graphify guard hooks at the wrapper; other hooks in the entry and every other key are kept."""
    if not isinstance(entry, dict) or not isinstance(entry.get("hooks"), list):
        return entry

    def wrap(hook: Any) -> Any:
        found = _GRAPHIFY_GUARD.match(hook["command"]) if isinstance(hook, dict) and isinstance(hook.get("command"), str) else None
        if not found:
            return hook
        return {**hook, "command": f'python3 "${{CLAUDE_PROJECT_DIR}}/{GRAPHIFY_GUARD_SCRIPT}" {found.group(1).strip()}'}

    return {**entry, "hooks": [wrap(hook) for hook in entry["hooks"]]}


def sync_project_hooks(repo: Path, *, check: bool = False) -> list[str]:
    """Generate the Stop/SessionEnd collection hooks in the tracked .claude/settings.json.

    Agents never edit that file directly; this generator is the only writer of these entries.
    Other hooks are kept as they are; a stale generated entry is replaced in place."""
    path = _safe_role_file(repo, PROJECT_SETTINGS)
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8")
    data = json.loads(text)
    hooks = data.setdefault("hooks", {}) if isinstance(data, dict) else None
    if not isinstance(hooks, dict):
        raise ValueError(f"{PROJECT_SETTINGS} hooks must be an object")
    for event in COLLECT_EVENTS:
        entries = [entry for entry in hooks.get(event) or [] if not _is_collect(entry)]
        hooks[event] = [*entries, COLLECT_HOOK]
    generated = {guard["matcher"] for guard in MCP_GUARDS}
    guards = [e for e in hooks.get("PreToolUse") or [] if not (isinstance(e, dict) and e.get("matcher") in generated)]
    guards = [_wrap_graphify_guard(e) for e in guards]
    hooks["PreToolUse"] = [*guards, *MCP_GUARDS]
    return _write_json(path, text, data, check)


def _write_json(path: Path, text: str, data: Any, check: bool) -> list[str]:
    rendered = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if rendered == text:
        return []
    if not check:
        path.write_text(rendered, encoding="utf-8")
    return [path.name]


def codex_collect_hook(repo: Path) -> dict[str, Any]:
    """Codex Stop launcher by this checkout's absolute, shell-quoted path (never the cwd's git toplevel)."""
    script = "'" + str(repo.resolve() / COLLECT_SCRIPT).replace("'", "'\\''") + "'"  # always quoted, even when plain
    return {"hooks": [{"type": "command", "command": f"python3 {script} >/dev/null 2>&1 || true"}]}


def sync_codex_hooks(repo: Path, *, check: bool = False) -> list[str]:
    """Replace the generated Codex Stop collect entry in .codex/hooks.json; other hooks are kept.

    The file is a local generated file (gitignored): when it is missing it is created with the default
    graphify `hook-check` entry, and --check reports the missing file as drift."""
    path = _safe_role_file(repo, CODEX_HOOKS)
    if path.exists() and not path.is_file():
        raise ValueError(f"{CODEX_HOOKS} must be a regular file")
    if path.is_file():
        text = path.read_text(encoding="utf-8")
        data = json.loads(text)
    else:
        text, data = "", {"hooks": json.loads(json.dumps(CODEX_DEFAULT_HOOKS))}
        if not check:
            path.parent.mkdir(parents=True, exist_ok=True)
    hooks = data.setdefault("hooks", {}) if isinstance(data, dict) else None
    if not isinstance(hooks, dict):
        raise ValueError(f"{CODEX_HOOKS} hooks must be an object")
    hooks["Stop"] = [*(e for e in hooks.get("Stop") or [] if not _is_collect(e)), codex_collect_hook(repo)]
    return [str(CODEX_HOOKS) for _ in _write_json(path, text, data, check)]


def _parse_env_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def _split_roots(raw: str) -> list[Path]:
    parts: list[str] = []
    for chunk in raw.split(os.pathsep):
        parts.extend(p.strip() for p in chunk.split(","))
    return [Path(p).expanduser().resolve() for p in parts if p]


class RegistryError(ValueError):
    """.agent-projects.json exists but is unusable; permissions are not synced from anything else."""


# Files only the user may change; denied by absolute path with `Edit(...)`, the one rule form
# Claude Code matches for every file-editing tool (a `Write(<path>)` deny never matches). The env
# files are exactly the ones the platform reads, so the tracked .env.example stays editable.
PROTECTED = (".agent-projects.json", ".agent-projects.lock", ENV_FILE_NAME, *LEGACY_ENV_FILE_NAMES,
             ".claude/settings*.json",
             # `otel_collector` runs this compose file as is: its content is the user's to change.
             "scripts/otel/docker-compose.yml", "scripts/otel/otel-collector-config.yaml")
# Rules an earlier sync generated and no longer does; removed only on an exact match.
RETIRED = (".env*",)


def load_registry_roots(repo_root: Path) -> tuple[list[Path], list[Path], bool] | None:
    """(workspaces, registered project paths, env_fallback allowed); None when there is no registry."""
    path = repo_root / REGISTRY
    if path.is_symlink():
        raise RegistryError(f"{REGISTRY} must not be a symlink")
    if not path.exists():
        # After `project-migrate` a deleted registry means no roots, never the env (SECURITY F8).
        return ([], [], False) if any(repo_root.glob(".active-project.migrated*")) else None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise RegistryError(f"{REGISTRY} cannot be read ({type(error).__name__}); fix it before syncing") from None
    if not isinstance(data, dict) or not isinstance(data.get("projects"), dict):
        raise RegistryError(f"{REGISTRY} has an unsupported schema")
    if data.get("version") == 2:
        spaces, fallback = data.get("workspaces", []), data.get("env_fallback", True)
    elif data.get("schema") == 1 and "version" not in data:
        spaces, fallback = [], True
    else:
        raise RegistryError(f"{REGISTRY} has an unsupported schema")
    if not isinstance(spaces, list) or any(not isinstance(p, str) or not Path(p).is_absolute() for p in spaces):
        raise RegistryError(f"{REGISTRY} workspaces must be absolute paths")
    if type(fallback) is not bool:
        raise RegistryError(f"{REGISTRY} env_fallback must be true or false")
    projects = [Path(r["path"]) for r in data["projects"].values()
                if isinstance(r, dict) and isinstance(r.get("path"), str) and Path(r["path"]).is_absolute()]
    return [Path(p) for p in spaces], projects, fallback


def _env_roots(repo_root: Path) -> list[Path]:
    env_values: dict[str, str] = {}
    for name in (*reversed(LEGACY_ENV_FILE_NAMES), ENV_FILE_NAME):  # .env wins
        env_values.update(_parse_env_file(repo_root / name))
    raw = os.environ.get(ALLOW_ENV) or env_values.get(ALLOW_ENV, "")
    return _split_roots(raw)


def _grantable(roots: list[Path], repo_root: Path) -> list[Path]:
    """Drop `/`, the checkout, anything inside it and its ancestors (warned on stderr)."""
    repo = repo_root.resolve()
    kept = []
    for root in roots:
        if root == Path(root.anchor) or root == repo or root.is_relative_to(repo) or repo.is_relative_to(root):
            print(f"sync_claude_settings: not granting {root} (filesystem root or agent-platform checkout)",
                  file=sys.stderr)
            continue
        kept.append(root)
    return list(dict.fromkeys(kept))


def load_allowed_roots(repo_root: Path) -> list[Path]:
    """The same scope the MCP server allows: registry workspaces + registered projects outside them.

    Without workspaces the registered projects still count (L-5), except while the
    deprecated env fallback is active (then only the env roots count, as in config).
    No registry at all: the deprecated env roots.
    """
    registry = load_registry_roots(repo_root)
    if registry is None:
        return _grantable(_env_roots(repo_root), repo_root)
    spaces, projects, fallback = registry
    if not spaces and fallback:
        env = _env_roots(repo_root)
        if env:
            return _grantable(env, repo_root)
    spaces = _grantable(spaces, repo_root)  # a rejected workspace must not hide projects under it
    extra = [p for p in projects if not any(p == s or p.is_relative_to(s) for s in spaces)]
    return [*spaces, *(p for p in _grantable(extra, repo_root) if p not in spaces)]


def _grant_rules(root: str) -> list[str]:
    return [f"Read({root}/**)", f"Write({root}/**)", f"Edit({root}/**)"]


def deny_rules(repo_root: Path, names: tuple[str, ...] = PROTECTED,
               tools: tuple[str, ...] = ("Edit",)) -> list[str]:
    """Absolute (`//`) Edit deny rules for the boundary files of this checkout."""
    repo = str(repo_root.resolve()).lstrip("/")
    return [f"{tool}(//{repo}/{name})" for name in names for tool in tools]


def retired_deny_rules(repo_root: Path) -> list[str]:
    """Rules earlier syncs generated: the `.env*` pair and the `Write(...)` twin of every boundary file."""
    return [*deny_rules(repo_root, RETIRED, ("Edit", "Write")), *deny_rules(repo_root, PROTECTED, ("Write",))]


def build_dynamic_settings(roots: list[Path], repo_root: Path | None = None) -> dict[str, Any]:
    resolved = [str(root.resolve()) for root in roots]
    allow: list[str] = []
    for root in resolved:
        allow.extend(_grant_rules(root))
    permissions: dict[str, Any] = {"additionalDirectories": resolved, "allow": allow}
    if repo_root is not None:
        permissions["deny"] = deny_rules(repo_root)
        permissions["retired_deny"] = retired_deny_rules(repo_root)
    return {"permissions": permissions}


def _merge_unique(existing: list[Any], additions: list[Any]) -> list[Any]:
    merged = list(existing)
    for item in additions:
        if item not in merged:
            merged.append(item)
    return merged


def _read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _generated_directories(permissions: dict[str, Any]) -> set[str]:
    """Directories with exactly the generated shape: listed and granted Read+Write+Edit(<dir>/**)."""
    allow = set(permissions.get("allow") or [])
    return {d for d in permissions.get("additionalDirectories") or []
            if isinstance(d, str) and all(rule in allow for rule in _grant_rules(d))}


def _merge_settings(existing: dict[str, Any], dynamic: dict[str, Any]) -> dict[str, Any]:
    """Replace the generated grants (stale ones are pruned), keep everything else; deny only grows."""
    result = dict(existing)
    permissions = dict(result.get("permissions") or {})
    dynamic_permissions = dynamic.get("permissions") or {}
    fresh = list(dynamic_permissions.get("additionalDirectories") or [])
    stale = _generated_directories(permissions) - set(fresh)
    stale_rules = {rule for directory in stale for rule in _grant_rules(directory)}
    permissions["additionalDirectories"] = _merge_unique(
        [d for d in permissions.get("additionalDirectories") or [] if d not in stale], fresh)
    permissions["allow"] = _merge_unique(
        [rule for rule in permissions.get("allow") or [] if rule not in stale_rules],
        list(dynamic_permissions.get("allow") or []),
    )
    if dynamic_permissions.get("deny"):
        retired = set(dynamic_permissions.get("retired_deny") or [])
        kept = [rule for rule in permissions.get("deny") or [] if rule not in retired]
        permissions["deny"] = _merge_unique(kept, dynamic_permissions["deny"])
    result["permissions"] = permissions
    return result


def _object(value: Any, name: str) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValueError(f"{name} must be an object")
    return value


def role_models(config: dict[str, Any], backend: str) -> dict[str, str]:
    """{role: model} of one host's adapters, in routing.resolve order without a project:
    routing.roles.<role>.models.<backend> > cli_models.<backend> > host_models.<backend>.<role>
    > claude_models.<role> (claude only) > model_tiers[role_tiers[role]].<backend>; unset = CLI default.

    The single resolver of .claude/agents and .github/agents. An undefined tier or unknown role
    is an error (routing fails closed on the same input), never a silently stale adapter."""
    tiers, assigned = _object(config.get("model_tiers"), "model_tiers"), _object(config.get("role_tiers"), "role_tiers")
    for tier, models in tiers.items():
        _object(models, f"model_tiers.{tier}")
    unknown = sorted(f"{role}={tier}" for role, tier in assigned.items()
                     if role not in ROLES or not isinstance(tier, str) or tier not in tiers)
    if unknown:
        raise ValueError("role_tiers must map known roles to defined tiers: " + ", ".join(unknown))
    routes = _object(_object(config.get("routing"), "routing").get("roles"), "routing.roles")
    pin = _object(config.get("cli_models"), "cli_models").get(backend)
    hosts = _object(_object(config.get("host_models"), "host_models").get(backend), f"host_models.{backend}")
    native = _object(config.get("claude_models"), "claude_models") if backend == "claude" else {}
    models = {}
    for role in ROLES:
        route = _object(_object(routes.get(role), f"routing.roles.{role}").get("models"), f"routing.roles.{role}.models")
        tier = _object(tiers.get(assigned.get(role)), "model_tiers")
        model = next((m for m in (route.get(backend), pin, hosts.get(role), native.get(role), tier.get(backend))
                      if m is not None), None)
        if model is not None:
            models[role] = model
    return models


def claude_role_models(config: dict[str, Any]) -> dict[str, str]:
    return role_models(config, "claude")


def sync_agent_models(repo_root: Path, models: dict[str, str], *, check: bool = False) -> list[str]:
    """Write the resolved Claude role models into each subagent's front-matter `model:` line.

    Only the model line changes; tools/description/body are untouched. Roles
    without an agent file are ignored. Returns the file names that changed.
    """
    changed: list[str] = []
    for role, model in models.items():
        if not isinstance(role, str) or not re.fullmatch(r"[a-z][a-z0-9-]*", role):
            raise ValueError("invalid agent role name")
        if not isinstance(model, str) or not model:
            continue
        if not re.fullmatch(r"[a-zA-Z0-9._/-]+", model):
            raise ValueError("invalid model identifier")
        path = _safe_role_file(repo_root, AGENTS_DIR / f"{role}.md")
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        header = _FM.match(text)
        if header is None:
            raise ValueError(f"agent front-matter missing: {role}")
        new = _MODEL_LINE.sub(lambda _: f"model: {model}", header.group(0), count=1) + text[header.end():]
        if new != text:
            if not check:
                path.write_text(new, encoding="utf-8")
            changed.append(path.name)
    return sorted(changed)


def sync_settings(repo_root: Path) -> bool:
    """Sync permissions (when roots are configured) and subagent models.
    Returns True when the permissions file was written."""
    sync_agent_models(repo_root, claude_role_models(_read_json(repo_root / AGENT_CONFIG)))
    sync_agent_bodies(repo_root)
    sync_project_hooks(repo_root)
    sync_codex_hooks(repo_root)

    roots = load_allowed_roots(repo_root)  # raises RegistryError on a damaged registry
    local_path = repo_root / LOCAL_SETTINGS
    existing = _read_json(local_path)
    if not roots and not _generated_directories(existing.get("permissions") or {}):
        return False
    local_path.parent.mkdir(parents=True, exist_ok=True)
    updated = _merge_settings(existing, build_dynamic_settings(roots, repo_root))
    local_path.write_text(
        json.dumps(updated, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return True


def _default_repo_root() -> Path:
    here = Path(__file__).resolve()
    return here.parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=_default_repo_root())
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--agents-only", action="store_true", help="Sync role adapters without reading environment or permission files")
    parser.add_argument("--check", action="store_true", help="Check generated role bodies without writing any files")
    args = parser.parse_args()

    if args.check or args.agents_only:
        repo = args.repo_root.resolve()
        try:
            changed = (sync_agent_bodies(repo, check=args.check) + prune_orphan_agents(repo, check=args.check)
                       + sync_project_hooks(repo, check=args.check)
                       + sync_codex_hooks(repo, check=args.check))
            # --check compares the resolved models too, so a bad tier or a stale model line is reported.
            models = claude_role_models(_read_json(repo / AGENT_CONFIG))
            changed = sorted(set(changed + sync_agent_models(repo, models, check=args.check)))
            if (repo / ".mcp.json").is_file():  # host adapters need the shared MCP source
                import sync_hosts
                changed = sorted(set(changed) | set(sync_hosts.sync_all(repo, check=args.check)))
        except ValueError as error:
            print(f"sync_claude_settings: {error}", file=sys.stderr)
            return 1
        if not args.quiet:
            print(("drift: " if args.check else "synced: ") + ", ".join(changed) if changed else "up to date")
        return 1 if args.check and changed else 0

    try:
        changed = sync_settings(args.repo_root.resolve())
    except ValueError as error:  # RegistryError included
        print(f"sync_claude_settings: {error}", file=sys.stderr)
        return 1
    if not args.quiet:
        print("synced" if changed else "skipped: no workspace (the user runs agent-platform-agent project-workspace add <dir>)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
