"""Investment research reports; no trading or product-code execution contract."""

from datetime import date
from pathlib import Path
from typing import Any

from agent_platform_mcp.config import ROOT
from agent_platform_mcp.tools import runner, stdout_artifacts

REPORT_FILE = "INVESTMENT-REPORT.md"
# Requested review parts and the report section each one fills. `challenge` is the counter-review run.
PART_SECTIONS = {"thesis": "## 2. Evidence, Thesis and Counterevidence", "strategy": "## 3. Strategy and Statistics",
                 "risk": "## 4. Risk: Exposure, Scenarios, Controls", "challenge": "## 5. Counter-review"}
AUTHOR_PARTS = ("thesis", "strategy", "risk")
CHALLENGE = "investment-challenge"  # stdout_artifacts validation profile of a challenge run
NOT_REVIEWED = "not_reviewed"


def _parts(parts) -> tuple[str, ...]:
    if parts is None:
        return AUTHOR_PARTS
    if isinstance(parts, str) or not parts or any(part not in PART_SECTIONS for part in parts):
        raise ValueError(f"parts must be a non-empty list of {sorted(PART_SECTIONS)}")
    chosen = tuple(part for part in PART_SECTIONS if part in parts)
    if "challenge" in chosen and len(chosen) > 1:
        raise ValueError("challenge runs alone in a fresh session; do not combine it with author parts")
    return chosen


def _section(body: str, heading: str) -> tuple[int, int]:
    """Line span of a section's body (after its heading, up to the next `## ` heading)."""
    lines = body.split("\n")
    start = lines.index(heading) + 1
    end = next((i for i in range(start, len(lines)) if lines[i].startswith("## ")), len(lines))
    return start, end


def _replace(body: str, heading: str, text: str) -> str:
    lines = body.split("\n")
    start, end = _section(body, heading)
    return "\n".join(lines[:start] + ["", text.strip(), ""] + lines[end:])


def _author_task(feature, requirements, as_of, parts) -> str:
    skipped = [PART_SECTIONS[part] for part in AUTHOR_PARTS if part not in parts]
    return (f"투자 리서치 '{feature}'를 수행한다. 기준일 as_of: {as_of}.\n"
            f"요청 관점: {', '.join(parts)}.\n"
            f"사용자 요구사항:\n{requirements}\n\n"
            f"보고서 템플릿: {ROOT / 'templates' / REPORT_FILE}\n"
            f"검토 기준: {ROOT / 'standards/reference/investment-development.md'}\n"
            f"# {stdout_artifacts.TITLES['investment']}: {feature}\n"
            + "\n".join(stdout_artifacts.SECTIONS["investment"])
            + "\n위 제목과 섹션을 유지한 Markdown 본문만 stdout으로 출력한다.\n"
            + (f"요청하지 않은 절({', '.join(skipped)})은 제목만 두고 본문에 {NOT_REVIEWED}라고 쓴다.\n" if skipped else "")
            + f"{PART_SECTIONS['challenge']} 절은 작성하지 않고 {NOT_REVIEWED}로 둔다(별도 반대 검토 실행이 채운다).\n"
            "파일·제품 코드·계좌를 변경하지 않는다. 자료가 부족하면 INSUFFICIENT로 보고한다.\n"
            "기준일의 시장·시간대·장 마감 시각이 불명확하면 명시하고 확정 판단을 보류한다.")


def _challenge_task(feature, requirements, as_of, report: Path) -> str:
    return (f"투자 보고서 '{feature}'의 반대 검토(counter-review)를 수행한다. 기준일 as_of: {as_of}.\n"
            f"검토할 보고서: {report}\n"
            "이 보고서와 그 2절이 인용한 원출처만 읽는다. 작성자의 작업 메모·DECISIONS·다른 작업 문서는 읽지 않는다.\n"
            "결론을 뒤집을 반대 근거, 시점·단위·출처 오류, 검토되지 않은 위험, 과장된 확신을 찾고 동의하는 항목도 근거와 함께 적는다.\n"
            f"사용자 요구사항:\n{requirements}\n\n"
            f"# {stdout_artifacts.TITLES[CHALLENGE]}: {feature}\n{PART_SECTIONS['challenge']}\n"
            "위 제목과 섹션 하나만 담은 Markdown 본문만 stdout으로 출력한다. 다른 절을 다시 쓰지 않는다.\n"
            "파일·제품 코드·계좌를 변경하지 않는다.")


def _run(feature: str, requirements: str, as_of: str, cli: str, dry_run: bool, timeout_sec: int,
         context: runner.ProjectContext, model: str | None, parts: tuple[str, ...]) -> dict[str, Any]:
    from agent_platform_mcp import frontmatter
    from agent_platform_mcp.tools.feature import safe_path

    challenge = parts == ("challenge",)
    directory = runner.feature_directory(feature, context)
    output = directory / REPORT_FILE
    local_context, sources = runner.context_block(feature, context.path)
    if challenge:
        safe_path(output, context.path)
        if not output.is_file():
            raise FileNotFoundError(f"counter-review needs an existing {REPORT_FILE}")
        # Only the shared policy and the report: the work folder's other documents are the author's notes.
        local_context = local_context.split("\n\n# Current Work Metadata", 1)[0]
        sources = [sources[0], str(output)]
        task = _challenge_task(feature, requirements, as_of, output)
    else:
        task = _author_task(feature, requirements, as_of, parts)
    prompt = runner.role_prompt("investment", task=task, context=(
        f"TARGET_PROJECT: {context.path}\nArtifact directory: {directory}\n"
        f"Output transport: stdout Markdown only; wrapper writes {REPORT_FILE}.\n\n{local_context}"))
    command = runner.build_cmd(cli, prompt, context.path, model=model, read_only=True)
    # Research only: the parent persists the validated report, not the child CLI.
    if dry_run:
        return {"feature": feature, "as_of": as_of, "parts": list(parts), "dry_run": True, "command": command,
                "prompt_preview": runner.preview(prompt),
                "prompt_sources": runner.prompt_sources("investment") + sources,
                "output_path": str(output)}
    proc = runner.run_cli(cli, command, context.path, timeout_sec)
    runner.feature_directory(feature, context)
    today = date.today().isoformat()
    if challenge:
        body, metadata = stdout_artifacts.prepare(proc.stdout, role=CHALLENGE, feature=feature, exit_code=proc.returncode)
        result = {"feature": feature, "as_of": as_of, "parts": list(parts), "exit_code": proc.returncode,
                  "output_path": str(output), **metadata, "stderr_tail": "", "warnings": []}
        if metadata["artifact_invalid"]:
            return result | {"summary": "counter-review rejected by format validation; report unchanged"}
        start, end = _section(body.rstrip("\n"), PART_SECTIONS["challenge"])
        review = "\n".join(body.rstrip("\n").split("\n")[start:end])
        current = output.read_text(encoding="utf-8")
        author = (frontmatter.parse(current) or {}).get("ai_backend")
        if author == cli:
            result["warnings"].append(f"counter-review used the author's backend ({cli}); prefer a different one")
        updated = frontmatter.update(_replace(current, PART_SECTIONS["challenge"], review),
                                     {"status": "draft", "updated": today, "counter_review_backend": cli})
        output.write_text(updated, encoding="utf-8")
        return result | {"summary": runner.preview(review, 400)}
    body, metadata = stdout_artifacts.prepare(proc.stdout, role="investment", feature=feature, exit_code=proc.returncode)
    if not metadata["artifact_invalid"]:
        body = _replace(body.rstrip("\n"), PART_SECTIONS["challenge"], NOT_REVIEWED) + "\n"
    prefix = (f"---\nagent: investment\nfeature: {feature}\nstatus: draft\n"
              f"created: {today}\nupdated: {today}\nas_of: {as_of}\nai_backend: {cli}\n---\n\n")
    output.write_text(stdout_artifacts.metadata_prefix(prefix, metadata) + body, encoding="utf-8")
    return {"feature": feature, "as_of": as_of, "parts": list(parts), "exit_code": proc.returncode,
            "output_path": str(output), **metadata, "stderr_tail": "",
            "summary": runner.preview(body, 400)}


def run(feature: str, requirements: str, as_of: str, cli: str = "auto", dry_run: bool = False,
        timeout_sec: int = 600, root: str | Path | None = None, model: str | None = None,
        parts: list[str] | None = None) -> dict[str, Any]:
    """Write a draft investment report for an explicit YYYY-MM-DD research cutoff.

    `parts` selects thesis/strategy/risk (default: all three); unrequested sections say not_reviewed.
    `["challenge"]` alone fills only the Counter-review section of an existing report.
    """
    chosen = _parts(parts)
    if not requirements or not requirements.strip():
        raise ValueError("requirements must be non-empty")
    if not isinstance(as_of, str) or date.fromisoformat(as_of).isoformat() != as_of:
        raise ValueError("as_of must be YYYY-MM-DD")
    if timeout_sec <= 0:
        raise ValueError("timeout_sec must be positive")
    context = runner.resolve_project(root)
    return runner.execute(context, feature, "investment", cli, model, dry_run,
        lambda selected_cli, selected: _run(feature, requirements.strip(), as_of, selected_cli, dry_run,
                                            timeout_sec, context, selected, chosen))
