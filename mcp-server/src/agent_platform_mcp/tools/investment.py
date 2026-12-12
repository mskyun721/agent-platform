"""Investment research reports; no trading or product-code execution contract."""

import re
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


REQUIRED = stdout_artifacts.SECTIONS["investment"]
STALE = "STALE:"  # first line of a Counter-review whose reviewed sections changed afterwards


def _index(lines: list[str], headings) -> dict[str, int]:
    """First line index of each wanted heading, by the validation rule (outside fences, right-stripped)."""
    found: dict[str, int] = {}
    for index, line in stdout_artifacts.outside_fences(lines)[0]:
        if line in headings and line not in found:
            found[line] = index
    return found


def _span(lines: list[str], heading: str, headings=REQUIRED) -> tuple[int, int]:
    """Body lines of `heading`: after it, up to the next required heading (sub-headings stay inside)."""
    index = _index(lines, headings)
    start = index[heading] + 1
    return start, min([i for i in index.values() if i >= start], default=len(lines))


def _block(lines: list[str]) -> list[str]:
    while lines and not lines[0].strip():
        lines = lines[1:]
    while lines and not lines[-1].strip():
        lines = lines[:-1]
    return lines


def _put(lines: list[str], heading: str, body: list[str], crlf: bool = False) -> list[str]:
    """Replace a section body; inserted lines take the file's line ending (`crlf`) so endings never mix."""
    start, end = _span(lines, heading)
    inserted = [""] + [line.rstrip("\r") for line in _block(body)] + [""]
    return lines[:start] + ([line + "\r" for line in inserted] if crlf else inserted) + lines[end:]


def _plain(lines: list[str]) -> list[str]:
    """Section text for comparison, independent of line endings."""
    return [line.rstrip("\r") for line in lines]


def _body(lines: list[str], heading: str, headings=REQUIRED) -> list[str]:
    start, end = _span(lines, heading, headings)
    return _block(lines[start:end])


def _shape(path: Path) -> list[str]:
    """Why an existing report cannot take section-level updates; empty when it can."""
    from agent_platform_mcp import frontmatter
    text = path.read_bytes().decode("utf-8")
    problems = []
    meta = frontmatter.parse(text)
    if meta is None:
        problems.append("front-matter missing")
    elif not meta.get("status"):
        problems.append("front-matter has no status")
    if str((meta or {}).get("artifact_invalid", "")).lower() == "true":
        problems.append("it is a failed-validation placeholder (artifact_invalid: true)")
    missing = [heading for heading in REQUIRED if heading not in _index(text.split("\n"), REQUIRED)]
    if missing:
        problems.append("missing sections: " + ", ".join(missing))
    return problems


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
         context: runner.ProjectContext, model: str | None, parts: tuple[str, ...], explicit: bool) -> dict[str, Any]:
    from agent_platform_mcp import frontmatter
    from agent_platform_mcp.tools.feature import safe_path

    challenge = parts == ("challenge",)
    directory = runner.feature_directory(feature, context)
    output = directory / REPORT_FILE
    safe_path(output, context.path)
    existing = output.is_file()
    problems = _shape(output) if existing else []
    # Checked before any CLI runs: a challenge needs the seven-section report, and a partial author run
    # must not replace a report whose other sections it cannot keep.
    if challenge and not existing:
        raise FileNotFoundError(f"counter-review needs an existing {REPORT_FILE}")
    if problems and (challenge or (explicit and set(parts) != set(AUTHOR_PARTS))):
        raise ValueError(f"existing {REPORT_FILE} cannot take a section-level update: {'; '.join(problems)}. "
                         "Run a full author run (all parts) to rewrite it in the current format first.")
    splice = existing and not problems
    local_context, sources = runner.context_block(feature, context.path)
    if challenge:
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
    role = CHALLENGE if challenge else "investment"
    body, metadata = stdout_artifacts.prepare(proc.stdout, role=role, feature=feature, exit_code=proc.returncode)
    result = {"feature": feature, "as_of": as_of, "parts": list(parts), "exit_code": proc.returncode,
              "output_path": str(output), **metadata, "stderr_tail": "", "warnings": []}
    produced = body.rstrip("\n").split("\n")
    if splice:
        if metadata["artifact_invalid"]:
            return result | {"summary": "output rejected by format validation; existing report unchanged"}
        current = output.read_bytes().decode("utf-8")  # no newline translation: kept sections stay byte-for-byte
        meta = frontmatter.parse(current) or {}
        lines = current.split("\n")
        crlf = current.count("\r\n") * 2 > current.count("\n")  # the file's dominant line ending
        if challenge:
            review = _body(produced, PART_SECTIONS["challenge"], stdout_artifacts.SECTIONS[CHALLENGE])
            lines = _put(lines, PART_SECTIONS["challenge"], review, crlf)
            changes = {"status": "draft", "updated": today, "counter_review_backend": cli}
            if meta.get("ai_backend") == cli:
                result["warnings"].append(f"counter-review used the author's backend ({cli}); prefer a different one")
            summary = runner.preview("\n".join(review), 400)
        else:
            changed = []
            full = set(parts) == set(AUTHOR_PARTS)
            # A full run rewrites every author section (1-4, 6, 7); a partial run only its parts. Section 5 is never replaced here.
            targets = [h for h in REQUIRED if h != PART_SECTIONS["challenge"]] if full else [PART_SECTIONS[p] for p in parts]
            for heading in targets:
                new = _body(produced, heading)
                if _plain(new) != _plain(_body(lines, heading)):
                    changed.append(heading.removeprefix("## "))
                    lines = _put(lines, heading, new, crlf)
            review = _plain(_body(lines, PART_SECTIONS["challenge"]))
            filled = review and [line.strip() for line in review] != [NOT_REVIEWED]
            if changed and filled:
                previous = []
                if review[0].startswith(STALE):  # keep one STALE line; merge the newly changed sections into it
                    match = re.search(r"바뀐 절: (.*)\. 새 challenge", review[0])
                    previous = match.group(1).split(", ") if match else []
                    review = _block(review[1:])
                merged = list(dict.fromkeys(previous + changed))
                lines = _put(lines, PART_SECTIONS["challenge"],
                             [f"{STALE} 이 반대 검토 뒤에 바뀐 절: {', '.join(merged)}. 새 challenge 실행이 필요하다.", ""] + review, crlf)
                result["warnings"].append("counter-review marked stale: " + ", ".join(changed))
            changes = {"status": "draft", "updated": today, "ai_backend": cli}
            if full:
                changes["as_of"] = as_of
            elif str(meta.get("as_of")) != as_of:
                result["warnings"].append(f"as_of {as_of} differs from the report's as_of {meta.get('as_of')}")
            result["kept_sections"] = [h.removeprefix("## ") for h in REQUIRED if h not in targets]
            summary = runner.preview("\n".join(produced), 400)
        output.write_bytes(frontmatter.update("\n".join(lines), changes).encode("utf-8"))
        return result | {"summary": summary}
    if existing and metadata["artifact_invalid"]:
        # An existing report (older layout or placeholder) is never replaced by a failed-validation placeholder.
        return result | {"error": f"output rejected by format validation; existing {REPORT_FILE} unchanged",
                         "summary": "existing report unchanged"}
    if not metadata["artifact_invalid"]:
        body = "\n".join(_put(produced, PART_SECTIONS["challenge"], [NOT_REVIEWED])) + "\n"
    prefix = (f"---\nagent: investment\nfeature: {feature}\nstatus: draft\n"
              f"created: {today}\nupdated: {today}\nas_of: {as_of}\nai_backend: {cli}\n---\n\n")
    output.write_text(stdout_artifacts.metadata_prefix(prefix, metadata) + body, encoding="utf-8")
    return result | {"summary": runner.preview(body, 400)}


def run(feature: str, requirements: str, as_of: str, cli: str = "auto", dry_run: bool = False,
        timeout_sec: int = 600, root: str | Path | None = None, model: str | None = None,
        parts: list[str] | None = None) -> dict[str, Any]:
    """Write a draft investment report for an explicit YYYY-MM-DD research cutoff.

    `parts` selects thesis/strategy/risk (default: all three); unrequested sections say not_reviewed.
    When a valid seven-section report exists, a full run (all three parts) rewrites sections 1-4, 6 and 7
    and a partial run replaces only its sections, keeping every other section byte-for-byte. Section 5
    is never rewritten by an author run: when filled and another section changed, it is kept and marked STALE. `["challenge"]` alone fills only the Counter-review section.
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
                                            timeout_sec, context, selected, chosen, parts is not None))
