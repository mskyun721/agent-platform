"""agent-platform MCP server entry point.

Phase 2 tools: feature lifecycle, handoff validation.
"""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from agent_platform_mcp.tools import audit as audit_tools
from agent_platform_mcp.tools import backend as backend_tools
from agent_platform_mcp.tools import feature as feature_tools
from agent_platform_mcp.tools import feature_view as feature_view_tools
from agent_platform_mcp.tools import handoff as handoff_tools
from agent_platform_mcp.tools import plan as plan_tools
from agent_platform_mcp.tools import qa as qa_tools
from agent_platform_mcp.tools import release as release_tools
from agent_platform_mcp.tools import review as review_tools
from agent_platform_mcp.tools import project as project_tools
from agent_platform_mcp.tools import projects as projects_tools
from agent_platform_mcp.tools import standards as standards_tools
from agent_platform_mcp.tools import confluence as confluence_tools
from agent_platform_mcp.tools import notion as notion_tools
from agent_platform_mcp.tools import publish as publish_tools
from agent_platform_mcp.tools import apidog as apidog_tools
from agent_platform_mcp.tools import skill_packages, skills
from agent_platform_mcp.tools import observation, state_queries, store
from agent_platform_mcp.tools import recovery, graph, investment, quant, investment_risk
from agent_platform_mcp.tools import spec as spec_tools
from agent_platform_mcp.tools import spec_publish as spec_publish_tools

mcp = FastMCP("agent-platform")
spec_tools.register_mcp(mcp)  # spec_new, spec_list, spec_history_add, feature_archive (+ index, bootstrap)


@mcp.tool()
def graph_status(root: str | None = None) -> dict[str, Any]:
    """Inspect graph integrity and snapshot freshness without changing files or approvals."""
    return graph.status(root)


@mcp.tool()
def graph_impact(paths: list[str], root: str | None = None, depth: int = 3,
                 limit: int = 100) -> dict[str, Any]:
    """Find advisory reverse-dependency file/test candidates for explicit changed paths."""
    return graph.impact(paths, root, depth, limit)


@mcp.tool()
def run_checkpoint(run_id: str, phase: str, next_action: str, decisions: list[str] | None = None,
                   unresolved: list[str] | None = None, verification: list[str] | None = None,
                   artifacts: list[str] | None = None) -> dict[str, Any]:
    """Record bounded metadata and current code identity; never store raw conversations."""
    return recovery.checkpoint(run_id, phase, next_action, decisions, unresolved, verification, artifacts)


@mcp.tool()
def run_resume(run_id: str) -> dict[str, Any]:
    """Inspect a checkpoint and process liveness; does not execute an AI or external action."""
    return recovery.resume(run_id)


@mcp.tool()
def run_heartbeat(run_id: str, pid: int) -> dict[str, Any]:
    """Record the caller's execution PID; a live different owner is rejected."""
    return recovery.heartbeat(run_id, pid)


@mcp.tool()
def run_start(task_id: str, role: str, backend: str | None = None, model: str | None = None,
              root: str | None = None) -> dict[str, Any]:
    """Explicitly start a direct session record; does not launch an AI."""
    return observation.run_start(task_id, role, backend, model, root)


@mcp.tool()
def run_end(run_id: str, outcome: str) -> dict[str, Any]:
    """End a direct session record without promoting any artifact."""
    return observation.run_end(run_id, outcome)


@mcp.tool()
def observe_status(root: str) -> dict[str, Any]:
    """Capture setting, collector heartbeat and latest stored turn per backend (read-only)."""
    from agent_platform_mcp.tools import doctor
    return doctor.observation_status(root)


@mcp.tool()
def observe_efficiency(root: str) -> dict[str, Any]:
    """Bounded token usage summary of the sampled runs; never infers savings."""
    from agent_platform_mcp.tools import usage_efficiency
    return usage_efficiency.report(root)


@mcp.tool()
def usage_report(root: str, feature: str | None = None, by: str | None = None, since: str | None = None,
                 include_incomplete: bool = False) -> dict[str, Any]:
    """Token usage for one feature (`type/name`), or statistics by type (default), role or model.

    Per backend only (no cross-backend totals); unmeasured runs are counted as missing, never zero.
    Type statistics use completed features only unless include_incomplete. Read-only."""
    from agent_platform_mcp.tools import usage_report as usage_report_tools
    return usage_report_tools.mcp_report(root, feature, by, since, include_incomplete)


@mcp.tool()
def observe_collect(root: str) -> dict[str, Any]:
    """Import Claude/Codex transcripts (incl. subagents) once into the local observation DB.

    Covers capture-enabled sessions opened at the platform root or a registered project path;
    skipped when capture is off for root. Bounded to 10 seconds (`truncated: true` past it)."""
    from agent_platform_mcp.tools import native_sessions
    return native_sessions.collect_once(root)


@mcp.tool()
def observe_capture(root: str, mode: str, confirm: bool = False) -> dict[str, Any]:
    """Turn capture on/off. On stores prompt/response text locally for `retention_days` (7).

    `on` changes nothing without `confirm=true`: it returns `confirmation_required` with what would
    be stored. Pass `confirm=true` only after the user agreed. `off` needs no confirmation."""
    from agent_platform_mcp.tools import llm_view
    if mode not in ("on", "off"):
        raise ValueError("mode must be on or off")
    if mode == "on" and confirm is not True:
        return llm_view.capture_confirmation(root)
    return llm_view.configure(root, mode == "on")


@mcp.tool()
def otel_collector(action: str) -> dict[str, Any]:
    """Start/stop/inspect the local OTel collector (127.0.0.1:4317/4318).

    Runs only `docker compose -f scripts/otel/docker-compose.yml up -d|down|ps --format json`;
    no other argument or path is accepted. Without docker: `{"status": "unavailable"}`."""
    from agent_platform_mcp.tools import otel
    return otel.collector(action)


@mcp.tool()
def otel_summary(since: str | None = None) -> dict[str, Any]:
    """Tokens, cost and requests per session/model from scripts/otel/otel-data/*.jsonl log events.

    Prompt/response attributes are never read; `since` is YYYY-MM-DD."""
    from agent_platform_mcp.tools import otel
    return otel.summary(since)


@mcp.tool()
def doctor(root: str) -> dict[str, Any]:
    """Diagnose tools, hooks, hosts and collection; configured hooks are never executed."""
    from agent_platform_mcp.tools import doctor as doctor_tools
    return doctor_tools.diagnose(root)


@mcp.tool()
def review_result_record(task_id: str, role: str, decision: str, artifact: str, code_fingerprint: str,
                         reviewer_id: str, decision_id: str, root: str | None = None,
                         run_id: str | None = None) -> dict[str, Any]:
    """Record an explicit owning review decision with a caller-stable deduplication ID."""
    return observation.review_result_record(task_id, role, decision, artifact, code_fingerprint,
                                            reviewer_id, decision_id, root, run_id)


@mcp.tool()
def usage_summary(project_id: str | None = None, since: str | None = None) -> dict[str, Any]:
    """Summarize known token fields, missingness and recorded price snapshots."""
    return state_queries.usage_summary(project_id, since)


@mcp.tool()
def runs_list(project_id: str | None = None, since: str | None = None) -> dict[str, Any]:
    """Query recorded runs; absent usage remains unavailable."""
    with store.open() as db:
        return {"runs": db.runs(project_id, since)}


@mcp.tool()
def review_cycle_status(task_id: str, project_id: str, threshold: int = 3) -> dict[str, Any]:
    """Read role-specific rejection counters; threshold recommends intervention only."""
    with store.open() as db:
        return db.review_status(project_id, task_id, threshold)


@mcp.tool()
def skill_add(path: str) -> dict[str, Any]:
    """Snapshot a local skill package without executing its resources."""
    return skill_packages.add(path)


@mcp.tool()
def skill_list(project_id: str | None = None) -> dict[str, Any]:
    """List managed packages and optional project state."""
    return skills.list_skills(project_id)


@mcp.tool()
def skill_enable(skill_id: str, project_id: str) -> dict[str, Any]:
    """Materialize managed skills in a registered project's native CLI paths."""
    return skills.enable(skill_id, project_id)


@mcp.tool()
def skill_disable(skill_id: str, project_id: str) -> dict[str, Any]:
    """Remove unmodified managed copies; preserve and report user modifications."""
    return skills.disable(skill_id, project_id)


@mcp.tool()
def skill_remove(skill_id: str) -> dict[str, Any]:
    """Remove only an unused, unmodified managed package."""
    return skill_packages.remove(skill_id)


@mcp.tool()
def project_register(path: str, project_id: str | None = None, verify_profile: str | None = None) -> dict[str, Any]:
    """Register a local project identity without changing the default target.

    Only the platform root or a path inside a workspace; workspaces and paths outside
    them are managed from the CLI only (`project-workspace`, `project-add`).
    """
    return projects_tools.register(path, project_id, verify_profile)


@mcp.tool()
def project_list() -> dict[str, Any]:
    """List local registered project identities."""
    return projects_tools.list_projects()


@mcp.tool()
def project_use(project_id: str) -> dict[str, Any]:
    """Make a registered project the default target.

    Accepts a registered project_id, a registered folder name or a registered path.
    Unregistered paths are rejected; register them with `project-add` (CLI) first.
    """
    return projects_tools.use(project_id)


@mcp.tool()
def project_rebind(project_id: str, new_path: str) -> dict[str, Any]:
    """Explicitly rebind a project identity; the new path must be inside a workspace."""
    return projects_tools.rebind(project_id, new_path)


@mcp.tool()
def project_unregister(project_id: str) -> dict[str, Any]:
    """Remove only a registry entry, preserving all project files."""
    return projects_tools.unregister(project_id)


@mcp.tool()
def hello(name: str = "agent-platform") -> str:
    """Smoke-test tool. Returns a greeting to confirm MCP wiring."""
    return f"Hello, {name}! agent-platform MCP server is alive."


@mcp.tool()
def feature_scaffold(name: str, root: str | None = None, contract: str | None = None) -> dict[str, Any]:
    """Create docs/<type>/<name>/ with PRD.md and TASK.md from templates.

    `name` may include a `<type>/` prefix (e.g. "fix/login-bug" ->
    docs/fix/login-bug); a bare name defaults to docs/features/<name>.
    Fails if the directory already exists.
    """
    return feature_tools.scaffold(name, root=root, contract=contract)


@mcp.tool()
def feature_list_artifacts(name: str, root: str | None = None) -> dict[str, Any]:
    """List all markdown artifacts under docs/<type>/<name>/ with front-matter status."""
    return feature_tools.list_artifacts(name, root=root)


@mcp.tool()
def feature_gate_check(
    name: str, agent: str | None = None, verify: bool = False,
    root: str | None = None, verify_profile: str | None = None,
    risk_base: str | None = None,
    evidence: bool = False,
) -> dict[str, Any]:
    """Validate front-matter and links for a feature.

    If `agent` is provided, additionally verify prerequisite artifacts
    for that agent are present and `approved`. Items whose `name` starts
    with `fix/` or `hotfix/` use a lightweight prerequisite track (PRD +
    REVIEW); the result's `track` key reports `"full"` or `"light"`.
    Explicit root selects the project without mutating the active project.
    If verify is True, run verify_profile (argv) or the legacy shell command.
    A missing profile or execution error fails verification. Policy changes
    are advisory in P0. Raw build output is omitted.
    """
    return feature_tools.gate_check(name, agent=agent, verify=verify, root=root, verify_profile=verify_profile, risk_base=risk_base, evidence=evidence)


@mcp.tool()
def feature_render_view(name: str, root: str | None = None, gitignore: bool = True) -> dict[str, Any]:
    """Render docs/<type>/<name>/REVIEW-VIEW.html for human review (layout B).

    The page puts the PRD's `## 검토 요청` table first, then the service flow
    (an existing FLOW.drawio drawn as inline SVG; omitted when absent) beside the
    API summary, then the full documents folded.
    It is derived from the Markdown and kept out of git: `docs/**/REVIEW-VIEW.html`
    is appended to the target .gitignore unless gitignore=False. Explicit root
    selects the project without mutating the active project.
    """
    return feature_view_tools.render_view(name, root=root, gitignore=gitignore)


@mcp.tool()
def handoff_validate(
    from_agent: str, to_agent: str, feature: str,
    root: str | None = None, verify: bool | None = None,
    verify_profile: str | None = None, purpose: str | None = None,
    risk_base: str | None = None,
    evidence: bool = False,
) -> dict[str, Any]:
    """Validate plan_review, implementation_complete or rejected-result rework.

    Explicit root does not mutate the active project. Verification defaults
    to completion handoffs into review/security/qa/cicd; profiles are explicit.
    Policy changes are advisory in P0, not independent approval evidence.
    """
    return handoff_tools.validate(
        from_agent, to_agent, feature, root=root, verify=verify,
        verify_profile=verify_profile, purpose=purpose, risk_base=risk_base, evidence=evidence,
    )


@mcp.tool()
def experience_add(
    role: str, feature: str, cue: str, lesson: str, evidence_note: str,
    evidence: list[str], source_handoff: str, root: str | None = None,
) -> dict[str, Any]:
    """Record a draft, evidence-backed lesson before handoff. Approval is a separate explicit CLI step."""
    from agent_platform_mcp.learning import experience
    return experience.add(root, role, feature, {"cue": cue, "lesson": lesson, "evidence_note": evidence_note,
                                                "evidence": evidence, "source_handoff": source_handoff})


@mcp.tool()
def experience_list(root: str | None = None, role: str | None = None, status: str | None = None) -> dict[str, Any]:
    """List experience entries (metadata only); approved lessons are summarized in docs/experience/<role>/INDEX.md."""
    from agent_platform_mcp.learning import experience
    return experience.list_entries(root, role, status)


@mcp.tool()
def quant_run(
    feature: str, requirements: str, as_of: str, cli: str = "auto",
    dry_run: bool = False, timeout_sec: int = 600, root: str | None = None, model: str | None = None,
) -> dict[str, Any]:
    """Draft a quant report via explicitly delegated read-only CLI; no trading."""
    return quant.run(feature, requirements=requirements, as_of=as_of, cli=cli,
                        dry_run=dry_run, timeout_sec=timeout_sec, root=root, model=model)


@mcp.tool()
def investment_risk_run(
    feature: str, requirements: str, as_of: str, cli: str = "auto",
    dry_run: bool = False, timeout_sec: int = 600, root: str | None = None, model: str | None = None,
) -> dict[str, Any]:
    """Draft a investment-risk report via explicitly delegated read-only CLI; no trading."""
    return investment_risk.run(feature, requirements=requirements, as_of=as_of, cli=cli,
                        dry_run=dry_run, timeout_sec=timeout_sec, root=root, model=model)


@mcp.tool()
def investment_run(
    feature: str,
    requirements: str,
    as_of: str,
    cli: str = "auto",
    dry_run: bool = False,
    timeout_sec: int = 600,
    root: str | None = None, model: str | None = None,
) -> dict[str, Any]:
    """Draft INVESTMENT-REPORT.md via a read-only CLI toolset; no trading.

    Explicit delegation only. as_of is YYYY-MM-DD; output remains draft.
    Format validation does not establish financial accuracy or approval.
    """
    return investment.run(feature, requirements=requirements, as_of=as_of, cli=cli,
                          dry_run=dry_run, timeout_sec=timeout_sec, root=root, model=model)


@mcp.tool()
def plan_run(
    feature: str,
    requirements: str,
    action: str = "all",
    cli: str = "auto",
    dry_run: bool = False,
    timeout_sec: int = 600,
    root: str | None = None, model: str | None = None,
) -> dict[str, Any]:
    """Generate planning drafts and API specifications via an explicitly delegated CLI.

    cli: one of {auto, claude, codex, gemini, copilot}; auto uses trusted role/project routing.
    action: prd/all include API-SPEC.md and openapi.yaml when API changes (no FLOW.drawio);
    task updates TASK.md only. dry_run returns prompt/command only.
    missing_artifacts reports absent required Markdown files, not semantic validation.
    """
    return plan_tools.run(
        feature,
        requirements=requirements,
        action=action,
        cli=cli,
        dry_run=dry_run,
        timeout_sec=timeout_sec, root=root, model=model,
    )


@mcp.tool()
def backend_run(
    feature: str,
    cli: str = "auto",
    dry_run: bool = False,
    timeout_sec: int = 1800,
    root: str | None = None, model: str | None = None,
) -> dict[str, Any]:
    """Implement backend code and artifacts via external CLI (cli: auto|claude|codex|gemini|copilot)."""
    return backend_tools.run(feature, cli=cli, dry_run=dry_run, timeout_sec=timeout_sec, root=root, model=model)


@mcp.tool()
def review_run(
    feature: str,
    focus: str = "all",
    cli: str = "auto",
    dry_run: bool = False,
    timeout_sec: int = 600,
    root: str | None = None, model: str | None = None,
) -> dict[str, Any]:
    """Review a feature via external CLI; writes REVIEW.md.

    focus: one of {all, security, performance, style, structure}.
    cli: one of {auto, claude, codex, gemini, copilot}; auto uses trusted role/project routing.
    """
    return review_tools.run(feature, focus=focus, cli=cli, dry_run=dry_run, timeout_sec=timeout_sec, root=root, model=model)


@mcp.tool()
def audit_run(
    feature: str,
    scope: str = "all",
    cli: str = "auto",
    dry_run: bool = False,
    timeout_sec: int = 600,
    root: str | None = None, model: str | None = None,
) -> dict[str, Any]:
    """Security-audit a feature via external CLI; writes SECURITY-AUDIT.md (scope: all|owasp|secrets|deps)."""
    return audit_tools.run(feature, scope=scope, cli=cli, dry_run=dry_run, timeout_sec=timeout_sec, root=root, model=model)


@mcp.tool()
def standards_read(kind: str, name: str) -> dict[str, Any]:
    """Read a standards/workflows/templates document by name.

    kind: one of {standards, workflows, templates}
    name: file stem, e.g. "coding-style"
    """
    return standards_tools.read(kind, name)


@mcp.tool()
def standards_list() -> dict[str, list[str]]:
    """List available documents under standards/, workflows/, templates/."""
    return standards_tools.list_available()


@mcp.tool()
def qa_run(
    feature: str,
    scope: str = "plan",
    cli: str = "auto",
    dry_run: bool = False,
    timeout_sec: int = 600,
    root: str | None = None, model: str | None = None,
) -> dict[str, Any]:
    """Run QA work via external CLI; writes TEST-PLAN.md drafts."""
    return qa_tools.run(feature, scope=scope, cli=cli, dry_run=dry_run, timeout_sec=timeout_sec, root=root, model=model)


@mcp.tool()
def release_run(
    feature: str,
    action: str = "all",
    cli: str = "auto",
    model: str | None = None,
    dry_run: bool = False,
    timeout_sec: int = 600,
    root: str | None = None,
) -> dict[str, Any]:
    """Produce CICD artifacts via external CLI (action: pr-body|release-note|checklist|all)."""
    return release_tools.run(
        feature, action=action, cli=cli, model=model, dry_run=dry_run, timeout_sec=timeout_sec, root=root
    )


@mcp.tool()
def project_init(
    project_name: str,
    package_path: str,
    language: str = "kotlin",
    java_version: int | None = None,
    kotlin_version: str | None = None,
    spring_boot_version: str | None = None,
    gradle_version: str | None = None,
    dependencies: list[str] | None = None,
    target_dir: str | None = None,
    git_commit: bool = True,
) -> dict[str, Any]:
    """Create a Spring Boot project skeleton.

    project_name: kebab-case name (e.g. my-service)
    package_path: base package (e.g. com.example.myservice)
    language: "kotlin" (default, clones springboot-kotlin-skeleton) or "java" (Spring Initializr)
    dependencies: list of Spring Initializr IDs (e.g. ["webflux", "r2dbc", "actuator"])
    target_dir: destination parent directory (default: parent of agent-platform root)
    git_commit: if true (default), runs git init + initial commit in the new project
    """
    return project_tools.init(
        project_name=project_name,
        package_path=package_path,
        language=language,
        java_version=java_version,
        kotlin_version=kotlin_version,
        spring_boot_version=spring_boot_version,
        gradle_version=gradle_version,
        dependencies=dependencies,
        target_dir=target_dir,
        git_commit=git_commit,
    )


@mcp.tool()
def confluence_fetch_page(page_id: str) -> dict[str, Any]:
    """Fetch a Confluence Cloud page by ID and return its content as markdown.

    Requires env vars: CONFLUENCE_URL, CONFLUENCE_EMAIL, CONFLUENCE_API_TOKEN.
    Returns {title, body_markdown, url, last_modified} on success,
    or {error: "..."} on failure.
    """
    return confluence_tools.fetch_page(page_id)


@mcp.tool()
def confluence_list_space(space_key: str, limit: int = 20) -> dict[str, Any]:
    """List pages in a Confluence Cloud space by space key.

    Requires env vars: CONFLUENCE_URL, CONFLUENCE_EMAIL, CONFLUENCE_API_TOKEN.
    Returns {space_key, pages: [{id, title, last_modified}]} on success,
    or {error: "..."} on failure.
    """
    return confluence_tools.list_space(space_key, limit=limit)


@mcp.tool()
def confluence_create_page(
    space_key: str,
    parent_title: str,
    title: str,
    body_markdown: str,
) -> dict[str, Any]:
    """Create a Confluence Cloud page under a given parent page.

    Converts body_markdown (Markdown text) to Confluence storage format automatically.
    `![alt](attachment:f.png)` embeds an attached image; `![alt](drawio:FLOW.drawio)` embeds a
    draw.io macro for that attachment (attach it first; needs the draw.io app).
    Requires env vars: CONFLUENCE_URL, CONFLUENCE_EMAIL, CONFLUENCE_API_TOKEN.
    Returns {title, page_id, url} on success, or {error: "..."} on failure.
    Duplicate page titles result in an error — no overwrite.
    """
    return confluence_tools.create_page(
        space_key=space_key,
        parent_title=parent_title,
        title=title,
        body_markdown=body_markdown,
    )


@mcp.tool()
def confluence_attach_file(page_id: str, file_path: str) -> dict[str, Any]:
    """Attach a local file (.drawio, .png, ...) to an existing Confluence page by ID.

    Same-name uploads become a new attachment version.
    Requires env vars: CONFLUENCE_URL, CONFLUENCE_EMAIL, CONFLUENCE_API_TOKEN.
    Returns {file, status, page_id} on success, or {error: "..."} on failure.
    """
    return confluence_tools.attach_file(page_id, file_path)


@mcp.tool()
def confluence_update_page(page_id: str, body_markdown: str, title: str = "") -> dict[str, Any]:
    """Replace the body of an existing Confluence page/draft by ID with Markdown.

    Markdown syntax as confluence_create_page (incl. `![alt](drawio:FLOW.drawio)`).

    Empty title keeps the current title (an untitled draft needs one). page_id must be a
    decimal Confluence id. Only a current page or a draft is written: a trashed, archived or
    other non-current page is refused with {error, page_status} (an update would restore it).
    A 409 (saved meanwhile) re-reads the page and retries once, replacing that edit (it stays in
    the version history); a second 409 is {error, http_status: 409, code: "confluence_conflict"}.
    Requires env vars: CONFLUENCE_URL, CONFLUENCE_EMAIL, CONFLUENCE_API_TOKEN.
    Returns {title, page_id, url, version} on success, or {error, http_status?} on failure.
    """
    return confluence_tools.update_page(page_id, body_markdown, title)


@mcp.tool()
def confluence_sync_feature(
    space_key: str,
    parent_title: str,
    feature_name: str,
    overview: bool = True,
    attach_flow: bool = True,
    root: str | None = None,
) -> dict[str, Any]:
    """Upload a feature's docs/<type>/<feature_name>/ artifacts to Confluence.

    With overview (default) a feature page titled feature_name is created under
    parent_title — the PRD's 검토 요청 table, 개요·범위·API 요약 and the flow as Mermaid
    text — and every .md becomes a child page of it; FLOW.drawio is attached to that page
    when attach_flow. overview=False keeps the old flat layout (pages under parent_title).
    `feature_name` may include a `<type>/` prefix; a bare name means docs/features/<name>.
    `root` is a project path or registered project_id; omitted, the default target project
    (TARGET_PROJECT_ROOT env var, else the registry `default` in .agent-projects.json) is used.
    Returns {feature, overview, attachments, results: [{file, status, url|error}]}.
    A symlinked/outside .md or FLOW.drawio, or one with a high-confidence secret pattern
    (private key, AWS/GitHub/Notion/Slack/Atlassian token), is not sent: status skipped,
    error names the pattern kind only. A FLOW.drawio the scan cannot read (not UTF-8, not XML,
    compressed page) is not attached either. With no publishable .md nothing is sent and a
    warning is returned. A symlinked feature directory or a name with `..` is an error.
    Partial failures are collected — all files are attempted regardless of individual errors.
    Pages are created, never updated: re-running with the same titles fails on duplicates.
    """
    return confluence_tools.sync_feature(
        space_key=space_key,
        parent_title=parent_title,
        feature_name=feature_name,
        overview=overview,
        attach_flow=attach_flow,
        root=root,
    )


@mcp.tool()
def apidog_list_endpoints(project_id: str) -> dict[str, Any]:
    """List all API endpoints from an API Dog project (summarized).

    Requires env var: APIDOG_API_TOKEN.
    Returns {project_id, title, version, endpoints_count,
             endpoints: [{method, path, summary, operation_id, tags}]}
    or {error: "..."} on failure.
    """
    return apidog_tools.list_endpoints(project_id)


@mcp.tool()
def apidog_export_openapi(project_id: str) -> dict[str, Any]:
    """Export full OpenAPI 3.0 spec from an API Dog project.

    Requires env var: APIDOG_API_TOKEN.
    Returns {project_id, openapi_version, title, version, endpoints_count, spec}
    or {error: "..."} on failure.
    """
    return apidog_tools.export_openapi(project_id)


@mcp.tool()
def apidog_fetch_endpoint_detail(
    project_id: str,
    path: str,
    method: str,
) -> dict[str, Any]:
    """Fetch full request/response detail for a single endpoint from an API Dog project.

    Requires env var: APIDOG_API_TOKEN.
    Returns {method, path, summary, description, parameters, request_body, responses}
    or {error: "..."} on failure.
    """
    return apidog_tools.fetch_endpoint_detail(project_id, path=path, method=method)


@mcp.tool()
def notion_sync_feature(
    feature_name: str,
    parent_page_id: str | None = None,
    root: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Publish a feature's docs/<type>/<feature_name>/*.md to Notion (idempotent upsert).

    Requires env var NOTION_TOKEN (integration secret) and a parent page shared with that
    integration (Share → Connections). parent_page_id (32 hex, hyphens allowed) defaults to
    the project's `project-publish-set --target notion` setting; there is no env default.
    Refused (error) unless that project's publish target is notion — an unregistered or
    unset project counts as none, even when parent_page_id is passed explicitly.
    Layout: parent → overview page titled `<type>/<name>` → one child page per .md (file stem).
    Re-running updates the same pages (mapping in .local/publish/, then title lookup).
    dry_run returns planned_create/planned_update without any remote call or token.
    A symlinked/outside .md, or one with a high-confidence secret pattern, is skipped (error
    names the pattern kind only, never the value); the overview leaves such a PRD/FLOW out.
    Returns {feature, parent_page_id, dry_run, overview, results: [{file, title, status,
    page_id, url, error}]} or {error}.
    """
    return notion_tools.sync_feature(feature_name, parent_page_id=parent_page_id, root=root, dry_run=dry_run)


@mcp.tool()
def publish_feature(feature: str, root: str | None = None, dry_run: bool = False) -> dict[str, Any]:
    """Publish a feature to the project's configured target (none | confluence | notion).

    The target is set per project with `agent-platform-agent project-publish-set`; unset or
    unregistered means none → status skipped with no remote call. confluence delegates to
    confluence_sync_feature (create-only, overview + FLOW.drawio attachment); notion calls
    notion_sync_feature. Only runs when called explicitly — handoff never publishes.
    Returns {feature, project_id, target, status: skipped|planned|published|partial|failed,
    reason, result} or {error}.
    """
    return publish_tools.publish_feature(feature, root=root, dry_run=dry_run)


@mcp.tool()
def publish_spec(slug: str | None = None, index: bool = False, allow_draft: bool = False,
                 dry_run: bool = False, root: str | None = None, adopt_from: str | None = None,
                 confirm: bool = False) -> dict[str, Any]:
    """Publish one SPEC (docs/specs/<slug>/SPEC.md) or, with index=True, the remote INDEX page
    titled `<project_id> 기능 목록` to the project's publish target. Pass exactly one of slug/index.

    Changes a remote page, so a call without dry_run, and any allow_draft call, sends nothing unless
    confirm=true: it returns status confirmation_required with the plan (title, target, parent).
    Pass confirm=true only after the user agreed. A dry_run (no allow_draft) needs no confirm.
    Target none (or an unregistered project) → skipped with no remote call. Only status: approved
    SPECs are sent unless allow_draft; §6 history rows of fix/·hotfix/ work are hidden. A
    symlinked/missing SPEC or a secret pattern in the text to send (title included; kind only, never
    the value) → skipped before any call. Pages are created or updated directly under the configured
    parent only when they carry this project's ownership marker; a same-title page without it →
    failed with code title_conflict; another project_id's marker → failed with code foreign_owner
    and found_project_id, unless adopt_from names that ID (or the registry record lists it in
    previous_ids): then it is adopted and reported (adopted_from). Never overwritten otherwise.
    Only runs when called explicitly — handoff and gate never publish.
    Returns {feature: specs/<slug>|specs/INDEX, project_id, target, status: skipped|planned|
    confirmation_required|published|failed, reason, result: {page_id, url, action: created|updated,
    version?, warning?, adopted_from?} | {code, http_status?, found_project_id?} | null} or {error, code?}.
    """
    return spec_publish_tools.publish_spec_confirmed(slug=slug, index=index, allow_draft=allow_draft,
                                                     dry_run=dry_run, root=root, adopt_from=adopt_from,
                                                     confirm=confirm)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
