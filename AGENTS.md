# Agent Platform — Shared Agent Guide

모든 CLI 호스트(Claude Code·Codex·Gemini CLI·Copilot CLI)가 읽는 공통 규칙 원본이다.
`CLAUDE.md`·`GEMINI.md` 는 이 파일을 가져오고, 호스트별 차이는 끝의 Host Notes 에 둔다.

## Project Overview

agent-platform은 Claude Code·Codex·Gemini CLI·Copilot CLI 실행 backend와 MCP 서버로 대상 백엔드 프로젝트의 기획→개발→리뷰→보안→QA→릴리스를 조율한다. 이 repo의 서버는 Python/FastMCP이고, Kotlin/Java Spring WebFlux 규칙은 생성·지원 대상 프로젝트에 적용된다. 패키지·레이어 구조는 각 target 의 `ARCHITECTURE.md` 가 정의한다(플랫폼은 `templates/ARCHITECTURE.md` 프리셋만 제공).

## Core Policy

- 산출물은 항상 `{TARGET_PROJECT}/docs/<type>/<name>/` 에 `templates/` front-matter 로 저장한다. 요청에 경로가
  없어도 같고, 임의 경로(`docs/flows/` 등)에 쓰지 않는다. `<type>` 은 `features`(신규 기능), `fix`(버그 수정),
  `refactor`(리팩토링) 등이다(브랜치 타입은 `standards/commit-convention.md`).
- `TARGET_PROJECT` 는 `agent-platform/.agent-projects.json` 의 `default` 가 가리키는 등록 프로젝트 경로다
  (`agent-platform-agent project-list` 로 확인). 요청이 다른 프로젝트를 가리키면 그 등록 ID·폴더명·경로를
  `root` 로 명시한다. 명시적 `root` 는 기본 타겟을 바꾸지 않고, worktree 는 요청한 실제 경로를 유지한다.
- 예외: 플랫폼 자체 개선은 명시적 `root`/`--root` 로 플랫폼 루트를 선택하고 `agent-platform/docs/<type>/<name>/` 에
  저장한다. 그 밖에는 `agent-platform/docs/` 에 산출물을 쓰지 않는다.
- 플랫폼 repo 루트의 `PROMPT/`, `docs/**` 는 로컬 작업 영역이다. 사용자가 명시한 경우만 읽고, 공통 reference 는
  `standards/reference/**` 에 둔다.
- 문서 산출물(md·Confluence·Notion 게시 포함)은 문어체 서술문이 아니라 개조식 보고서 형식으로 쓴다.
  항목은 명사형으로 끝낸다(예: "~함", "~필요", "~완료", "~예정"). 코드·명령·인용문·front-matter 는 예외다.
- 산출물 원본은 `status: draft` 다. 사람 또는 담당 역할이 검수한 뒤 `approved` 또는 `rejected` 로 승격한다.
  검증 명령의 성공과 문서 승인은 다르며, 구현 변경 후 이전 승인을 재사용하지 않는다.
- PR 생성, push, 배포 등 외부 변경 액션은 사용자 확인 후에만 수행한다.
- 실행 관측 상태는 ignored `.local/state.db` 에 저장하며 원문 프롬프트·소스·도구 출력은 기본 수집하지 않는다.

## Always-On Rules

사용자가 agent-platform 을 언급하지 않아도 이 repo 에서 시작한 세션은 항상 적용한다. 코드 수정뿐 아니라
문서·다이어그램·분석·조사 요청에도 동일하다.

- 코드/문서를 읽기 전에 아래 graphify 절을 따른다.
- 작업·역할 시작 전 `standards/reference/role-skills.md` 에서 해당 역할의 스킬을 확인해 조건에 맞는 것만 쓴다.
  쓰지 않으면 사유를 밝히고, 미설치·미노출 스킬을 사용했다고 주장하지 않는다. 실제 사용은 역할 산출물의
  Skill Usage 에 기록한다. 스킬은 공통 정책·승인 범위·도구 권한을 바꾸지 않는다.
- 요청에 명시된 대상 경로가 등록 프로젝트 목록(`project-list`)에 없거나, 목록이 여러 개인데 요청에서 어느
  프로젝트인지 알 수 없으면 작업 전에 확인한다.
- 개발·수정 요청은 직접 고치지 않고 orchestrator 흐름(planner → backend → reviewer → security/dba → qa)으로 처리한다.
  scaffold 전에 `standards/agents/orchestrator.md` 의 Work-type Triage 로 유형·계약·risk 를 판단하고 사용자 확인을 받는다.

## CLI Defaults

- 기본 backend 는 Claude Code 다. 사용자 `[AI: claude|codex|gemini|copilot]` 태그가 있으면 그 지시가 우선한다.
  모든 역할은 선택된 backend 로 실행할 수 있고, 네 CLI 각각으로 전체 흐름을 단독 수행할 수 있다.
- reviewer 산출물은 backend 와 무관하게 같은 `REVIEW.md` 형식을 따른다.
- 호스트별 adapter(`.claude/agents/`, `GEMINI.md`, `.gemini/`, `.github/agents/`)는 `scripts/sync_hosts.py`
  (Claude 는 `sync_claude_settings.py`)가 `standards/agents/*.md` 에서 생성한다. 직접 수정하지 않는다.
- `.agent-config.json` 의 `preferred_cli` 는 사용자가 답할 수 없는 MCP wrapper fallback 용도다.

## Agents

역할 지시 원본은 `standards/agents/<role>.md` 다. 역할 요청은 현재 세션에서 그 원본을 읽고 직접 수행하며,
MCP 나 `agent-platform-agent run` 을 요구하지 않는다. MCP 는 사용자가 다른 AI backend 위임을 명시했거나
scaffold/gate/handoff 같은 플랫폼 동작을 재사용할 때만 쓴다(도구 목록: `standards/reference/mcp-tools.md`).
산출물 경로는 Core Policy 를 따른다.

| Agent | 역할 | 산출물 |
|---|---|---|
| `orchestrator` | 라우팅·handoff·질문 — 대화 세션이 직접 수행. subagent 는 무인 전체 흐름 요청에만 | - |
| `investment` | 투자 근거·반대 근거, 전략·통계·백테스트, 노출·손실 시나리오·통제 검토와 별도 실행의 반대 검토 | `INVESTMENT-REPORT.md` |
| `planner` | 요구사항/작업계획·API | `PRD.md`, `TASK.md`, `API-SPEC.md`, API 변경 시 `openapi.yaml` |
| `backend` | 구현·테스트·문서화 | 대상 프로젝트 코드, `API-SPEC.md`, `DECISIONS.md` |
| `reviewer` | 구현 코드 리뷰 | `REVIEW.md` |
| `security` | 보안 감사 | `SECURITY-AUDIT.md` |
| `dba` | DB 스키마·인덱스·쿼리 복잡도 검토, 조회 1초 SLO 판정 | `DB-REVIEW.md`(변경이 없으면 "해당 없음"과 근거), 프로젝트 단위 `docs/db/DB-CATALOG.md` 갱신 |
| `qa` | 테스트 계획·검증 | `TEST-PLAN.md`, 필요 시 테스트·`bugs/BUG-*.md` |
| `cicd` | PR/릴리스/배포 준비 | `PR-BODY.md`, `RELEASE-NOTE.md`, `DEPLOY-CHECKLIST.md` |

## Work Contracts

- 기본은 PRD/TASK 계약이다. 작은 작업은 `feature_scaffold(..., contract="work-v1")` 또는
  `new-feature <name> --contract work-v1` 로 `WORK.md` 하나를 쓴다. 이 계약에서는 직접 세션이
  목표·범위·위험·검증·결정·결과를 기록하며 별도 planner 호출은 필수가 아니다.
- 역할 wrapper(`plan_run`·`backend_run` 등)는 기존 계약 문서를 생성하므로 WORK 작업에 자동 호출하지 않는다.
- 위험은 low/high 를 명시하고 high 에는 사유와 완료 전 보안 검토를 남긴다.
- `REVIEW.md`, `SECURITY-AUDIT.md`, `DB-REVIEW.md` 는 별도로 작성한다. qa·cicd 인계 gate 는 `DB-REVIEW.md` 를
  항상 요구하며, 마이그레이션·쿼리 변경이 없으면 "해당 없음" 으로 작성·승인한다.

## Experience Library

형식은 `templates/EXPERIENCE.md`.

- 역할 시작 시 `{TARGET_PROJECT}/docs/experience/<role>/INDEX.md` 가 있으면 읽는다. INDEX 에는 approved 항목만
  있으며 개별 draft/rejected 파일은 읽지 않는다.
- handoff 직전, 이번 작업에서 근거 파일이 실제로 있는 교훈 0~3개를 MCP `experience_add` 또는
  `agent-platform-agent experience add --root R --role ROLE --feature F`(stdin JSON)로 draft 기록한다.
  근거가 없으면 기록하지 않는다. 추측·일반론·비밀값 금지.
- `experience approve|reject` 는 사용자 또는 담당 역할의 명시적 결정으로만 수행한다.

## References

- Workflow: `workflows/feature-flow.md`, `workflows/hotfix-flow.md`
- Investment research: `standards/reference/investment-development.md`
- Backend phases: `standards/reference/backend-phase-flow.md`
- Release policy: `standards/reference/cicd-release-policy.md`
- MCP tools: `standards/reference/mcp-tools.md`
- Getting started (new users): `standards/reference/getting-started.md`
- Setup: `standards/reference/setup.md`
- Hosts·experience usage: `standards/reference/harness2-usage.md`
- Standards: `standards/*.md`

## Security Baseline

- Follow `standards/security-baseline.md`.
- Check OWASP Top 10 risks, hardcoded secrets, dependency risk, input validation, and unsafe shell commands.
- Never log PII or secrets.
- Mask suspected secrets in any report.

## Constraints

- Never read or output `.env`, `.pem`, `.key`, credential, or secret files.
- Never hardcode API keys, passwords, or tokens.
- Never edit, move or delete `.agent-projects.json`, `.agent-projects.lock`, `.active-project.migrated*`
  (the migration marker) or `.claude/settings*.json`, and never run
  `agent-platform-agent project-workspace|project-add|project-register|project-unregister|project-rebind|project-migrate|project-use`
  or any `project-*-set` (e.g. `project-publish-set`), or `scripts/setup.sh --roots|--target`, via Bash. They write
  `.agent-projects.json` (the MCP boundary, the default target or per-project settings):
  ask the user to run them (see `standards/security-baseline.md`).
- 추적되는 파일(문서·예시·주석·테스트)과 커밋 메시지에 실제 회사·프로젝트 이름, 사내 주소, 회사 메일을 쓰지 않는다.
  예시는 `service-a` 같은 일반 이름을 쓴다.
- Only assess files that actually exist.
- `mcp-server/` Python code is part of this project and may be reviewed when
  the requested scope is the platform itself.

## Maintenance

- 사용법·설정·사용자에게 보이는 동작이 바뀌면 `README.md` 를 갱신한다. 내부 리팩토링·테스트만의 변경은 제외.
  README 와 지침·표준 문서에는 현재의 사용법만 적고, 언제 무엇을 했는지(작업 기록)는 적지 않는다.
- 역할 모델은 `.agent-config.json` 의 `role_tiers`(역할→tier)와 `model_tiers`(tier→backend 모델)에서만 바꾼다.
  Copilot·Codex ID 최신 여부는 `python3 scripts/models_refresh.py` 로 확인한다.

## Host Notes

- Gemini CLI: `GEMINI.md` 가 이 파일을 가져오고 MCP 서버는 `.gemini/settings.json` 에서 읽는다. 플랫폼 명령은
  `.gemini/commands/*.toml` 이다. 세션 관측과 hook 은 지원하지 않는다.
- Copilot CLI: 이 파일과 workspace `.mcp.json` 을 직접 읽는다. 역할 adapter 는 `.github/agents/<role>.agent.md` 다.
  세션 관측은 지원하지 않는다. `.claude/settings.json` 의 `PreToolUse` guard 를 실행하며 편집 대상을 `path` 로 보낸다.

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

When the user types `/graphify`, use the installed graphify skill or instructions before doing anything else.

Rules:
- For codebase questions, first run `graphify query "<question>"` when graphify-out/graph.json exists. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- Dirty graphify-out/ files are expected after hooks or incremental updates; dirty graph files are not a reason to skip graphify. Only skip graphify if the task is about stale or incorrect graph output, or the user explicitly says not to use it.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).
