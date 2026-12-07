# Agent Platform — Shared Agent Guide

This file is the single source of shared rules for every CLI host (Claude
Code, Codex, Gemini CLI, Copilot CLI). `CLAUDE.md` and `GEMINI.md` import/point here and add
only their own CLI-specific notes; Codex and Copilot read this file directly, so their
own notes live in the `## … Notes` sections below.

## Project Overview

agent-platform은 Claude Code·Codex·Gemini CLI·Copilot CLI 실행 backend와 MCP 서버로 대상 백엔드 프로젝트의 기획→개발→리뷰→보안→QA→릴리스를 조율한다. 이 repo의 서버는 Python/FastMCP이고, Kotlin/Java Spring WebFlux 규칙은 생성·지원 대상 프로젝트에 적용된다. 패키지·레이어 구조는 각 target 의 `ARCHITECTURE.md` 가 정의한다(플랫폼은 `templates/ARCHITECTURE.md` 프리셋만 제공).

## Core Policy

- 실행 관측 상태는 플랫폼의 ignored `.local/state.db`에 저장한다. 작업 문서 경로와 별개이며 원문 프롬프트·소스·도구 출력은 기본 수집하지 않는다.

- 산출물은 항상 `{TARGET_PROJECT}/docs/<type>/<name>/` 에 저장한다. `<type>`은 작업
  종류에 따라 `features`(신규 기능), `fix`(버그 수정), `refactor`(리팩토링) 등으로
  구분한다 (브랜치 타입은 `standards/commit-convention.md` 참조).
- `TARGET_PROJECT` 는 `agent-platform/.agent-projects.json` 의 `default` 가 가리키는 등록 프로젝트 경로다
  (`agent-platform-agent project-list` 로 확인). 등록된 프로젝트 전체가 타겟 목록이다. 요청이 다른 프로젝트를
  가리키면 그 등록 ID·폴더명·경로를 `root` 로 명시해 쓴다. 이전 전 checkout 은 `.active-project` 첫 줄을 쓴다.
- `docs/<type>/<name>/...` 상대 경로는 항상 `TARGET_PROJECT` 기준이다.
- `agent-platform/docs/<type>/` 에 산출물을 쓰지 않는다.
- 예외: 플랫폼 자체 개선은 명시적 `root`/`--root`로 플랫폼 루트를 선택하고
  `agent-platform/docs/<type>/<name>/`에 저장한다. 기본 타겟(`default`)은 바꾸지 않는다.
  이 예외는 플랫폼 루트 자체에만 적용하며 외부 프로젝트는 workspace·등록 경로 허용 범위를 따른다.
- scaffold/list/gate/handoff의 root는 등록된 project_id도 받을 수 있다. 등록 정보는
  ignored `.agent-projects.json`에 보관하며 명시적 `root` 는 기본 타겟을 바꾸지 않는다.
  worktree는 요청한 실제 경로를 유지한다. 재연결·해제는 명시적인 project 명령으로 수행한다.
- 플랫폼 repo 루트의 `PROMPT/`, `docs/**` 는 Agent 산출물/로컬 작업 영역이다. 사용자가 명시한 경우만 읽고, 공통 reference는 `standards/reference/**`에 둔다.
- 산출물은 `templates/` front-matter를 따른다.
- 문서 산출물(md·Confluence·Notion 게시 포함)은 문어체 서술문이 아니라 개조식 보고서 형식으로 쓴다.
  항목은 명사형으로 끝낸다(예: "~함", "~필요", "~완료", "~예정"). 코드·명령·인용문·front-matter 는 예외다.
- 외부 CLI 원본 산출물은 `status: draft`; 담당 Subagent가 검수 후 `approved` 또는 `rejected` 로 승격한다.
- PR 생성, push, 배포 등 외부 변경 액션은 사용자 확인 후에만 수행한다.

## Always-On Rules

사용자가 agent-platform 을 언급하지 않아도 이 repo 에서 시작한 세션은 항상 적용한다. 코드 수정뿐 아니라
문서·다이어그램·분석·조사 요청에도 동일하다.

- `graphify-out/graph.json` 이 있으면 코드/문서를 읽기 전에 `graphify query|path|explain` 을 먼저 실행한다.
- 작업 시작 전 `standards/reference/role-skills.md` 와 사용 가능한 스킬(예: 다이어그램은 `drawio-skill`)을 확인하고,
  미사용 시 사유를 밝힌다.
- 산출물은 요청에 경로가 없어도 `{TARGET_PROJECT}/docs/<type>/<name>/` 에 `templates/` front-matter(`status: draft`)로 저장한다.
  임의 경로(`docs/flows/` 등)에 쓰지 않는다.
- 요청에 명시된 대상 경로가 등록 프로젝트 목록(`project-list`)에 없거나, 목록이 여러 개인데 요청에서 어느
  프로젝트인지 알 수 없으면 작업 전에 확인한다.
- 개발·수정 요청은 직접 고치지 않고 orchestrator 흐름(planner → backend → reviewer → security/dba → qa)으로 처리한다.
  scaffold 전에 `standards/agents/orchestrator.md` 의 Work-type Triage 로 유형·계약·risk 를 판단하고 사용자 확인을 받는다.

## CLI Defaults

- `backend`: Claude Code (기본); 사용자 요청 시 `[AI: codex]`로 전환 가능
- `reviewer`, `planner`, `security`, `qa`, `cicd`: 선택된 AI backend로 실행 가능하며, reviewer 산출물은 backend-neutral `REVIEW.md` 형식을 따른다
- Claude Code·Codex·Gemini CLI·Copilot CLI 각각으로 전체 흐름을 단독 수행할 수 있다. 호스트별 adapter(`.claude/agents/`, `GEMINI.md`, `.gemini/`, `.github/agents/`)는 `scripts/sync_hosts.py`(Claude는 `sync_claude_settings.py`)가 `standards/agents/*.md`에서 생성하며 직접 수정하지 않는다.
- 사용자 `[AI: claude|codex|gemini|copilot]` 태그가 있으면 그 지시가 우선한다.
- `.agent-config.json` 의 `preferred_cli` 는 사용자가 답할 수 없는 MCP wrapper fallback 용도다.

## Agents

역할 실행 전 `standards/reference/role-skills.md`를 읽고 해당 역할의 메인·보조
스킬을 작업 조건에 따라 선택·사용한다. 미설치/미노출 스킬은 대체 절차와 사유를
기록하고 사용했다고 주장하지 않는다. 스킬은 공통 정책·승인 범위·도구 권한을
변경하지 않으며 실제 사용은 기존 역할 산출물의 Skill Usage에 기록한다.

| Agent | 역할 | 산출물 |
|---|---|---|
| `orchestrator` | 라우팅·handoff·질문 — 대화 세션이 직접 수행. subagent 는 무인 전체 흐름 요청에만 | - |
| `investment` | 투자 근거·반대 근거, 전략·통계·백테스트, 노출·손실 시나리오·통제 검토와 별도 실행의 반대 검토 | `INVESTMENT-REPORT.md` |
| `planner` | 요구사항/작업계획·API | `PRD.md`, `TASK.md`, `API-SPEC.md`, API 변경 시 `openapi.yaml` |
| `backend` | 구현·테스트·문서화 | `API-SPEC.md`, `DECISIONS.md`, 코드 |
| `reviewer` | 구현 코드 리뷰 | `REVIEW.md` |
| `security` | 보안 감사 | `SECURITY-AUDIT.md` |
| `dba` | DB 스키마·인덱스·쿼리 복잡도 검토, 조회 1초 SLO 판정, `docs/db/DB-CATALOG.md` 관리 | `DB-REVIEW.md` (+ `DB-CATALOG.md` 갱신) |
| `qa` | 테스트 계획·검증 | `TEST-PLAN.md`, `bugs/BUG-*.md` |
| `cicd` | PR/릴리스/배포 준비 | `PR-BODY.md`, `RELEASE-NOTE.md`, `DEPLOY-CHECKLIST.md` |

## Commands

- `/init-project <name> <pkg> [opts]`
- `/new-feature <name>`
- `/gate-check <name>`
- `/handoff <next-agent> <feature>`
- `/retrospective <feature>`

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

## Experience Library

harness2의 경험 라이브러리를 따른다. 형식은 `templates/EXPERIENCE.md`.

- 역할 시작 시 `{TARGET_PROJECT}/docs/experience/<role>/INDEX.md`가 있으면 읽는다. INDEX에는
  approved 항목만 있으며 개별 draft/rejected 파일은 읽지 않는다.
- handoff 직전, 이번 작업에서 근거 파일이 실제로 있는 교훈 0~3개를 MCP `experience_add` 또는
  `agent-platform-agent experience add --root R --role ROLE --feature F`(stdin JSON)로 draft 기록한다.
  근거가 없으면 기록하지 않는 것이 정답이다. 추측·일반론·비밀값 금지.
- `experience approve|reject`는 사용자 또는 담당 역할의 명시적 결정으로만 수행한다. 자동 승인 없음.
- 여러 프로젝트에서 반복된 교훈은 사람이 검토해 `standards/agents/<role>.md`에 직접 반영한다(자동 승격 도구 없음).

## Artifact Promotion

### Optional Single Work Contract

작은 작업은 `feature_scaffold(..., contract="work-v1")` 또는
`new-feature <name> --contract work-v1`로 `WORK.md` 하나를 선택할 수 있다.
이 계약에서는 직접 세션이 목표·범위·위험·검증·결정·결과를 기록하며 별도 planner 호출은 필수가 아니다.
기존 PRD/TASK 계약은 기본값으로 유지한다. 역할 wrapper의 문서 생성은 아직 기존 계약이므로
WORK 작업에 `plan_run`/`backend_run` 등을 자동 호출하지 않는다.
위험은 low/high를 명시하고 high에는 사유와 완료 전 보안 검토를 남긴다.
리뷰 요청 시 REVIEW.md, 보안 검토 시 SECURITY-AUDIT.md를 별도로 작성한다.
dba 검토(DB-REVIEW.md)도 별도로 작성한다. qa·cicd 인계 gate 는 DB-REVIEW.md 를 항상 요구하며, 마이그레이션·쿼리 변경이 없으면 "해당 없음" 으로 작성·승인한다.
검증 명령의 성공과 문서 승인은 다르며, 구현 변경 후 이전 승인을 재사용하지 않는다.
자동 위험 교차 검사와 코드 상태별 승인 유효성 검사는 후속 구현이다.

When a CLI generates artifacts through MCP tools or a direct agent role, leave
raw CLI output as `status: draft`. A human or owning Agent reviews and
promotes the artifact to `approved` or `rejected`.

## Direct CLI Agent Execution

역할 지시 원본은 `standards/agents/<role>.md`다. 현재 세션에서 요청된 역할의 원본을 읽고
수행한다. `.claude/agents/`의 본문은 생성된 adapter이며 모델·도구 front-matter만 CLI 전용이다.
원본과 adapter 동기화는 `python3 scripts/sync_claude_settings.py --agents-only`,
본문 일치 검사는 같은 명령의 `--check`로 실행한다. 특정 플러그인이나 서브에이전트는 필수가 아니다.

When the user asks a CLI (Claude Code or Codex) to run an agent role
directly, execute the role in the current session using the artifact
contract below. Do not require MCP or `agent-platform-agent run ...` for
normal same-AI execution.

Use MCP only when the user explicitly asks to delegate to another AI
backend, or when a platform operation such as scaffold/gate/handoff should be
reused.

Role output contract:

| User intent | Required output |
|---|---|
| investment | `{TARGET_PROJECT}/docs/<type>/<name>/INVESTMENT-REPORT.md` |
| planner | `{TARGET_PROJECT}/docs/<type>/<name>/PRD.md`, `TASK.md`, `API-SPEC.md`, API 변경 시 `openapi.yaml` |
| backend | target project code, `API-SPEC.md`, `DECISIONS.md` |
| reviewer | `REVIEW.md` |
| security | `SECURITY-AUDIT.md` |
| dba | `DB-REVIEW.md` (마이그레이션·쿼리 변경 없으면 "해당 없음" 과 근거), 프로젝트 단위 `docs/db/DB-CATALOG.md` 갱신 |
| qa | `TEST-PLAN.md`, and test/BUG files when needed |
| cicd/release | `PR-BODY.md`, `RELEASE-NOTE.md`, `DEPLOY-CHECKLIST.md` |

Optional MCP delegation mapping:

| User intent | MCP tool |
|---|---|
| create/scaffold a feature | `feature_scaffold` |
| list/check feature artifacts | `feature_list_artifacts`, `feature_gate_check` |
| investment via CLI wrapper | `investment_run` with `cli="codex"`, `requirements`, `as_of`, optional `parts` |
| investment counter-review | `investment_run` with `parts=["challenge"]` in a fresh session, preferably another `cli` |
| planner via CLI wrapper | `plan_run` with `cli="codex"` |
| backend via CLI wrapper | `backend_run` with `cli="codex"` |
| reviewer via another backend | `review_run` with `cli="codex"` |
| security via CLI wrapper | `audit_run` with `cli="codex"` |
| qa via CLI wrapper | `qa_run` with `cli="codex"` |
| cicd/release via CLI wrapper | `release_run` with `cli="codex"` |

Examples of user phrasing that should trigger direct execution:

- "investment로 research/strategy-review 투자 전략 검토해줘. 기준일은 2026-09-23"
- "planner로 payment-cancel PRD/TASK 작성해줘"
- "backend agent로 payment-cancel 구현해줘"
- "reviewer로 payment-cancel 리뷰해줘"
- "dba로 payment-cancel 쿼리·스키마 검토해줘"
- "qa로 payment-cancel 테스트 계획 만들어줘"

Examples that should trigger MCP delegation:

- "backend는 codex wrapper로 실행해줘"
- "gate-check 돌려줘"

## Security Baseline

- Follow `standards/security-baseline.md`.
- Check OWASP Top 10 risks, hardcoded secrets, dependency risk, input
  validation, and unsafe shell commands.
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
- Only assess files that actually exist.
- Platform-root `PROMPT/` and ignored `docs/**` files are local work areas;
  read them only when the user explicitly names them.
- `mcp-server/` Python code is part of this project and may be reviewed when
  the requested scope is the platform itself.

## Maintenance

- 사용법·설정·사용자에게 보이는 동작이 바뀌면 `README.md`를 갱신한다. 내부 리팩토링·테스트만의
  변경은 제외. README 와 지침·표준 문서에는 현재의 사용법만 적고, 언제 무엇을 했는지(작업 기록)는 적지 않는다.
- 추적되는 파일(문서·예시·주석·테스트)에 실제 회사·프로젝트 이름, 사내 주소, 회사 메일을 쓰지 않는다. 예시는 `service-a` 같은 일반 이름을 쓴다.
- 역할 모델은 `.agent-config.json`의 `role_tiers`(역할→tier)와 `model_tiers`(tier→backend 모델)에서만 바꾼다.
  `scripts/sync_claude_settings.py`(SessionStart hook)가 `.claude/agents/*.md`, `scripts/sync_hosts.py`가
  `.github/agents/*.agent.md`의 `model:`에 주입한다. Copilot·Codex ID 최신 여부는 `python3 scripts/models_refresh.py`로 확인한다.
- 회고(`/retrospective`)와 worktree 격리는 필요할 때만 쓴다(반복 문제, 병렬·평가·격리). 어떤
  흐름에서도 강제하지 않는다.

## Codex Notes

Codex is an optional execution backend, used when the user asks for it, via
`[AI: codex]`, when the session runs in the Codex CLI, or as the `preferred_cli`
wrapper fallback in `.agent-config.json`. It is not tied to a specific Agent role.

## Gemini Notes

Gemini CLI loads `GEMINI.md`, which imports this file, and the platform MCP server
from `.gemini/settings.json`. Platform commands are `.gemini/commands/*.toml`
(e.g. `/handoff`). Native transcript observation and hooks are unsupported.

## Copilot Notes

Copilot CLI loads this file and the workspace `.mcp.json` directly. Role adapters
are `.github/agents/<role>.agent.md`. Native transcript observation is unsupported; wrapper
usage is reported as unavailable. Copilot CLI (seen on 1.0.107) runs the `.claude/settings.json`
`PreToolUse` guard and sends the edit target as `path`.

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

When the user types `/graphify`, use the installed graphify skill or instructions before doing anything else.

Rules:
- For codebase questions, first run `graphify query "<question>"` when graphify-out/graph.json exists. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- Dirty graphify-out/ files are expected after hooks or incremental updates; dirty graph files are not a reason to skip graphify. Only skip graphify if the task is about stale or incorrect graph output, or the user explicitly says not to use it.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).
