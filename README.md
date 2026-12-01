# Agent Platform

Claude Code / Codex / Gemini CLI / Copilot CLI 로 대상 백엔드 프로젝트의 **기획 → 구현 → 리뷰 → 보안 → QA → 릴리스**를 조율하는 팀 공통 워크플로우 플랫폼. Python/FastMCP MCP 서버 + standalone CLI(`agent-platform-agent`) + 공통 역할 지침(`standards/agents/`)으로 구성된다. Kotlin/Java Spring WebFlux 규칙은 이 플랫폼이 지원하는 **대상 프로젝트**에 적용되고, 구조 규칙은 target 마다 `ARCHITECTURE.md` 로 정의한다. 플랫폼 자체는 Python 이다.

목적은 **토큰 대비 효율**, **단계별 요청·검수 제어**, **회사 정책·도메인 적용**,
**책임자가 확인할 수 있는 검토 근거**다. [설계 기준과 후속 우선순위](standards/reference/platform-purpose.md)를 따른다.

> 처음 쓰는 사람은 [시작 가이드](standards/reference/getting-started.md)부터 본다 — 설치, 대상 프로젝트 지정, 첫 작업, 자주 겪는 문제.

| 항목 | 현재 |
|---|---|
| 테스트 | `uv --directory ./mcp-server run --locked --dev python -m pytest -q ../tests` → 1196 passed, 550 subtests passed (2026-12-02) |
| CI | GitHub Actions `Platform Tests` — `main` push·PR 에서 잠금 의존성으로 전체 테스트, 생성 파일 drift 검사, 빈 checkout 에서 `setup.sh` 실행 |
| 외부 CLI | Claude Code / Codex (공통 CLI·관측·평가), Gemini CLI / Copilot CLI (호스트·wrapper, 세션 관측 미지원) |
| MCP 툴 | 67개 (`standards/reference/mcp-tools.md`) |
| 상태 문서 | `docs/refactor/agent-platform-evolution/STATUS.md` (로컬, gitignore) |

## 빠른 가이드

상세는 §2(설치)·§4(작은 작업)·§5(큰 기능)를 본다. 여기서는 순서만 정리한다.

### 세팅

```bash
# 1. 도구 (한 번만)
brew install uv
npm install -g @anthropic-ai/claude-code && claude login
codex login                                   # Codex 도 쓸 때만

# 2. 설치 — workspace(--roots)와 작업할 프로젝트(--target) 지정. 둘 다 .agent-projects.json 에 기록된다
git clone <이 저장소> && cd agent-platform
./scripts/setup.sh --roots ~/Projects --target ~/Projects/my-service

# 3. 확인
claude mcp list                               # agent-platform: ✔ Connected
uv --directory ./mcp-server run agent-platform-agent doctor --root .

# 4. CLI 별칭 (권장)
alias apa='uv --directory /ABS/PATH/agent-platform/mcp-server run agent-platform-agent'
```

선택 사항:

- 대상 프로젝트 폴더에서 Claude 를 열어 쓰려면 MCP 를 user 스코프로 한 번 더 등록한다(§2 MCP 등록).
- 검증 프로필을 붙이려면 `apa project-register /abs/my-service --project-id my-service --verify-profile gradle` 로 등록한다.
- 타겟을 추가하려면 `apa project-add <경로|git URL> [--default]`, 기본 타겟을 바꾸려면 `apa project-use <id|폴더명>`, 프로젝트를 둘 상위 폴더를 늘리려면 `apa project-workspace add <dir>` 을 쓴다.
- 예전 설치(`.active-project`, `.env` 의 `AGENT_PLATFORM_ALLOWED_PROJECT_ROOTS`)는 `apa project-migrate --dry-run` 으로 확인하고 `apa project-migrate` 로 옮긴다(§2 이전).
- 토큰을 기능별로 보려면 수집을 켠다: `apa observe capture on --root "$PWD"`(등록 프로젝트도 쓰면 그 프로젝트도). 역할을 직접 수행할 때 세션이 기능 키로 `state start/end` 를 남기고, `apa observe usage --root "$PWD" --feature <type>/<name>` 로 본다(§9a).

### 어떤 흐름을 쓸까

| 구분 | 기준 | 계약 | 문서 |
|---|---|---|---|
| **간단한 기능** | 변경 범위가 작고 API·DB 영향이 적음, 한 번에 리뷰 가능 | `work-v1` | `WORK.md` 하나 (+ `REVIEW.md`, `DB-REVIEW.md` — DB 변경 없으면 "해당 없음", high 위험이면 `SECURITY-AUDIT.md`) |
| **큰 기능** | 신규 API·도메인, 여러 endpoint, DB 변경, 여러 PR 로 나뉨 | `full` (기본) | `PRD TASK API-SPEC DECISIONS REVIEW SECURITY-AUDIT DB-REVIEW TEST-PLAN` |
| 버그 수정 | `fix/<name>`, `hotfix/<name>` | `light` | `PRD` + `REVIEW` (+ qa·cicd 인계 전 `DB-REVIEW`; 장애 대응은 `workflows/hotfix-flow.md`) |

**자동 판단:** 이름·계약을 정하지 않고 "이거 만들어줘/고쳐줘" 라고 요청하면 세션이 위 기준(버그 = 재현 조건이 있는 기대와 다른 동작, 간단한 기능 = 신규 endpoint 0~1개·스키마 변경 없음 또는 컬럼 추가·PR 1개, 큰 기능 = 신규 API 여러 개·신규 도메인/테이블·외부 연동·PR 여러 개 중 하나)으로 유형과 계약을 판단해 근거 한 줄과 함께 보여 주고, **확인을 받은 뒤** scaffold 한다. 인증·권한·결제·개인정보 영역은 규모와 무관하게 `risk: high` 를 제안한다. `--contract` 나 `fix/` 같은 이름 접두를 직접 주면 그대로 따른다. work-v1 로 시작했는데 범위가 커지면 full 승격을 제안한다(규칙: `standards/agents/orchestrator.md` Work-type Triage).

**work-v1 우선:** 작은 작업(단일 기능, API·스키마 변경 없음 또는 경미)은 full 대신 work-v1 을 먼저 고른다. 문서가 `WORK.md` 하나라 읽는 양과 토큰이 적다. 큰 기능 기준에 닿으면 그때 full 로 올린다. 이 기준은 안내이며 gate 의 계약 판정은 바뀌지 않는다.

**소속 기능(SPEC):** 작업이 끝나면 그 기능의 현재 상태 문서 `docs/specs/<slug>/SPEC.md` 를 갱신한다. 작업 문서 front-matter `spec: <slug>` 가 연결이다. 연결은 planner(또는 work-v1 에서는 세션)가 제안하고 사람이 확정한다(§5a).

모든 문서는 `status: draft` 로 생성되고, 사람이나 담당 역할이 `approved`/`rejected` 로 승격한다. push·PR·배포는 사용자가 확인한 뒤에만 한다.

### 간단한 기능 (work-v1)

Claude Code 를 플랫폼 루트에서 열고 순서대로 요청한다.

```text
1. /new-feature features/login-rate-limit --contract work-v1
   → docs/features/login-rate-limit/WORK.md
2. WORK.md 의 목표·범위·위험(risk: low|high)·검증(AC) 을 채우고 status: approved
   세션이 `spec list` 로 소속 기능을 제안하면 확인 후 front-matter `spec: <slug>` 를 적는다(없으면 비워 둔다)
3. backend 역할로 features/login-rate-limit 를 WORK.md 기준으로 구현해줘
   → 코드·테스트, WORK.md 결정·결과 기록
4. /gate-check features/login-rate-limit            (검증: apa gate-check … --verify --risk-base origin/main)
5. reviewer 역할로 features/login-rate-limit 리뷰해줘   → REVIEW.md
   HIGH 가 있으면 rejected → backend 수정 → 재리뷰
6. (risk: high 일 때) security 역할로 검토해줘          → SECURITY-AUDIT.md
7. dba 역할로 DB 검토해줘                              → DB-REVIEW.md (변경 없으면 "해당 없음")
8. cicd 역할로 릴리스 준비해줘                          → PR-BODY.md 등, push/PR 은 확인 후
   spec: 이 있으면 SPEC 2~5절 갱신(status: draft), spec history-add(PR URL), spec index 를 같은 PR 에 넣는다
```

planner 를 따로 부르지 않는다. qa·cicd 인계 gate 는 `DB-REVIEW.md` 를 항상 요구한다(쿼리·마이그레이션 변경이 없으면 "해당 없음" 으로 승인).

### 큰 기능 (full)

```text
1. /new-feature payment-cancel                       → PRD.md, TASK.md 템플릿
2. planner 역할로 payment-cancel 기획해줘. 요구사항: …
   → PRD(검토 요청 표, 서비스 흐름은 PRD §6)·TASK·API-SPEC, API 변경 시 openapi.yaml
   → PRD front-matter `spec:` 과 "소속 기능" 검토 요청 행(신규 기능이면 `spec new` 제안 행)
3. 사람 검토: PRD 의 `## 검토 요청` 결정 열을 모두 [x] 로 채우고 approved
   (소속 기능이 신규면 확정 후 `apa spec new <slug> --title "…"`)
   (보기 편한 화면: feature_render_view → REVIEW-VIEW.html)
4. /handoff backend payment-cancel
5. backend 역할로 payment-cancel 구현해줘
   → phase 순서(공통 → 도메인 → endpoint별 기능 세트), PR 당 로직 500라인 이하
6. /handoff reviewer payment-cancel 후 reviewer · security · dba 검토 (병렬)
   → REVIEW / SECURITY-AUDIT / DB-REVIEW, HIGH·Critical 이 0 이어야 통과
7. qa 역할로 payment-cancel 검증해줘                  → TEST-PLAN, 필요 시 BUG-*
8. cicd 역할로 payment-cancel 릴리스 준비해줘          → PR-BODY, RELEASE-NOTE, DEPLOY-CHECKLIST
   → SPEC 2~5절 갱신(status: draft), PR 생성 후 spec history-add --pr <URL>, spec index (같은 PR)
9. PR 리뷰에서 SPEC approved → 머지 후 게시 대상이 있으면 publish --spec 제안(실행은 확인 후, §5a)
10. 끝난 작업은 apa feature-archive features/payment-cancel 로 보관(이후 역할이 읽지 않는다)
```

- 각 단계 사이의 `/handoff <다음 역할> <feature>` 가 gate 를 검사한다. 통과 조건은 `workflows/feature-flow.md` 의 Gates 표에 있다.
- 반려되면 backend 가 고치고 같은 역할이 다시 검토한다. 3회 이상 반복되면 사람이 개입한다.
- 처음부터 끝까지 맡기려면 "planner 부터 cicd 까지 끝까지 자동으로 진행해줘" 처럼 요청한다. 이때만 orchestrator subagent 가 뜬다.
- 다른 AI 에 역할을 맡기려면 `[AI: codex]` 태그를 붙이거나 `apa run <role> … --ai codex` 를 쓴다.
- 문서 게시(Confluence/Notion)는 프로젝트별로 선택한다(§5).
- 각 역할은 지침의 `# Read Scope` 표대로 SPEC·이번 작업 문서·diff·필수 입력만 먼저 읽고, 근거가 있을 때만 넓힌다(§5a).

### 단계별 역할이 하는 일

모든 역할은 시작할 때 target 의 `ARCHITECTURE.md` 를 먼저 읽고, 지침의 `# Read Scope` 표(최소: SPEC·이번 작업 문서·diff·역할 필수 입력, 근거가 있을 때만 확장, 보관 작업 폴더 제외)를 따른다. 그래프(`graphify-out/graph.json`)가 있으면 그것으로 범위를 좁힌 뒤 해당 파일만 연다. 산출물은 `draft` 로 남기고 스스로 승인하지 않는다. 역할 지침 원본은 `standards/agents/<role>.md` 다.

| 단계 | 하는 일 | 산출물 | 넘어가는 조건 |
|---|---|---|---|
| **planner** (기획) | 요구사항을 업무 규칙(BR)·수락 기준(AC)·서비스 흐름·API 계약으로 바꾼다. 불명확한 점은 질문(Q-n)이나 가정으로 남긴다. 구현 전에 API 명세를 먼저 쓰고(`standards/api-contract.md`), 기능별 PR 계획을 Phase 1 공통 → Phase 2 도메인 → endpoint별 세트 순서로 세운다. 성공·실패·경계 케이스의 검증 방법도 정한다 | `PRD.md`(맨 앞 `## 검토 요청` 표, front-matter `spec:` 소속 기능 제안), `TASK.md`, `API-SPEC.md`, API 변경 시 `openapi.yaml`, `REVIEW-VIEW.html` | 사람이 검토 요청 결정을 모두 `[x]` 로 채우고 `approved` |
| **backend** (구현) | 승인된 PRD/TASK(또는 WORK)대로 기능 단위로 구현한다. endpoint마다 repository → service → router와 테스트를 한 세트로 끝낸다. 실패 재현 테스트와 정상·실패·경계 테스트를 쓰고 실제로 실행한다. API 변경은 실제 HTTP 직렬화까지 검증하고, PR 당 순수 로직은 500라인 이하로 나눈다. **커밋·push 는 하지 않는다** | 코드·테스트, `API-SPEC.md` 갱신, `DECISIONS.md`(결정 근거·잔여 위험) | TASK phase 완료, 실제 lint/test 통과, 문서 `approved` |
| **reviewer** (코드 리뷰) | diff와 실제 실행 증거로 버그·회귀·누락 테스트·유지보수 위험을 본다(테스트 파일이 있다는 것만으로는 통과가 아니다). 근거는 파일:라인과 HIGH/MEDIUM/LOW로 남긴다. 구조는 `ARCHITECTURE.md` 기준으로 보고, DB 변경은 "DB-REVIEW 대상" 표시만 한다 | `REVIEW.md`(맨 앞 `## 검토 요청` 표) | HIGH 0, `approved`. HIGH 가 있으면 `rejected` → backend 재작업 |
| **security** (보안 감사) | 인증·인가, 입력 검증, 데이터 경계, 시크릿, 의존성, PII 로그를 독립적으로 점검한다(`standards/security-baseline.md`). Critical~Info마다 근거·재현 조건·조치를 적고, 의심 시크릿은 마스킹한다 | `SECURITY-AUDIT.md` | Critical/High 0, `approved` |
| **dba** (DB 검토) | 마이그레이션과 신규·변경 쿼리의 호출 횟수(N+1)·인덱스 경로·시간 복잡도를 판정한다. 실측은 Testcontainers/staging 에서 `EXPLAIN ANALYZE`(운영 DB 접속 금지)로 하고, 3년 규모 기준 **조회 1초 SLO** 를 판정한다. 코드는 고치지 않고 수정 방향만 적는다 | `DB-REVIEW.md`(DB 변경이 없으면 "해당 없음"), `docs/db/DB-CATALOG.md` 갱신 | HIGH 0, `approved` |
| **qa** (검증) | AC와 흐름 분기를 정상·실패·경계·동시성·멱등성·권한 시나리오로 연결한다. 격리 환경에서 단위·실제 DB 통합·실행 중인 서버 대상 API 테스트를 돌린다. 결과는 passed/failed/blocked/not_run 으로 구분해 기록한다(환경이 없어 못 돌린 테스트는 passed 가 아니다) | `TEST-PLAN.md`, 테스트 코드, 결함은 `bugs/BUG-*.md` | P0/P1 0, `approved` |
| **cicd** (릴리스) | gate·승인·미해결 이슈를 확인한다. breaking change, 마이그레이션, 롤백, 모니터링, 시크릿 노출을 검토하고 PR·릴리스 문서를 쓴다. 로컬 테스트와 원격 CI 결과를 구분한다. commit/push/PR/배포는 **사용자가 승인한 범위만** 한다 | `PR-BODY.md`, `RELEASE-NOTE.md`, `DEPLOY-CHECKLIST.md`, SPEC 2~5절·6절 이력·INDEX 갱신, (승인 시) PR | CI 통과, PR 생성, 롤백·체크리스트 준비, 머지 후 게시 제안 |

work-v1 작업은 planner 를 생략한다. 위 역할의 결과는 `WORK.md`(결정·결과·AC별 검증)에 모으고, 리뷰·보안·DB 검토만 별도 문서로 남긴다. hotfix 는 backend(재현 테스트 → 최소 수정) → qa(재현·회귀) → cicd → postmortem 순서다.

## 1. 구성

```text
agent-platform/
├── AGENTS.md                  # 공통 정책 단일 소스 (Codex 자동 로드, Claude 는 CLAUDE.md 가 import)
├── CLAUDE.md                  # Claude 전용 메모 + @AGENTS.md
├── GEMINI.md                  # Gemini 지시문 (@AGENTS.md)
├── .env.example               # 개인 설정 키 목록. 복사해서 .env (gitignore) 로 쓴다
├── .agent-config.json         # 팀 공통: CLI·모델·검증 프로필·위험 규칙·관측 설정 (§13)
├── .mcp.json                  # MCP 등록 원본 (agent-platform, whodb read-only — dba 실측용). Claude·Copilot 이 직접 읽는다
├── .claude/agents/            # Claude subagent adapter (본문은 standards/agents/ 에서 생성)
├── .claude/commands/          # /init-project /new-feature /gate-check /handoff /retrospective /doctor /efficiency /feedback /improve
├── .claude/settings.json      # hook (§12)
├── .gemini/ .github/agents/   # Gemini·Copilot adapter (scripts/sync_hosts.py 가 생성)
├── .codex/hooks.json          # Codex graphify·Stop hook (로컬 생성물, gitignore. sync 가 없으면 만든다)
├── .claude/skills/ .agents/skills/   # 설치된 스킬 (생성물, gitignore. graphify 만 추적)
├── standards/agents/          # 역할 지침 원본 8개 (orchestrator planner backend reviewer security dba qa cicd) + 투자 3개
├── standards/*.md             # 대상 프로젝트 코딩·API·테스트·보안·커밋 표준
├── standards/reference/       # 운영 레퍼런스 (mcp-tools, evidence-gates, run-recovery, skill-management …)
├── templates/                 # 산출물 템플릿 (PRD TASK WORK API-SPEC FLOW DECISIONS REVIEW …)
├── workflows/                 # feature-flow, hotfix-flow
├── mcp-server/                # FastMCP 서버 + CLI (uv, uv.lock 추적)
├── scripts/                   # setup.sh, sync_claude_settings, sync_hosts, render_feature_view, docs_stats, pr_logic_size, hooks/, otel/
├── evals/                     # 고정 평가 과제 + 자동 실행·판정·요약
├── skills/                    # 관리형 스킬 패키지 원본 (packages/ + registry.json)
├── .agent-projects.json       # 프로젝트 설정 하나: 타겟·기본 타겟·workspace (gitignore)
└── .local/state.db            # 실행 기록 SQLite (gitignore)
```

## 2. 설치와 설정

### 빠른 시작 (clone 직후)

```bash
git clone <이 저장소> && cd agent-platform
./scripts/setup.sh --roots ~/Projects --target ~/Projects/my-service
#   --roots   workspace: 프로젝트를 둘 상위 폴더(':' 로 여러 개). project-workspace add 로 기록
#   --target  작업할 프로젝트: 로컬 경로 또는 git URL(첫 workspace 에 clone). project-add 로 등록.
#             여러 번 줄 수 있고 첫 번째가 기본
```

옵션 없이 `./scripts/setup.sh` 만 돌린 뒤 `apa project-workspace add`·`apa project-add` 로 나중에 지정해도 된다. 하는 일: 도구 확인 → `.env`(비밀값만) → 의존성 → 호스트 설정 → 스킬 생성 → workspace·대상 프로젝트 등록 → 예전 설정 이전(`project-migrate`) → Claude 권한 생성 → 진단. 다시 실행해도 안전하다. 설치 전에 Claude Code 를 열면 SessionStart hook 이 `setup.sh` 실행을 안내한다.

`setup.sh` 는 `.env`·로컬 설정·이미 있는 스킬 디렉터리를 덮어쓰지 않는다. 끝나면 남은 일(Codex MCP 등록, 대상 프로젝트 지정)을 출력한다. 아래는 각 단계의 상세다.

**업데이트 후 (state.db v8)** — pull 한 뒤 MCP 서버와 `observe serve`, 열려 있던 Claude·Codex 세션을 다시 시작한다. 예전 코드로 돌고 있는 프로세스는 v8 DB 에 기록하지 못한다. 되돌리는 방법은 §9 의 "업그레이드·되돌리기" 를 본다.
자세한 내용은 §9 에 있다.

| 파일 | 공유 | 내용 |
|---|---|---|
| `.env` | 개인 (gitignore) | 비밀값만: Confluence·Apidog·Notion 토큰. 키 목록은 `.env.example` |
| `.agent-config.json` | 팀 (git) | CLI·모델·검증 프로필·위험 경로 정책 (§13) |
| `.agent-projects.json` | 개인 (gitignore) | 프로젝트 설정 전부: 타겟 목록·기본 타겟·workspace (아래 스키마) |
| `.agent-projects.lock` | 자동 (gitignore) | 레지스트리 동시 쓰기용 잠금 파일. 직접 만들거나 고치지 않는다 |
| `.claude/skills`, `.agents/skills` | 생성물 (gitignore) | `skills/packages` 에서 `setup.sh` 가 생성. graphify 만 예외로 추적 |

### 요구사항

```bash
brew install uv                         # uv: MCP/CLI 런타임
npm install -g @anthropic-ai/claude-code && claude login
codex login                             # Codex 를 쓸 때
```

### MCP 등록

- **Claude Code**: 플랫폼 루트에서 실행하면 `.mcp.json`(프로젝트 스코프)이 자동 적용된다. **대상 프로젝트 디렉터리에서** Claude 를 열어 쓰려면 user 스코프에 절대경로로 한 번 더 등록한다.
  ```bash
  claude mcp add agent-platform -s user -- uv --directory /ABS/PATH/agent-platform/mcp-server run agent-platform-mcp
  claude mcp list   # agent-platform: ✔ Connected
  ```
  두 스코프에 모두 있으면 Claude 가 "multiple scopes" 경고를 내지만 동작에는 문제 없다.
- **Codex**: user 레벨에 **절대경로**로 등록한다. 상대경로(`./mcp-server`)는 플랫폼 루트 밖에서 실패한다.
  ```bash
  codex mcp add agent-platform -- uv --directory /ABS/PATH/agent-platform/mcp-server run agent-platform-mcp
  codex mcp list    # Status 가 enabled 인지 확인 (disabled 면 ~/.codex/config.toml 의 enabled = true)
  ```

### 프로젝트 설정 파일 (`.agent-projects.json`)

프로젝트 관련 설정은 플랫폼 루트의 `.agent-projects.json` **한 파일**에 있다(gitignore, 로컬 전용, macOS/Linux 쓰기). `setup.sh`(`--roots`/`--target`/이전 단계) 또는 `project-add`·`project-workspace add`·`project-register` 가 처음 쓸 때 자동으로 만든다. 직접 편집하지 말고 CLI 를 쓴다. 옆의 `.agent-projects.lock` 은 동시 쓰기를 막는 자동 잠금 파일이다.

```json
{
  "version": 2,
  "default": "my-service",
  "workspaces": ["/Users/me/Projects"],
  "projects": {
    "my-service": {"path": "/Users/me/Projects/my-service", "git_common_dir": "...", "verify_profile_id": "gradle",
                   "registered_at": "2026-11-22T00:00:00+00:00", "skills": {}, "publish": {"target": "none"}}
  }
}
```

| 키 | 뜻 |
|---|---|
| `workspaces` | 프로젝트를 둘 상위 폴더. clone·`project_init` 위치이자 MCP 가 등록할 수 있는 범위 |
| `projects` | 등록한 타겟. 모두 타겟 목록이며 `--root <ID 또는 폴더명>` 으로 고른다 |
| `default` | 기본 타겟 ID. `root` 를 생략하면 쓰인다 |

`.env` 에는 연동 토큰 같은 비밀값만 둔다. 예전 이름 `.agent-platform.env`(`.env.local`)는 경고와 함께 아직 읽지만, 값을 `.env` 로 합친 뒤 그 파일은 삭제한다.

### 쓰기 허용 범위 (workspaces)

MCP/CLI 가 읽고 쓰는 경로는 **플랫폼 루트 자신(하위 제외) ∪ workspace 하위 ∪ 등록한 프로젝트 경로 하위**다. 그 밖은 거부하고, 심링크는 실제 경로로 풀어 판정한다.

- workspace 추가·삭제와 workspace 밖 경로 등록은 **사람이 CLI 로만** 한다(`project-workspace`, `project-add`, `project-register`). MCP 도구는 workspace 를 바꾸지 못하고, `project_register`·`project_rebind`·`project_init` 은 workspace 안의 경로만 받는다. `project_use` 는 등록된 프로젝트만 고른다. clone 도 CLI 전용이다.
- workspace 를 지워도 그 아래 등록된 프로젝트는 등록이 남아 있는 동안 계속 허용된다. 막으려면 `project-unregister` 한다(`project-workspace remove` 결과에 남은 ID 가 나온다).

```bash
apa project-workspace add ~/Projects        # 첫 추가 때 남아 있던 env 값도 함께 옮긴다
apa project-workspace list
apa project-workspace remove ~/Old   # 마지막 하나를 지울 때는 --allow-empty
```

`python3 scripts/sync_claude_settings.py`(`setup.sh` 가 실행)가 workspace 와 workspace 밖 등록 경로를 `.claude/settings.local.json` 권한으로 만든다. workspace 나 등록을 바꾸면 다시 실행한다. 예전에 생성한 항목(디렉터리 + Read/Write/Edit 3종) 가운데 지금 범위에 없는 것은 지우고, 직접 넣은 항목은 둔다. `/`, 플랫폼 checkout, 그 상위·하위는 권한으로 만들지 않는다. `.agent-projects.json`·`.agent-projects.lock`·`.env`·`.agent-platform.env`·`.env.local`·`.claude/settings*.json`, `otel_collector` 가 그대로 실행하는 `scripts/otel/docker-compose.yml`·`scripts/otel/otel-collector-config.yaml` 에는 `Edit(...)` deny 규칙(절대경로)을 넣는다. Claude Code 는 파일 수정 도구 전체를 `Edit(...)` 규칙으로 매칭하므로 `Write(...)` deny 는 만들지 않는다. 템플릿 `.env.example` 은 막지 않는다. 예전 sync 가 만든 `.env*` 규칙과 보호 파일의 `Write(...)` deny 규칙은 지운다. 레지스트리가 깨져 있으면 env 로 돌아가지 않고 오류로 끝난다. SessionStart hook 은 환경 파일을 읽지 않고 `--agents-only` 로 (1) `.agent-config.json` `role_tiers`×`model_tiers`(역할별 핀은 wrapper 와 같은 순서로 우선, §13)를 `.claude/agents/*.md` 의 `model:` 로, (2) `standards/agents/*.md` 본문을 `.claude/agents/*.md` 로 동기화한다. 드리프트 검사만: `--check`(역할 본문·hook·`model:` 줄을 비교하고, 정의되지 않은 tier 는 오류).

`AGENT_PLATFORM_ALLOWED_PROJECT_ROOTS`(env)는 deprecated 다. 이전한 적 없는 레지스트리에 workspace 가 하나도 없을 때만 fallback 으로 쓰고(CI·테스트, 경고 1회), 이때는 예전 규칙대로 그 루트만 허용한다(등록 경로가 범위를 넓히지 않는다). `project-migrate`·`project-workspace add` 는 레지스트리에 `"env_fallback": false` 를 남겨 이후 env 를 영구히 무시한다. workspace 가 있거나 이 표시가 있는데 env 가 남아 있으면 무시하고 경고한다. 플랫폼 checkout 의 하위는 workspace 구성과 상관없이 MCP 경로로 쓸 수 없고, checkout 자신·상위·하위는 workspace 나 프로젝트로 추가할 수 없다.

### 대상 프로젝트 선택

`root` 는 **등록 ID → 등록 경로의 폴더명 → 허용 범위 안 절대경로** 순으로 해석한다. 생략하면 `default` 를 쓴다.

| 방법 | 언제 |
|---|---|
| 생략 | 기본 타겟(`default`). `project-use`·`project-add --default`·`project_init` 이 바꾼다 |
| `--root <project_id>` | 등록한 ID. worktree 는 같은 ID 를 공유하고 요청한 경로에서 실행된다 |
| `--root <폴더명>` | 등록 경로의 폴더 이름. 예: `--root service-backup`. 같은 이름이 둘이면 ID 나 경로를 쓴다 |
| `--root /abs/path` 또는 MCP `root="/abs/path"` | 요청마다 명시. 기본 타겟은 바뀌지 않는다 |
| `--root "$PWD"` (플랫폼 루트) | 플랫폼 자체를 개선할 때 |

대상은 항상 **로컬 checkout** 이다(역할이 코드를 고치고 테스트를 돌린다). 원격 저장소만 있으면 `project-add <git URL>` 이 첫 workspace(또는 `--into`) 안에 clone 하고 등록한다.

```bash
apa project-add /abs/service                       # 등록(ID=폴더명, 충돌 시 -2). 기본 타겟이 없으면 기본이 된다
apa project-add https://github.com/org/svc.git     # 첫 workspace 에 clone 후 등록. --into <dir>, --default, --project-id
apa project-register /abs/service --project-id service-a --verify-profile gradle   # 검증 프로필을 붙여 등록
apa project-list                                   # default·workspaces·projects
apa project-use service-a                          # 기본 타겟 전환: 등록 ID·폴더명·경로 (등록된 것만)
apa project-rebind service-a /abs/moved-service
apa project-unregister service-a                   # 메타데이터만 삭제 (기본 타겟이면 default 도 비운다)
```

**프로젝트 여러 개 쓰기**: 상위 폴더를 `project-workspace add` → 각 프로젝트를 `project-add` → 명령에 `--root <ID|폴더명>` 으로 고르거나 `project-use` 로 기본 타겟을 바꾼다. 등록하면 gate/handoff 의 **기본 검증 프로필**, 스킬 활성화(§10), 체크포인트(§9)도 쓸 수 있다.

### 예전 설정에서 이전 (`project-migrate`)

예전에는 `.env` 의 `AGENT_PLATFORM_ALLOWED_PROJECT_ROOTS`, `.active-project`, `.agent-projects.json` 세 곳에 나뉘어 있었다. 이전 전에도 기존 동작은 유지되고 경고가 한 번 나온다.

```bash
apa project-migrate --dry-run   # 무엇이 바뀌는지만 출력
apa project-migrate             # setup.sh 도 마지막에 실행한다. 다시 실행해도 변화 없음
```

- env 값(이미 로드된 프로세스 환경)을 `workspaces` 로 옮긴다. `.env` 파일은 읽거나 고치지 않으니 출력의 안내대로 그 줄을 직접 지운다.
- `.active-project` 의 각 줄을 등록한다. 이미 등록된 경로는 기존 ID 를 쓰고, 새 경로는 폴더명 ID(충돌 시 `-2`)로 등록한다. 첫 줄이 `default` 가 된다. 없는 경로·플랫폼 자신·workspace 밖 경로는 건너뛴다(목록에 적은 것만으로 범위가 넓어지지 않는다).
- `.active-project` 는 `.active-project.migrated` 로 이름을 바꾼다. 이 파일은 이전했다는 표시다. 남아 있으면 `.agent-projects.json` 이 지워져도 env 로 돌아가지 않는다. 그러니 지우지 않는다.
- 백업과 되돌리기: 이전하기 전에 `cp -p .agent-projects.json .agent-projects.json.v1.bak` 로 레지스트리를 복사해 둔다. 이전한 v2 파일(`version: 2`)은 이전 전 버전의 checkout 이 읽지 못한다. 예전 코드로 돌아가려면 백업을 `.agent-projects.json` 으로 되돌리고 `.active-project.migrated` 를 `.active-project` 로 되돌린다.

> 아래 CLI 예시는 모두 플랫폼 루트에서 `uv --directory ./mcp-server run agent-platform-agent …` 뒤에 붙인다. 별칭을 권장한다: `alias apa='uv --directory /ABS/PATH/agent-platform/mcp-server run agent-platform-agent'`

## 3. 핵심 개념

**작업 계약(track)** — 게이트가 요구하는 문서 집합.

| track | 언제 | 문서 | 인계 전 승인 |
|---|---|---|---|
| `work` | 작은 작업. `WORK.md` 가 있으면 자동 | `WORK.md` 하나 (목표·범위·위험·검증·결정·결과) + `REVIEW.md` + `DB-REVIEW.md`(qa·cicd 인계 전), high 면 `SECURITY-AUDIT.md` | WORK 1회 |
| `light` | `fix/`, `hotfix/` 이름 | `PRD.md` + `REVIEW.md` (+ qa·cicd 인계 전 `DB-REVIEW.md`) | PRD |
| `full` | 그 외 (`features/`, `refactor/` …) | `PRD TASK API-SPEC DECISIONS REVIEW SECURITY-AUDIT DB-REVIEW TEST-PLAN` (+ `openapi.yaml`) | 단계별 |

**게이트 결과** — `gate-check` / `feature_gate_check` 는 네 상태를 따로 보고하고 `passed` 로 종합한다.

| 키 | 의미 |
|---|---|
| `artifact_status` | 문서 front-matter·필수 섹션·링크 형식 |
| `verification_status` | 검증 프로필 실행 결과 `passed / failed / not_run / error`. 요청했는데 못 돌리면 실패 |
| `policy_status` | 검증 정의(프로필+검증기 코드)가 검토된 것과 같은지 `unchanged / changed / unreviewed`. 보고용, `gate.policy_enforced` 로 강제 |
| `risk` | 선언 `risk` 와 실제 변경 경로 대조 `ok / conflict / undeclared / unverified / invalid` (§8) |
| `structure` | target 루트 `ARCHITECTURE.md` 존재 `present / missing`. backend·reviewer·security·dba·qa 인계 선행조건 (§10c) |
| `evidence` (`--evidence`) | AC 별 검증 증거가 현재 코드와 연결돼 있는지 `complete / stale / incomplete` (§8) |
| `files[].kind` | `markdown`(front-matter 검사) / `drawio`(구조 검사, 승인 상태 없음) |

**인계 목적(purpose)** — `handoff` / `handoff_validate`.

| purpose | 기본 적용 | 요구 | 검증 프로필 실행 |
|---|---|---|---|
| `plan_review` | planner → reviewer/security | 계획 문서 형식 유효, rejected 아님 | 안 함 |
| `implementation_complete` | 그 외 모든 인계 (planner→backend, →dba 포함) | 소스 산출물 `approved` + 다음 역할 선행 문서 | reviewer/security/qa/cicd 대상일 때 **실행** (프로필 없으면 실패) |
| `rework` | reviewer/security/qa → backend | 반려 문서가 `rejected` | 안 함 |

**역할 지침** — 원본은 `standards/agents/<role>.md`. 같은 AI 로 역할을 수행할 땐 현재 세션이 원본을 읽고 그대로 한다(플러그인·MCP 불필요). 다른 AI 에게 맡길 때만 `run …`/`*_run` wrapper 를 쓴다. wrapper 도 같은 원본을 프롬프트에 넣고 `prompt_sources` 로 출처를 돌려준다.

**승격은 사람이** — 모든 산출물은 `status: draft` 로 생성된다. `approved`/`rejected` 는 담당 검토자가 front-matter 를 고쳐 승격한다. 테스트 통과·CLI 정상 종료·커밋은 승인이 아니다.

## 4. 사용 흐름 A — 작은 작업 (work 계약)

```bash
apa new-feature fix/token-expiry --contract work-v1 --root service-a
#  → docs/fix/token-expiry/WORK.md 생성 (risk: undecided → 판단 전엔 gate 실패)
```

1. `WORK.md` 의 1 목표 · 2 범위 · 3 위험(`risk: low|high`, high 면 `risk_reason`) · 4 검증(AC 표) 을 채우고 `status: approved`.
2. 인계 확인: `apa handoff planner backend fix/token-expiry --root service-a` (implementation_complete — WORK.md `approved` 확인, 검증 프로필은 실행 안 함).
3. 구현 — 현재 세션에 지시:
   ```text
   backend 역할로 fix/token-expiry 를 WORK.md 기준으로 구현해줘. root 는 service-a.
   ```
   구현 후 WORK.md 5 결정 · 6 결과 를 채운다.
4. 검증·인계:
   ```bash
   apa gate-check fix/token-expiry --root service-a --verify --risk-base origin/main
   apa handoff backend reviewer fix/token-expiry --root service-a --risk-base origin/main
   ```
   `--verify-profile` 을 생략하면 등록 프로젝트의 기본 프로필을 쓴다. `risk: high` 면 QA/릴리스 인계 전에 `SECURITY-AUDIT.md` 승인이 필요하다.
5. 리뷰 — 현재 세션에 `reviewer 역할로 fix/token-expiry 리뷰해줘. root 는 service-a.` → `REVIEW.md`. HIGH 가 있으면 `status: rejected` 로 두고 `apa handoff reviewer backend fix/token-expiry --root service-a` (rework).
6. 릴리스 준비 — `cicd 역할로 fix/token-expiry 릴리스 준비해줘.` → `PR-BODY.md` 등. push/PR 은 §9 의 외부 액션 절차를 따른다.

work 계약에서는 planner 를 별도로 호출하지 않고 `plan_run`/`backend_run` 이 자동 호출되지 않는다.

## 5. 사용 흐름 B — 큰 기능 (PRD/TASK 계약)

```bash
apa new-feature payment-cancel --root service-a      # PRD.md, TASK.md
```

기획 — 현재 세션에:

```text
planner 역할로 payment-cancel 기획해줘. root 는 service-a.
요구사항: 결제 후 24시간 이내 전액 취소, 중복 취소는 기존 결과 반환.
```

| 산출물 | 내용 |
|---|---|
| `PRD.md` / `TASK.md` | 요구사항·BR·AC / phase 별 작업·검증. PRD 는 **`## 검토 요청` 표**(사용자 승인 A-n·질문 Q-n + planner 제안 + 결정 체크박스)로 시작하고, 결정 열이 모두 `[x]` 가 되기 전에는 gate 가 `approved` 를 막는다. TASK 는 backend 실행 문서라 사람은 상단 Phase 요약 표만 본다 |
| `REVIEW-VIEW.html` | **사람 검토 화면**(파생물, git 제외). `python3 scripts/render_feature_view.py --root <root> --feature <type>/<name>` 또는 MCP `feature_render_view` 가 PRD·API-SPEC(·기존 FLOW.drawio)에서 생성: 검토 요청 → 서비스 흐름(FLOW.drawio 가 있을 때만, 없으면 생략. 좌표·색을 그대로 인라인 SVG 로 그림: 범례·확대축소·노드 클릭 설명, 외부 스크립트 없음; 글로 읽는 단계 목록 포함) → API 요약·상태 전이·에러 | 업무 규칙·수락 기준 표 → 개요·범위 → 전체 문서 접힘. BR-n·AC-n·D-n 코드는 모두 정의 행으로 링크되고 노드·단계에는 전문이 풀려 나온다. 대상 `.gitignore` 에 `docs/**/REVIEW-VIEW.html` 을 추가한다 |
| `API-SPEC.md` | 메서드·경로·operationId·권한·요청/응답·오류·멱등성. API 변경이 없으면 "해당 없음" 사유 |
| `openapi.yaml` | API 변경 시 OpenAPI 3.1 계약 (front-matter 없는 기계 판독 파일) |
| `DB-REVIEW.md` | dba 역할. 신규·변경 쿼리마다 시간 복잡도·인덱스 경로·실측(EXPLAIN ANALYZE)·**조회 1초 SLO** 판정, 스키마·보존 정책 검토. 규모 가정은 프로젝트 단위 `docs/db/DB-CATALOG.md` 에서 가져오고 feature 마다 갱신. 마이그레이션·쿼리 변경이 없으면 "해당 없음" 한 줄. qa·cicd 인계 gate 가 요구 |
| `FLOW.drawio` | **기획 시 작성하지 않는다**(선택 사항). 이미 있는 파일은 게이트가 구조만 검사하며 backend 인계 필수 조건이 아니다. 흐름은 PRD §6 에 텍스트·mermaid 로 적는다 |

API 선작성은 [API 계약 정책](standards/api-contract.md)을 따른다. 사내 응답 계약·BE 직렬화·Apidog 규약을 반영해 단건 직접 응답, 목록 봉투, null/배열/boolean, named schema, 권한 확장을 명시한다. 날짜 형식 등 원문 간 차이와 기존 API 전환 예외도 정책에 기록한다. 실제 HTTP 및 Apidog 왕복 검증은 별도 실행 증거가 필요하며, 정책 적용만으로 자동 통과하지 않는다.

서비스 흐름은 PRD §6 에 텍스트·mermaid 로 적는다. 이미 있는 FLOW.drawio 는 drawio-skill(관리형 스킬, §10)로 수정·검사·변환하고, 그림을 새로 그리는 것은 사용자가 요청할 때만 한다(API 서비스 흐름 페이지는 아래 `api-flow-page`). draw.io 앱은 쓰지 않는다 — XML 작성·`validate.py` 검사·`build --from graph` 배치까지 앱 없이 되고, 보기는 diagrams.net 웹/VS Code 확장. 읽을 때는 `drawio2mermaid.py` 로 텍스트 뷰를 얻고 PRD §6.0a 에 붙인다(IDE 미리보기용). REVIEW-VIEW.html 은 같은 변환으로 흐름을 그린다.

Confluence 로 올릴 때(`confluence_sync_feature`, env 필요)는 feature 개요 페이지(검토 요청·개요·범위·API 요약·흐름 텍스트) 아래에 문서별 자식 페이지가 생기고 FLOW.drawio 가 개요 페이지에 첨부된다. 표·체크리스트·인용이 Confluence 표·task list·blockquote 로 변환된다. 상세와 필요 설정: `standards/reference/confluence-integration.md`.

게시 대상은 프로젝트마다 고른다: `agent-platform-agent project-publish-set <id> --target none|confluence|notion …` 후 `agent-platform-agent publish <feature> [--dry-run]`(MCP `publish_feature`). 기본은 none 이라 설정하지 않은 프로젝트는 원격 호출이 없고, handoff 는 게시하지 않는다. Notion(`NOTION_TOKEN`, 부모 페이지에 integration 연결)은 개요 페이지 `<type>/<name>` 아래 문서별 자식 페이지를 만들고 다시 실행하면 같은 페이지를 갱신한다. Notion·Confluence 모두 심링크·feature 밖 경로 문서와 확실한 비밀 패턴(private key, AWS·GitHub·GitLab·Notion·Slack·Atlassian·Google·OpenAI·Anthropic·Stripe 키 형태, JWT, URL 안의 `user:pass@`)이 있는 문서는 보내지 않고 `skipped`(사유는 패턴 종류만)로 알린다. 상세: `standards/reference/notion-integration.md`.

Codex 로 기획을 위임하려면 `apa run planner payment-cancel --root service-a --ai codex --requirements "…" --dry-run` 으로 대상·프롬프트를 확인하고 `--dry-run` 을 빼고 실행한다. 결과의 `missing_artifacts` 는 필수 파일 누락만 알린다(내용 검증 아님).

이후 역할 흐름은 `workflows/feature-flow.md`:

```text
planner → PRD(§6 서비스 흐름) TASK API-SPEC (openapi.yaml)
backend → code, API-SPEC 갱신, DECISIONS        phase 별 구현, 각 phase 후 reviewer
reviewer + security + dba → REVIEW, SECURITY-AUDIT, DB-REVIEW   병렬 (dba: 스키마·쿼리 복잡도, 조회 1초 SLO)
qa → TEST-PLAN (+ 테스트 코드, BUG-*)
cicd → PR-BODY, RELEASE-NOTE, DEPLOY-CHECKLIST, draft PR
```

각 인계는 `apa handoff <from> <to> <feature> --root service-a [--verify-profile gradle] [--evidence]`. Claude Code 에서는 `/handoff <to> <feature>` 가 같은 MCP 툴을 호출한다.

## 5a. 기능 SPEC (현재 상태 문서)

작업 문서(`docs/<type>/<name>/`)는 변경 한 건의 기록이다. 기능의 **지금** 업무 규칙·API·DB·서비스 로직은 기능마다 하나인 `docs/specs/<slug>/SPEC.md` 에 모은다(템플릿 `templates/SPEC.md`, 1 개요 · 2 업무 규칙 · 3 API · 4 DB · 5 서비스 로직 · 6 변경 이력). 원본은 git 의 SPEC.md 이고 원격 페이지는 게시 결과물이다.

| 명령 (CLI / MCP) | 하는 일 |
|---|---|
| `apa spec new <slug> --title "<제목>" [--root R]` / `spec_new` | SPEC 뼈대 생성(`status: draft`). slug 는 기능 이름 한 단어 규칙 |
| `apa spec list [--root R]` / `spec_list` | SPEC 목록, 연결된 작업(`spec:`), 연결 없는 작업. 읽기 전용 |
| `apa spec index [--root R]` / `spec_index` | `docs/specs/INDEX.md` 를 front-matter 에서 다시 쓴다(기능, 마지막 변경, 진행 중 작업, 미연결·보관 구역) |
| `apa spec history-add <slug> --work <type>/<name> --summary "…" [--pr <URL>] [--date YYYY-MM-DD] [--root R]` / `spec_history_add` | 6절 이력 행 추가. 같은 작업·PR 은 `duplicate`(파일 불변). 6절은 이 명령으로만 쓴다 |
| `apa spec bootstrap [--root R]` / `spec_bootstrap` | 기존 프로젝트의 첫 SPEC 초안용 출처 묶음(승인 문서, API operation, migration, DB-CATALOG 테이블). 읽기 전용, 본문은 planner 가 쓴다 |
| `apa feature-archive <type>/<name> [--undo] [--force] [--root R]` / `feature_archive` | 끝난 작업 문서 front-matter 에 `archived: true`(`updated` 보존). 미완료 작업은 `--force` 필요. 보관 작업은 역할이 읽지 않고 INDEX 보관 구역에 간다 |
| `apa project-spec-set <id> --required true\|false` (CLI 전용, 사용자 실행) | 켜면 유효한 `spec:` 없는 작업은 backend 인계 gate 가 막는다. 기본 false 는 gate 결과 `spec` 키에 보고만 한다 |
| `apa publish --spec <slug> [--allow-draft] [--adopt-from <old_id>] [--dry-run]` / `apa publish --spec-index` / `publish_spec` | 프로젝트 게시 대상(Notion/Confluence)에 SPEC·INDEX 를 소유 표시 페이지로 올린다. 기본은 approved SPEC 만(`--allow-draft` 예외), none 대상은 원격 호출이 없다. 원격 SPEC·INDEX 는 fix/hotfix 행을 숨기고 PR 칸은 `#n` 만 남긴다. `--adopt-from` 은 예전 project_id 가 표시한 페이지를 이어받을 때만. MCP 는 실제 게시(와 `allow_draft`)에 `confirm=true` 가 필요하고, 없으면 계획만 `confirmation_required` 로 돌려준다 |

흐름:

1. **연결** — planner 가 `spec list` 로 소속 기능을 제안하고 PRD front-matter `spec:` 과 검토 요청 행을 쓴다. 신규 기능이면 `spec new` 를 제안하고 사람이 확정한 뒤 만든다. work-v1 은 세션이 같은 방식으로 WORK.md 에 제안한다.
2. **읽기** — 역할은 연결된 SPEC 과 이번 작업 문서·diff·필수 입력만 먼저 읽는다(역할 지침 `# Read Scope`). gate 선행조건은 줄지 않는다.
3. **PR 때 갱신** — cicd 가 SPEC 2~5절을 현재 상태로 고치고 `status: draft` 로 되돌린 뒤, PR URL 로 `spec history-add`, 이어 `spec index`. SPEC·INDEX 변경은 같은 PR 에 넣고 PR 리뷰에서 사람이 approved 로 올린다.
4. **머지 후 게시** — 게시 대상이 있고 SPEC 이 approved 면 cicd 가 `publish --spec <slug>`·`publish --spec-index` 를 제안한다(`--dry-run` 으로 계획 먼저). 실행은 사용자 확인 후다.
5. **보관** — 끝난 작업은 `feature-archive` 로 보관한다.

gate-check 결과의 `spec: {status: ok|missing|unknown_spec|not_applicable, …}` 로 연결 상태를 본다. 상세 계약: `standards/reference/mcp-tools.md`.

## 6. 사용 흐름 C — 플랫폼 자체 개선

```bash
apa new-feature refactor/my-change --root "$PWD" --contract work-v1
apa gate-check refactor/my-change --root "$PWD" --verify --verify-profile platform
apa handoff backend reviewer refactor/my-change --root "$PWD" --verify-profile platform
```

산출물은 플랫폼의 `docs/<type>/<name>/` 에 생긴다(gitignore 대상 — 팀 공유는 `standards/reference/` 로). 기본 타겟은 바꾸지 않는다. 검증기 코드(`feature.py`, `verification.py` 등)를 고치면 `policy_status: changed` 가 보고된다.

## 7. Claude Code 에서

플랫폼 루트 또는 대상 프로젝트에서 Claude 를 열고:

```text
> /init-project my-service com.example.myservice      # 새 Spring 프로젝트 + 등록·기본 타겟
> /new-feature payment-cancel                          # 또는 fix/x (light), --contract work-v1
> planner 로 payment-cancel PRD/TASK 작성해줘
> backend 로 payment-cancel 구현해줘
> reviewer 와 security 로 교차 검증해줘
> /gate-check payment-cancel
> /handoff qa payment-cancel
```

라우팅·phase 분할·인계 게이트는 대화 세션이 직접 수행한다. `orchestrator` subagent 는 "처음부터 끝까지 자동으로" 같은 무인 전체 흐름 요청에만 뜬다. subagent 모델은 `.agent-config.json` `role_tiers` × `model_tiers` 에서 정해진다(planner/backend/reviewer/security/dba/investment/quant/investment-risk = high = opus, qa·cicd·orchestrator = mid = sonnet). 역할별 표는 §13 아래 "역할별 스킬·모델" 을 본다.

### Gemini CLI · Copilot CLI 에서

플랫폼 루트에서 `gemini` 또는 `copilot` 을 열면 같은 흐름을 그 AI 단독으로 수행할 수 있다.

| 호스트 | 지시문 | MCP | 역할/커맨드 |
|---|---|---|---|
| Gemini | `GEMINI.md` → `@AGENTS.md` | `.gemini/settings.json` | `.gemini/commands/*.toml` (`/handoff`, `/gate-check` …) |
| Copilot | `AGENTS.md` (직접 로드) | `.mcp.json` (직접 로드) | `.github/agents/<role>.agent.md` |

이 파일들은 `python3 scripts/sync_hosts.py` 가 원본(`standards/agents/*.md`, `.claude/commands/*.md`, `.mcp.json`)에서 생성한다. `--check` 는 drift 시 1로 종료한다. 호스트별 설치·파일·관측 지원 여부는 `agent-platform-agent doctor --root .` 의 `hosts` 에서 확인한다(파일 존재만 확인하며 런타임 로드는 검증하지 않는다). Gemini/Copilot 은 직접 세션 관측(transcript 수집)을 지원하지 않는다.

## 8. 검증 상세

### 검증 프로필

`.agent-config.json` `verify_profiles.<id>` = `{argv, cwd, timeout_sec, scope}`. argv 는 shell 없이 프로젝트 안 `cwd` 에서 실행된다. 프로필을 지정하지 않으면 `not_run` 으로 실패하고 빌드 마커(`gradlew`/`mvnw`/`pyproject.toml`)에 맞는 후보를 `suggested_profiles` 로 제안한다. 기본 제공: `platform`(플랫폼 pytest), `gradle`, `pytest`. 출력 원문은 저장·반환하지 않는다.

재시도: `retry.verification: {"max_attempts": 1, "max_minutes": 15}` 기본(재시도 없음). 최대 5회·60분.

### 위험 교차 검사

선언(`WORK.md`/`PRD.md` 의 `risk`)과 실제 변경 경로를 `risk_rules.paths`(fnmatch) 로 대조한다.

| status | 의미 | 게이트 |
|---|---|---|
| `ok` | 모순 없음 | 통과 |
| `conflict` | `low` 선언인데 위험 경로 변경 | **실패** |
| `undeclared` | legacy PRD/TASK 에 선언 없음 | 보고만 |
| `unverified` | git 조회 실패·잘못된 `--risk-base`·규칙 없음·프로젝트가 git 루트가 아님 | 선언된 항목은 **실패** |
| `invalid` | `low/high` 외 값, high 인데 사유 없음 | **실패** |

기본 범위는 미커밋(staged+unstaged+untracked). PR 검토에서는 `--risk-base origin/main` 으로 merge-base 이후 커밋까지 포함한다(자동 fetch 없음). 경로 패턴은 보조 증거다 — 인증·권한·데이터·공개 계약·파괴적 변경은 경로가 안 걸려도 `high` 로 선언한다.

### 증거 게이트 (`--evidence`)

프로필 `scope.acs` 에 AC ID 를 매핑하면 실행 결과가 AC 별 증거로 기록되고, 현재 코드 fingerprint 와 대조해 `complete / stale / incomplete / evidence_unavailable` 을 보고한다. 미해결 `### [HIGH]`(REVIEW) / `Critical|High`(SECURITY-AUDIT) 와 `approved_fingerprint` 가 낡은 승인도 잡는다. 기본은 보고 모드, `gate.evidence_enforced: true` 로 차단. 상세: `standards/reference/evidence-gates.md`.

### 검증 정의 검토

```bash
apa verify-profile approve gradle --reviewer "<이름>"
```

프로필 해시·플랫폼 HEAD·검증기 소스 해시·검토자를 기록한다(MCP 에는 없음, 사람 전용 절차). 이후 `policy_status` 가 `unchanged` 가 되고, 검증기 코드가 바뀌면 `changed` 로 돌아간다. `gate.policy_enforced: true` 면 완료 인계가 차단된다.

### PR 크기

```bash
python3 scripts/pr_logic_size.py --base main --head fix/token-expiry
```

merge-base 이후 커밋의 **순수 로직** 추가+삭제가 500 라인을 넘으면 실패. Python 은 AST/token 으로 import·주석·docstring 제외, 테스트·설정·문서는 경로로 제외, 다른 언어는 보수 집계 + `manual_review_required`. 외부 액션의 PR 생성(§9)도 같은 검사를 거친다.

## 9. 실행 기록 · 중단 복구 · 외부 액션

`.local/state.db`(SQLite) 에 wrapper 실행·검증·인계·리뷰 판정·usage 메타데이터가 자동 기록된다(dry-run 제외, 원문 프롬프트/소스/출력 미저장). `observability.enabled: false` 로 끌 수 있고 저장 실패는 `observability.stored: false` 로 표시될 뿐 작업을 막지 않는다. 아래 원문 수집을 명시적으로 켜면 별도 로컬 DB에 wrapper 입력·최종 응답을 보관한다.

### LLM 조회 화면

저장소 루트에서 실행한다. 외부 서비스·API 키·Docker 없이 로컬 브라우저에서 조회한다.

```bash
# 플랫폼 경로의 Claude·Codex 직접 세션 + 이후 wrapper 원문 수집
uv --directory mcp-server run agent-platform-agent observe capture on --root "$PWD"
# 조회 서버: 터미널에 출력되는 토큰 포함 URL로 접속
uv --directory mcp-server run agent-platform-agent observe serve --port 8765
```

화면에서 프로젝트·작업·역할을 검색하고 실행을 선택하면 입력 프롬프트, 최종 응답,
실행 시간, 입력/출력/캐시 읽기/캐시 쓰기 토큰, 상태와 이벤트를 확인할 수 있다.
최근 100건을 표시하며 목록과 선택한 대화는 5초마다 자동 갱신한다. Claude/Codex 이름으로도 검색할 수 있다. API는 `?limit=500`까지 지원한다.
모델·토큰·시간이 수집되지 않았으면 `—`로 표시한다. 시간은 wrapper 실행 전체 또는 직접 세션의 사용자 턴 단위이며
개별 LLM 요청 시간이나 순수 생성 시간이 아니다. 프로세스 완료는 문서 승인과 다르다.

- 원문은 기본 OFF. `--root`에 다른 등록 project_id 또는 허용 경로를 지정할 수 있다.
- `.local/llm-content.db`에 별도 저장(사용자 지정 state DB가 있으면 같은 디렉터리).
  파일 권한 0600, 보관 기간 7일, 필드별 최대 65,536자, 알려진 비밀 패턴 마스킹.
  임의 개인정보까지 완전한 제거를 보장하지 않으므로 필요한 프로젝트에만 켠다.
- 만료 원문은 내용 DB 접근 시 삭제하며 서버가 꺼진 동안의 백그라운드 삭제는 없다.
  state export/import에는 원문을 포함하지 않는다. 원문 DB와 그 백업은 별도 관리한다.
- 서버는 127.0.0.1에만 바인딩하고 무작위 접속 토큰을 요구한다. URL의 토큰은 브라우저
  fragment에서 sessionStorage로 이동하며 API는 Authorization header를 사용한다.
  서버 재시작 시 새 URL을 사용한다. UI는 읽기 전용이며 원문을 HTML로 실행하지 않는다.
- 조회 서버가 실행 중이거나 hook 이 `observe collect` 를 실행하면, capture 가 켜진 **플랫폼 루트 또는 등록 프로젝트 경로와 작업 경로가 정확히 일치하는 Claude·Codex 직접 세션**을 수집한다(§9a). 그 밖의 경로는 제외한다. Claude 로그에 여러 작업 경로가 섞여 있어도 파일 전체를 버리지 않고 수집 범위 안 workspace 구간의 턴만 수집한다.
  `~/.codex/sessions`와 `~/.claude/projects`의 JSONL을 5초마다 확인한다(`CODEX_HOME`/`CLAUDE_CONFIG_DIR` 지원). 최근 7일 내 변경된 로그 중 CLI별 최신 300개, 파일당 64MiB 이하를 읽는다. 최초 시작 시 해당 로그의 기존 대화도 가져온다.
  사용자 입력·텍스트 응답·턴 소요시간·기록에 존재하는 토큰만 보관한다. 시스템 지시, 내부 추론, 도구 결과는 수집 대상에서 제외한다. 실행 중이거나 로그에 없는 응답·시간·토큰은 비어 있을 수 있다.
  Claude는 API 메시지 ID별 최신 usage를 합산하고, Codex는 턴 누적 usage 스냅샷을 사용하여 중복 집계를 피한다. 네이티브 로그 형식이 바뀌면 파서 보완이 필요하다.
  수집 상태/오류는 `/api/runs`의 `collector`에 표시한다. 서버가 꺼져 있어도 hook 의 1회 수집이 이어 받는다.
- 직접 세션은 기존 `state start/end`로 만든 run에 `observe record --run-id RUN_ID`를
  사용해 stdin으로 `{"prompt":"...","response":"..."}`를 명시 제출할 수 있다.
  해당 프로젝트의 capture가 켜져 있어야 하며 토큰을 추정하거나 자동 생성하지 않는다.
- 수집을 끄더라도 기존 원문은 만료까지 남는다. 즉시 삭제하려면 아래 purge를 실행한다.
  purge는 해당 내용 DB의 모든 프로젝트 원문과 직접 세션 투영을 삭제하고 wrapper 메타데이터와 수집 설정은 보존한다. 삭제/만료된 직접 세션 턴 ID는 재수집 방지를 위해 남긴다. CLI 자체 원본 로그는 삭제하지 않는다.

```bash
uv --directory mcp-server run agent-platform-agent observe capture off --root "$PWD"
uv --directory mcp-server run agent-platform-agent observe purge-content
```

역할별 상태·인계 기록이 필요한 직접 세션은 별도로 명시 등록할 수 있다:

```bash
apa state start fix/token-expiry --role backend --backend claude --root service-a   # → run_id
apa state heartbeat <run_id> --pid <세션의 실제 PID>
apa state checkpoint <run_id> --phase implementation --next-action "남은 테스트 실행"
apa state review-record fix/token-expiry --role reviewer --decision rejected --artifact docs/fix/token-expiry/REVIEW.md \
    --code-fingerprint <fp> --reviewer-id <이름> --decision-id <uuid4> --root service-a
apa state end <run_id> completed
apa state runs / review-status fix/token-expiry --project-id service-a / usage [--since …]
apa state export --out backup.json / import backup.json / prune --retention-days 180
apa state close-stale [--older-than 7d] [--dry-run]   # state end 가 빠진 오래된 LLM run 을 닫는다(completed 또는 abandoned, 1d 이상)
```

`state end` 가 빠진 run 은 열린 채 남는다. 7일보다 오래 열린 run 은 세션 토큰 귀속 후보에서 빠지고 `observe collect`·`observe status` 가 `stale_open_runs` 로 그 수를 알려 준다. `state close-stale` 은 진행 중인 세션이 없을 때 사람이 직접 실행하는 정리 명령이다. 대상은 `stale_open_runs` 와 같은 LLM run(claude·codex·unknown)이고, 기본은 7일보다 오래 열린 run 이다. `--older-than` 은 1일 이상만 받는다. recovery 상태가 `completed` 인 열린 run(`state end` 만 빠진 경우)은 `completed` 로 닫는다. 이 run 은 기존 recovery 상태와 사유를 그대로 두고, 정상 종료한 run 처럼 토큰 사용량과 맞춰질 수 있다. 그 밖의 오래된 run 은 `abandoned`(recovery 상태 `cancelled`)로 닫으며, 이 run 에는 사용량이 귀속되지 않는다. 종료 시각은 실행 시각이 아니라 그 run 의 마지막 활동(시작·heartbeat·이벤트 중 가장 늦은 시각)이다. 재개 대기 상태(`interrupted`·`failed`·`waiting`)이거나 checkpoint 가 있는 run, 기록된 프로세스가 살아 있는 run, 기준 기간 안에 heartbeat·이벤트가 있는 run 은 건너뛴다. `--dry-run` 은 run 마다 id·role·backend·시작·마지막 활동·recovery 상태와 닫을지/건너뛸 사유를 보여 준다. run 마다 따로 다시 확인하고 닫으므로 그 사이 끝난 run 은 건너뛴다. state.db 오류(잠금 시간 초과 등)가 나면 멈추고 `stopped` 와 `unprocessed` 를 보고한 뒤 exit 1 로 끝난다. 다시 실행하면 나머지를 닫는다. `.local/state.db` 만 쓴다. 7일 안에 버려진 세션 ID 없는 run 은 `stale_open_runs` 에 잡히지 않지만 그 사이 같은 project·backend 의 턴을 ambiguous 로 만들 수 있다.

`state prune` 은 run 5,000개씩 배치마다 트랜잭션 하나로 지운다. 그래서 처음 크게 지울 때도 동시에 기록하는 hook 을 오래 막지 않는다. 결과에 `batches` 가 있다. 중간에 끊기면 앞 배치는 지워진 채로 남으므로 다시 실행해 나머지를 지운다.

**업그레이드·되돌리기 (state.db v8)** — 이 버전부터 `.local/state.db` 는 `user_version` 8 이다. 인덱스 `events_run ON events(run_id, ts)` 가 추가된다. pull 한 뒤 MCP 서버와 `observe serve` 를 다시 시작한다. 예전 코드로 돌고 있는 프로세스는 v8 DB 를 읽지도 쓰지도 못하고, 기록이 조용히 실패한다(`stored: false`). 예전 버전으로 돌아가려면 agent-platform 프로세스를 모두 멈추고 두 문장을 함께 실행한다: `sqlite3 .local/state.db "DROP INDEX events_run; PRAGMA user_version=7;"`. 인덱스만 지우는 것은 되돌리기가 아니다. 새 코드가 다음에 DB 를 열 때 다시 만든다.

반려 카운터는 역할별 연속 `rejected` 수이며 그 역할의 `approved` 만 초기화한다. `state review-status <task> --project-id <id> [--threshold 3]` 가 임계(기본 3회) 도달 시 `intervention_recommended` 로 사용자 개입을 권고한다.

**외부 관측(OpenTelemetry)** — CLI 세션 단위(프롬프트·API 요청·툴 호출·토큰·비용)는 플랫폼 DB 가 아니라 CLI 가 내보내는 OTel 로 본다. `scripts/otel/` 에 로컬 collector(`docker compose up -d`), Claude 용 `claude.env`, Codex 용 `codex-otel.toml` 이 있다. Claude 트레이싱을 켜면 Bash 자식 프로세스에 `TRACEPARENT` 가 전파되어 플랫폼 run 의 `run_started` payload 에 `trace_id`/`span_id` 가 기록된다(`state runs` 로 확인) → collector 에서 그 trace 를 열면 run 을 둘러싼 프롬프트·툴·비용이 보인다. 상세·한계: `standards/reference/observability-otel.md`.

**중단 복구** — `apa state resume <run_id>` 는 조회만 한다: `running`(살아 있는 PID 있음) / `done` / `no_checkpoint` / `resumable` / `diverged`(바뀐 경로 목록). `resumable` 이면 `apa state continue <run_id> --pid <새 PID>` 가 새 run_id 를 만든다. 자동 재개는 없다. 상세: `standards/reference/run-recovery.md`.

**외부 액션 (push / draft PR)** — 반드시 계획 → **사용자 확인** → 실행 3단계:

```bash
apa state action-plan <run_id> push k1 --target-json '{"remote":"origin","branch":"fix/token-expiry","head":"<full sha>"}'
apa state action-confirm <action_id> --confirmed-by "<이름>"
apa state action-execute <action_id>
apa state action-plan <run_id> pr k2 --target-json '{"repository":"owner/repo","branch":"fix/token-expiry","base":"main","head":"<full sha>","title":"fix: …"}'
apa state actions --run-id <run_id> / action-reconcile <action_id>
```

원격 상태를 먼저 조회해 중복이면 건너뛰고, 쓰기 결과가 불확실하면 재실행하지 않는다. `deploy`·`confluence_page` 는 기록만 되고 실행 adapter 는 없다.

## 9a. 토큰 사용 관리

어느 작업이 토큰을 얼마나 썼는지 보는 방법이다. 켜기 → 기록 → 보기 → 리포트 → 예산 → 비용 → 줄이기 순서로 쓴다. 아래 명령은 저장소 루트에서 실행하고, `apa` 는 §세팅의 CLI 별칭이다.

**켜기** — 수집은 기본 꺼져 있다. 켜면 Claude·Codex 직접 세션의 사용자 입력·최종 응답·토큰이 `.local/llm-content.db` 에 7일 보관된다(위 §LLM 조회 화면의 보관·마스킹 규칙). capture 는 workspace(플랫폼 루트, 등록 프로젝트)마다 따로 켠다.

```bash
apa observe capture on --root "$PWD"           # 플랫폼 루트 수집 켜기 (끄기: off)
apa observe capture on --root my-service       # 등록 프로젝트도 수집하려면 그 프로젝트도 켠다 (ID·경로)
apa observe collect --root "$PWD"              # 1회 수집. hook 이 자동으로 실행하므로 보통 직접 칠 일이 없다
apa observe status --root "$PWD"               # capture 설정, 수집기 heartbeat, 마지막 collect, backend별 최근 저장 턴
apa observe serve --port 8765 &                # (선택) 조회 화면. 떠 있는 동안 5초마다 수집도 한다
```

수집기는 서버 없이도 돈다. 플랫폼 루트에서 연 세션이 턴을 마칠 때 Claude `Stop`·`SessionEnd` hook 과 Codex `Stop` hook(`.codex/hooks.json`)이 `observe collect --root <플랫폼> --all-enabled` 를 백그라운드로 띄우고 바로 끝난다. `--all-enabled` 라서 플랫폼 루트 capture 가 꺼져 있어도 capture 가 켜진 등록 프로젝트는 가져온다. 두 hook 항목은 `python3 scripts/sync_claude_settings.py --agents-only`(SessionStart 가 자동 실행)가 생성하므로 손으로 고치지 않는다. Codex 항목은 cwd 의 git 최상위가 아니라 이 checkout 의 절대 경로(따옴표)로 만들어지므로 `.codex/hooks.json` 은 추적하지 않는 로컬 생성물(gitignore)이다. 파일이 없으면 sync(`setup.sh`, SessionStart)가 graphify `hook-check` PreToolUse 항목과 Stop 항목으로 새로 만들고, 있으면 다른 항목은 두고 Stop 항목만 이 checkout 경로로 맞춘다. `--check` 는 파일이 없거나 어긋나면 drift 로 보고한다.

`observe collect` 가 하는 일:
- 대상: capture 가 켜진 workspace 중 플랫폼 루트와 등록 프로젝트 경로(`.agent-projects.json` `projects`)에서 연 세션. 등록 프로젝트 세션은 그 `project_id` 로 귀속한다. `--root` 의 capture 가 꺼져 있으면 아무것도 읽지 않고 `{"status": "skipped", "reason": "capture disabled"}` 다(`--all-enabled` 를 주면 이 검사를 건너뛴다. hook 이 쓴다).
- subagent 도 실행 단위로 가져온다. Claude `<session>/subagents/agent-*.jsonl` 은 `role: subagent` 와 `agent_type`(meta 의 `agentType`)으로, Codex subagent 세션은 부모에서 복사된 이전 대화를 빼고 자기 턴만 `role: subagent` 로 저장한다.
- 약 10초 예산이다. 예산은 파일마다 읽기 전에 확인하고, 이미 시작한 파일은 끝까지 읽는다. 남은 파일이 있을 때만 `truncated: true` 이고 다음 호출이 이어받는다. 남은 파일 없이 예산만 넘겼으면 `over_budget: true` 다. 바뀌지 않은 파일은 다시 읽지 않는다.
- 파일마다 커밋하므로 `.local/llm-content.db` 쓰기 잠금은 파일 하나를 쓰는 동안만 잡는다. 만료 정리도 지울 행이 있을 때만 짧게 잠근다.
- 실패해도 exit 0 이고 결과 JSON 의 `status: error` 에 예외 종류만 남긴다. 동시에 두 번 돌면 뒤의 것은 `skipped`(`rerun_requested: true`)이고, 돌던 쪽이 남은 예산 안에서 한 번 더 수집한다(예산이 없으면 다음 수집이 이어받는다). `observe serve` 의 5초 수집도 같은 프로세스 간 잠금을 쓰고, 잡지 못한 tick 은 건너뛴다.

MCP 로도 같은 일을 한다: `observe_status(root)`, `observe_efficiency(root)`, `observe_collect(root)`, `observe_capture(root, mode="on"|"off", confirm=false)`(결과에 `retention_days: 7`, `stores_content` 명시. `on` 은 `confirm=true` 없이는 아무것도 바꾸지 않고 `{"status": "confirmation_required", "stores": …, "retention_days": 7}` 로 무엇이 저장되는지 알려 준다. 에이전트는 사용자가 동의한 뒤에만 `confirm=true` 로 다시 부르고, Claude 에서는 이 호출이 사용자 확인(`ask`)을 거친다. `off` 는 확인이 없다), `doctor(root)`. 조회 화면(`observe serve`)과 `purge-content` 는 MCP 로 만들지 않는다.

**기록 (기능 키)** — 역할을 직접 수행하는 세션은 시작·끝을 기능 키로 남긴다. 키는 `<type>/<name>` 이고 orchestrator 가 작업 시작 때 확정한다(역할 지침 Local Observation). wrapper(`run …`/`*_run`)는 자동 기록하므로 다시 시작하지 않는다.

```bash
apa state start features/payment-cancel --role backend --backend claude --model <모델 ID> --root service-a   # → run_id
apa state end <run_id> completed            # failed | interrupted | cancelled
```

- `features/` 접두는 gate 와 같이 생략돼 저장된다(`features/x` → `x`). 리포트에는 어느 쪽으로 물어도 된다.
- `state start` 는 **역할 작업을 하는 그 세션 안에서** 실행한다. 그래야 세션 ID(`CLAUDE_CODE_SESSION_ID`/`CODEX_THREAD_ID` → `source_session_id`)와 작업 경로(`session_workspace`)가 run 에 남고, 수집한 세션 턴의 토큰이 그 run 에 귀속된다.
- `--backend` 는 Claude Code·Codex 안에서는 자동 판별되므로 생략할 수 있다. 일반 터미널에서는 직접 주고, 생략하면 `unknown` 으로 기록된다. 세션 토큰 귀속은 claude·codex·unknown run 만 된다(gemini·copilot 은 세션 관측 미지원).
- 한 세션에서 run 을 겹쳐 열지 않는다. 다음 역할 전에 앞 run 을 끝낸다. 겹친 턴은 어느 run 에도 귀속되지 않고 ambiguous 로 센다. `state end` 를 빠뜨린 run 은 `state close-stale`(§9)로 정리한다.

**보기**

| 무엇 | 명령 | 내용 |
|---|---|---|
| 토큰 요약 | `apa observe efficiency --root "$PWD"` | 최근 표본(최대 500건)을 workspace·backend·모델·출처별로 묶은 입력/출력/캐시 토큰 합과 누락 수, 입력 상위 run. 절감률은 추정하지 않는다 |
| wrapper 사용량·비용 | `apa state usage [--project-id ID] [--since YYYY-MM-DD]` | 역할 wrapper 실행의 사용량과 가격 스냅샷 기준 비용. 직접 세션 토큰은 들어가지 않는다 |
| 기능·유형·역할별 리포트 | `apa observe usage --root R …` (MCP `usage_report`) | 아래 **리포트** |
| 실행별 상세 | `observe serve` 화면 | 실행별 프롬프트·응답·시간·토큰 |
| 세션 단위 외부 관측 | OTel collector (`scripts/otel/`) | CLI 가 내보내는 API 요청·토큰·비용. 아래 참고 |

OTel collector 켜기(선택, Docker 필요):

```bash
apa otel start                  # = docker compose -f scripts/otel/docker-compose.yml up -d (127.0.0.1:4317/4318)
apa otel status                 # ps --format json. stop 은 down
./scripts/setup.sh --otel       # 사용자가 직접 실행: ~/.claude/settings.json "env" 와 ~/.codex/config.toml 변경안을 보여 주고, 확인(y)하면 백업 후 적용
apa otel summary [--since YYYY-MM-DD]   # otel-data/*.jsonl 의 로그 이벤트에서 세션·모델별 토큰·비용·요청 수
```

- `otel start|stop|status` 와 MCP `otel_collector(action)` 은 위 고정 compose 파일로 `up -d`/`down`/`ps --format json` 만 실행한다. 다른 인자·경로는 받지 않는다. docker 가 없거나 데몬이 꺼져 있으면 `{"status": "unavailable", "reason": "docker not found|daemon not running"}` 이다.
- `otel summary` / MCP `otel_summary(since)` 는 Claude `api_request` 와 Codex `response.completed` 이벤트의 토큰·모델·세션 ID·비용(Claude 가 보고한 값)만 읽는다. prompt/response 와 사용자 속성은 읽지 않는다. metrics/traces 파일은 같은 이벤트의 반복이라 건너뛴다. 20초를 넘기면 `truncated: true` 다.
- `setup.sh --otel` 은 에이전트가 실행하지 않는다. 손으로 하려면 `source scripts/otel/claude.env` 와 `cat scripts/otel/codex-otel.toml >> ~/.codex/config.toml`(이미 `[otel]` 이 있으면 직접 합친다)로 같다.

CLI 를 다시 시작해야 적용된다. 프롬프트·응답 본문은 보내지 않도록 설정돼 있다(상세: `standards/reference/observability-otel.md`).

**리포트** — `observe usage` 는 state.db 를 읽기 전용으로 열어 기능 키로 run 과 사용량을 모은다. DB 를 만들거나 마이그레이션하지 않는다.

```bash
apa observe usage --root service-a --feature features/payment-cancel   # 기능 하나: 역할별·backend별·재작업·품질·예산
apa observe usage --root service-a --by type [--include-incomplete]    # 유형별(work/light/full): 완료 기능의 평균·중앙값·최대, n, 누락
apa observe usage --root service-a --by role                           # 역할별(또는 --by model) 실행당 통계, 진행 중 기능 포함
apa observe usage --root service-a --by type --since 2026-11-01        # 기간 (run 시작 시각 기준)
```

- `--feature` 와 `--by` 를 둘 다 주지 않으면 `--by type` 이다.
- 토큰은 backend 별로 낸다. backend 가 하나일 때만 `total` 이 있다. 측정이 빠진 run 이 있으면 `complete: false` 이고 합계는 아는 부분합이다(0 으로 채우지 않는다).
- 유형별·역할별 통계는 완전히 측정된 표본만 쓴다. `n` 이 측정 표본 수, `n_total` 이 전체이며 `n < 3` 이면 `insufficient_sample` 이다. 일부만 측정된 기능은 `partially_measured` 로 센다.
- **품질 지표**는 토큰과 나란히 보여 주며 하나의 점수로 합치지 않는다: 역할별 반려 수와 재검토 회차(`review_results`), 인계별 첫 gate 통과 여부, QA 결함 수(`bugs/BUG-*.md` front-matter P0/P1/기타), 사람 개입 횟수(검토 요청 표의 결정 행 + 반복 반려 개입 권고). 출처가 없으면 0 이 아니라 `unknown` 이다. 유형별 보기에는 지표별 평균·중앙값이 붙는다.
- 결과의 `limitations` 에 아래 한계가 함께 나온다.

**예산** — `.agent-config.json` `token_budget` 에 입력 토큰 한도를 둔다. 유형별은 기능 전체, 역할별은 실행 1회 기준이다.

```json
"token_budget": {"types": {"work": 150000, "light": 100000, "full": 800000},
                 "roles": {"backend": 300000, "reviewer": 80000}}
```

- `gate-check`·`handoff` 결과에 `usage: {status: within|over|unknown, feature_input_tokens, limit, role_over, reason}` 가 붙는다. **경고 전용**이라 `passed`·`handoff_allowed` 는 바뀌지 않는다.
- `over` 는 측정된 부분합이 한도를 넘은 경우(하한), `within` 은 측정이 완전할 때다. 유형(기능 전체) 예산은 backend 가 하나일 때만 판정하고, 역할 예산만 있으면 backend 가 여러 개여도 판정한다. 그 밖은 `unknown` 과 `reason`(예산 없음, state db 없음, 측정 누락, backend 여러 개, `invalid token_budget: <field>`)이다.
- 예산이 없으면 state.db 를 열지 않는다.

**비용** — `.agent-config.json` 에 가격 스냅샷을 직접 넣으면 wrapper run 시작 시 단가가 저장되고 `state usage` 에 비용이 나온다. 설정이 없으면 비용은 null 이다. 예시 값은 실제 가격이 아니다.

```json
{"pricing": {"price_id": "my-reviewed-rates", "currency": "USD", "as_of": "2026-11-22", "models": {
  "exact-model-id": {"input_per_mtok": "2", "output_per_mtok": "4", "cache_read_per_mtok": "0.5",
                     "cache_write_per_mtok": "1", "input_includes_cache": true}}}}
```

**줄이기**
- 작은 작업은 work-v1 계약(`WORK.md` 하나)을 쓴다. PRD/TASK/API-SPEC 를 따로 만들지 않는다.
- 코드는 graphify(`graphify query|explain|affected`)로 범위를 좁힌 뒤 필요한 파일만 연다.
- 역할은 지침의 `# Read Scope` 표대로 SPEC·이번 작업 문서·diff·필수 입력만 먼저 읽고, 넓힐 때는 이유를 적는다. 끝난 작업은 `feature-archive` 로 보관해 읽기 대상에서 뺀다(§5a).
- Claude `/efficiency` 는 위 요약을 보고 현재 작업에 필요한 맥락·스킬만 고르도록 돕는다. 필수 검증은 줄이지 않는다.

**한계**
- 직접 세션은 플랫폼 루트와 등록 프로젝트 경로에서 연 세션만 수집한다. 등록하지 않은 경로, capture 를 켜지 않은 프로젝트는 제외한다.
- hook 은 플랫폼 루트에서 연 세션에서만 돈다. 그 hook 은 플랫폼 루트 capture 가 꺼져 있어도 capture 가 켜진 등록 프로젝트를 모두 가져온다(`--all-enabled`). 등록 프로젝트에서만 작업하면 다음 플랫폼 세션의 턴 종료나 `observe collect`/`observe serve` 때 가져온다(transcript 가 7일 안에 있으면). `observe serve` 도 root 검사 없이 capture 가 켜진 workspace 전체를 수집한다. root 검사는 직접 실행하는 `observe collect --root`(옵션 없이)와 MCP `observe_collect` 에만 있다.
- Gemini CLI·Copilot CLI 세션은 수집하지 않는다(관측 미지원).
- 켜기 전의 작업이나 7일이 지난 transcript 는 소급할 수 없다.
- backend 마다 토큰 정의가 달라 Claude 와 Codex 토큰을 더하지 않는다.
- `observe usage` 는 기능 키로 기록된 run 만 센다. 기록을 시작하기 전 작업은 사용량이 없다. 인계·검증 지점 기록은 LLM 실행이 아니라 run 수에서 뺀다.
- 직접 세션 턴의 토큰은 같은 project·backend 의 run 이 정확히 하나 겹칠 때만 그 run 에 귀속된다. `state start` 를 실행한 세션의 턴, 또는 그 run 의 프로젝트 경로에서 연 세션의 턴만 대상이다. 세션 ID 없는 run 은 다른 세션이 겹치면 ambiguous 가 된다. 리포트의 `ambiguous_runs`/`unattributed_runs` 가 그 수이며, 수집한 것이 없으면 null 이다.
- 귀속 행(턴 단위)은 원문과 같이 7일 뒤 만료된다. run 에 더해진 합계는 남는다.
- 관측이 꺼져 있으면(`observability.enabled: false`) 귀속하지 않는다. `observe collect` 결과의 `attribution_skipped` 에 사유가 나온다. 그 밖의 결과 키: backend별 `attribution`(`attributed`·`ambiguous`·`unattributed`·`measured_elsewhere`·`no_usage`·`runs_updated`·`ambiguous_sessions`), `resynced_runs`, `stale_open_runs`(7일보다 오래 열린 run 은 귀속 후보에서 빠진다), `state_pending_files`(사용량을 state.db 에 쓰지 못한 transcript **파일** 수. 턴 수인 `imported`·`subagent_turns` 와 단위가 다르다. 다음 collect 때 다시 시도한다).
- `--since` 는 run 에만 적용된다. 품질 출처는 전체 기간이라 기간 경계에 걸친 기능은 부분합이다.

## 10. 스킬 관리

관리형 스킬 패키지(`SKILL.md` + `skill.json`)를 플랫폼이 보관하고 프로젝트별로 native 디렉터리에 켜고 끈다.

```bash
apa skill add /abs/path/to/package          # skills/packages/<id> 로 복사 (스크립트 실행 없음)
apa skill list [--project-id service-a]
apa skill enable  <id> service-a            # .claude/skills/<id>, .agents/skills/<id> 에 복사 — 다음 세션부터
apa skill sync    service-a                 # 아직 관리 상태가 없는 패키지를 모두 enable (덮어쓰지 않음)
apa skill disable <id> service-a            # 관리 복사본만 제거. 사용자 수정본은 보존 + user_modified 보고
apa skill remove  <id>                      # 어디서도 enabled/의존 중이 아닐 때만
```

superpowers 등 기존 플러그인 스킬은 unmanaged 로 남고 건드리지 않는다. 스킬을 전부 꺼도 AGENTS.md 정책·allowlist 는 유지된다. 상세: `standards/reference/skill-management.md`.

## 10b. target 코드 그래프 (graphify)

플랫폼 CLI/MCP에서 기존 그래프의 무결성과 변경 영향 후보를 읽기 전용으로 조회할 수 있다.

```bash
uv --directory mcp-server run agent-platform-agent graph status --root /absolute/project
uv --directory mcp-server run agent-platform-agent graph impact src/app.py --root /absolute/project --depth 3 --limit 100
```

MCP는 `graph_status(root)`와 `graph_impact(paths, root, depth=3, limit=100)`이다.
root에는 등록 project_id도 가능하다. `paths`는 변경한 프로젝트 상대 파일 경로이며,
삭제된 파일도 입력할 수 있다. 방향 그래프는 호출/import 관계를 역방향으로,
무방향 그래프는 양쪽 이웃으로 탐색해 영향 파일과 테스트
후보를 추천한다. `via`를 따라 변경 파일까지 연결 이유를 확인할 수 있다.

`integrity`는 중복 ID·미선언 endpoint·사라진 소스 등을, `freshness`는 선택 snapshot의
소스 해시 일치 여부를 보고한다. 일반 Graphify 출력에 소스 해시가 없으면 최신성은
`unknown`이다. `current`도 기록된 소스 범위의 일치만 뜻하며 새 파일·동적 호출까지
포함했다는 보장은 아니다. 후보·잘린 결과·미매핑 경로는 검토용이며 기존 gate와 승인,
필수 테스트를 대신하지 않는다. 상세 schema·제한은
[그래프 조회 계약](standards/reference/mcp-tools.md#graph-inspection)을 참고한다.

플랫폼 자체의 코드 탐색에도 Graphify를 사용한다. Claude/Codex용 스킬은
`.claude/skills/graphify/`, `.agents/skills/graphify/`에 있으며, 저장된 hook 명령을
실행하려면 `graphify` CLI가 PATH에 있어야 한다. `.claude/settings.json`의
`hook-guard`와 `.codex/hooks.json`의 `hook-check` 설정을 함께 관리한다. `.codex/hooks.json`은
로컬 생성물(gitignore)이며 없으면 `scripts/sync_claude_settings.py`가 `hook-check` 항목을 넣어 만든다.
`graphify-out/`은 로컬 생성물이므로 Git에 포함하지 않는다.

신규 개발 계획(2026-09-16부터)은 Phase 1 공통·Phase 2 도메인을 선행하고,
이후 API endpoint별 repository·service·router·테스트를 한 세트로 진행한다.
기존 TASK는 변경하지 않는다. 상세: [개발 Phase 기준](standards/reference/backend-phase-flow.md).

역할별 메인·보조 스킬은 [역할 스킬 정책](standards/reference/role-skills.md)으로 선택한다.
기획은 brainstorming/writing-plans와 drawio, 개발은 TDD/디버깅과 graphify,
QA·릴리스는 완료 검증 절차를 사용한다. 현재 세션의 노출 여부를 확인하고 없으면
명시적으로 대체한다. 실제 사용·미사용 사유는 역할 산출물의 Skill Usage에 남긴다.
자동 설치나 글로벌 설정 변경은 하지 않으며 이 기록은 자동 호출 telemetry와 구분된다.

2026-09-15 설치 보완: `service-a`에 Ponytail을 관리 패키지로 Claude/Codex 양쪽에
활성화하고, 기존 Claude 설치에서 graphify 및 역할 매핑에 필요한 Superpowers
스킬 8개를 Codex `.agents/skills`에 추가했다. 기존 Claude 플러그인은 유지한다.
Ponytail은 backend 보조·lite로 사용하며 테스트 축소 지침보다 플랫폼 정책이 우선한다.
복사 설치한 외부 스킬은 unmanaged이며 플랫폼 `skill remove` 대상이 아니다.

target 프로젝트에 [graphify](https://github.com/safishamsi/graphify) 를 적용하면 역할 실행이 소스를 통째로 읽는 대신 그래프를 먼저 질의한다. 플랫폼은 `graphify-out/graph.json` 존재를 wrapper 컨텍스트에 메타데이터로 알리고(본문 미주입), 역할 원본이 `graphify query/explain/affected` 를 먼저 쓰도록 지시한다.

```bash
uv tool install graphifyy                                   # 1회
cd <target> && graphify install --project --platform claude && graphify install --project --platform codex
graphify extract . --code-only && graphify cluster-only . --no-viz   # 로컬 AST, API 키 불필요
graphify hook install                                       # post-commit/post-checkout 자동 갱신
printf 'graphify-out/\n' >> .gitignore
```

target 에 남는 것: `CLAUDE.md`/`AGENTS.md` 의 `## graphify` 절, `.claude/settings.json` PreToolUse 훅(권고, `--strict` 로 차단 가능), `.claude/skills/graphify`, `.codex/hooks.json`, `.codex/skills/graphify`. 문서(md)까지 그래프에 넣으려면 IDE 세션에서 `/graphify .`. 절감 효과는 Codex wrapper usage(`state usage --project-id <id>`)로 적용 전후를 비교한다.

## 10c. target 구조 문서 (ARCHITECTURE.md)

프로젝트마다 패키지·레이어 구조가 달라 플랫폼은 헥사곤을 강제하지 않는다. target 루트의 `ARCHITECTURE.md` 가 그 프로젝트의 Layout 과 Rules(레이어 방향, 모듈 간 허용/금지, 모델 배치, 표준과 다른 점)를 정의하고, 모든 역할이 코드를 만지기 전에 이를 읽는다. 파일·클래스·의존 현황은 문서에 적지 않고 graphify 로 확인한다(§10b).

```bash
cp templates/ARCHITECTURE.md <target>/ARCHITECTURE.md   # 헥사곤 프리셋에서 시작, 실제 구조에 맞게 수정
agent-platform-agent gate-check <feature> --agent backend   # structure.status: missing 이면 인계 차단
```

`review_run` 의 `focus=structure` 는 이 문서의 규칙 준수를 리뷰한다(기존 `hexagonal` 대체). wrapper 컨텍스트에는 존재 여부만 메타데이터로 실리고 본문은 역할이 직접 읽는다.

## 11. 평가

`evals/tasks/` 의 고정 과제 6개(small-feature, seeded-bug, broken-test, api-add, skill-remove, observation-scope)를 임시 workspace 에서 실행하고 evaluator 가 행동·변이 검사로 판정한다.

```bash
uv --directory mcp-server run python ../evals/run_task.py auto --task api-add --ai codex --repeat 3 --max-minutes 5
uv --directory mcp-server run python ../evals/summarize.py
uv --directory mcp-server run python ../evals/summarize.py --regress --baseline evals/baseline.json
```

역할 지시문 개선 후보는 harness2 방식으로도 만들 수 있다: `python ../evals/ppc.py --host <claude|gemini|copilot|codex> --role <role> --model <id> --tasks seeded-bug --max-minutes 30` (과금). 결과는 `.local/ppc/<run-id>/` 와 improvement **draft** 로 남고, 매칭 평가는 `improvement evaluate … --hosts <host>` 로 같은 호스트만 요구할 수 있다. 상세: `standards/reference/improvement-workflow.md`.

목적은 **회귀 탐지**다. 현재 기준(v4): 두 AI × 5과제 × 3회 = 30/30 통과. 표본이 작으므로 AI 간 우위를 주장하지 않는다. 절차·제한: `evals/README.md`.

## 12. 인터페이스 요약

**CLI** (`agent-platform-agent`)

| 명령 | 용도 |
|---|---|
| `new-feature <name> [--root] [--contract work-v1]` | 산출물 scaffold |
| `gate-check <name> [--root] [--agent] [--verify] [--verify-profile] [--risk-base] [--evidence]` | 게이트. 실패 시 exit 1 |
| `handoff <from> <to> <name> [--root] [--purpose] [--verify/--no-verify] [--verify-profile] [--risk-base] [--evidence]` | 인계 검증 |
| `list-artifacts <name> [--root]` | 문서 목록·status |
| `run <role> <name> [--ai auto\|claude\|codex\|gemini\|copilot] [--model] [--root] [--requirements] [--action] [--scope] [--focus] [--as-of] [--timeout-sec] [--dry-run]` | 다른 AI 로 역할 위임 실행 (명시 요청 시) |
| `project-add <path\|git-url> [--project-id] [--into] [--default]` | 대상 등록 (URL 은 첫 workspace 에 clone) |
| `project-workspace add\|remove\|list` | workspace 관리 (CLI 전용) |
| `project-migrate [--dry-run]` | `.active-project`·env 값을 레지스트리로 이전 |
| `project-register/list/use/rebind/unregister` | 프로젝트 레지스트리, 기본 타겟 전환 |
| `verify-profile approve <id> --reviewer` | 검증 정의 검토 기록 |
| `state …` | 실행 기록·복구·외부 액션 (§9) |
| `skill …` | 스킬 관리 (§10) |
| `project-publish-set <id> --target none\|confluence\|notion …` / `project-publish-show <id>` | 프로젝트별 게시 대상 |
| `publish <feature> [--root] [--dry-run]` / `publish --spec <slug> [--allow-draft] [--adopt-from]` / `publish --spec-index` | 산출물·SPEC·INDEX 게시 (명시 호출만, §5a) |
| `spec new\|list\|index\|history-add\|bootstrap [--root]` | 기능 SPEC (§5a) |
| `feature-archive <name> [--undo] [--force] [--root]` | 끝난 작업 보관 (front-matter `archived: true`) |
| `project-spec-set <id> --required true\|false` | SPEC 연결을 backend 인계 조건으로 (사용자 실행, CLI 전용) |
| `route` `graph` `experience` `observe` `doctor` `feedback` `improvement` | 라우팅 확인, 코드 그래프(§10b), 경험 라이브러리, 관측·토큰 점검·`observe usage` 리포트(§9, §9a), 진단, 피드백·지침 개선 |

**MCP 툴** (67)

| 그룹 | 툴 |
|---|---|
| 플랫폼 | `feature_scaffold` `feature_list_artifacts` `feature_gate_check` `feature_render_view` `handoff_validate` `project_init` `standards_read` `standards_list` `hello` |
| 프로젝트 | `project_register` `project_list` `project_use` `project_rebind` `project_unregister` |
| 역할 wrapper (cli: auto\|claude\|codex\|gemini\|copilot, 다른 AI 위임 시에만) | `plan_run` `backend_run` `review_run` `audit_run` `qa_run` `release_run` `investment_run` `quant_run` `investment_risk_run` |
| 실행 기록 | `run_start` `run_end` `run_heartbeat` `run_checkpoint` `run_resume` `runs_list` `review_result_record` `review_cycle_status` `usage_summary` |
| 관측 (§9a) | `observe_status` `observe_efficiency` `usage_report` `observe_collect` `observe_capture` `doctor` `otel_collector` `otel_summary` |
| 스킬 | `skill_add` `skill_list` `skill_enable` `skill_disable` `skill_remove` |
| 경험·그래프 | `experience_add` `experience_list` `graph_status` `graph_impact` |
| 기능 SPEC (§5a) | `spec_new` `spec_list` `spec_index` `spec_history_add` `spec_bootstrap` `feature_archive` |
| 연동 (선택, env 필요) | `confluence_fetch_page` `confluence_list_space` `confluence_create_page` `confluence_attach_file` `confluence_update_page` `confluence_sync_feature` / `notion_sync_feature` `publish_feature` `publish_spec` / `apidog_list_endpoints` `apidog_export_openapi` `apidog_fetch_endpoint_detail` |

**Slash commands**: `/init-project <name> <pkg> [opts]`, `/new-feature <name>`, `/gate-check <name>`, `/handoff <next-agent> <feature>`, `/retrospective <feature>`(선택, 어떤 흐름에도 강제되지 않음), `/doctor`, `/efficiency`, `/feedback`, `/improve`.

**Hooks** (`.claude/settings.json` → `scripts/hooks/platform_hook.py`): `PreToolUse`(Bash 파괴 명령 차단, 허용 범위·기본 타겟을 바꾸는 `project-*` 명령과 `.agent-projects.json` 쓰기, `observe capture on`(Bash·MCP `observe_capture(confirm=true)`)과 MCP `publish_spec(confirm=true 또는 allow_draft)` 은 사용자 확인 `ask`, graphify 우선 안내) · `PostToolUse`(Edit/Write — `.kt` ktlint, `docs/**/*.md` front-matter 경고) · `UserPromptSubmit`(시크릿 경고) · `SessionStart`(역할 본문·모델 동기화, 미설치 checkout 이면 `setup.sh` 안내) · `Stop`/`SessionEnd`(`scripts/hooks/observe_collect.py` 가 `observe collect` 를 분리 실행하고 바로 끝난다. 이 두 항목과 MCP 도구용 `PreToolUse` 항목(`observe_capture`, `publish_spec`)은 `sync_claude_settings.py` 가 생성한다). 권한(`.claude/settings.local.json`)은 `setup.sh` 또는 `python3 scripts/sync_claude_settings.py` 가 만든다.

## 13. 설정 레퍼런스 — `.agent-config.json`

| 키 | 기본 | 설명 |
|---|---|---|
| `preferred_cli` | `codex` | wrapper `cli="auto"` 의 fallback |
| `cli_models` | `{}` | 외부 CLI 모델 핀 (`release_run(model=)` 등) |
| `model_tiers` | high/mid/low × claude(`opus`/`sonnet`/`haiku`)·copilot(`claude-opus-5.5`/`claude-sonnet-5.5`/`claude-haiku-5.5`)·gemini(`auto`/`auto`/`flash-lite`), codex 미지정 | tier 별 backend 모델. `scripts/models_refresh.py` 로 로컬 카탈로그와 비교 |
| `role_tiers` | planner·backend·reviewer·security·dba·investment·quant·investment-risk high, qa·cicd·orchestrator mid | 역할 → tier. Claude subagent·Copilot agent `model:` 과 wrapper 기본 모델의 출처 |
| `host_models` | `{gemini:{}, copilot:{}}` | 선택적 역할별 핀 (`{host: {role: model}}`), tier 보다 우선. copilot 은 `.github/agents` model 에도 반영 |
| `claude_models` | 없음 (legacy) | 있으면 Claude 역할별 핀으로 tier 보다 우선 (하위 호환) |
| `verify_profiles` | platform, gradle, pytest | `{argv, cwd, timeout_sec, scope{acs}}` |
| `gate_verify_command` | `""` | legacy shell 문자열(shell-compat). 비우면 프로필만 |
| `risk_rules.paths` | auth/security/migration/Secret/api/v* | fnmatch 위험 경로 |
| `retry.verification` | `{max_attempts: 1, max_minutes: 15}` | 검증 재시도 예산 |
| `gate.evidence_enforced` / `gate.policy_enforced` | `false` | 보고 → 차단 전환 |
| `observability.enabled` | `true` | 자동 기록 on/off |
| `pricing` | 없음 → 비용 null | 모델별 단가 snapshot (`run-events.md` 참고) |
| `token_budget` | 없음 → `usage.status: unknown` | 입력 토큰 한도 `{types: {work, light, full}, roles: {<role>: n}}`. gate·handoff 경고 전용 (§9a) |
| `resume.stale_after_sec` | `600` | heartbeat 정지 판정 |

라우팅 모델 우선순위: 명시 `--model` > project role > role > `cli_models` > `host_models` > `claude_models` > `role_tiers`/`model_tiers` > CLI 기본값.

### 역할별 스킬·모델

| 역할 | 메인 스킬 | 보조 스킬(조건부) | tier | Claude | Copilot | Codex | Gemini |
|---|---|---|---|---|---|---|---|
| planner | brainstorming(불명확 시), writing-plans | graphify | high | opus | claude-opus-5.5 | CLI 기본값 | auto |
| backend | test-driven-development, systematic-debugging(버그) | executing-plans, graphify, drawio-skill, receiving-code-review, verification-before-completion | high | opus | claude-opus-5.5 | CLI 기본값 | auto |
| reviewer | reviewer.md 직접 리뷰 절차 | graphify, verification-before-completion, receiving-code-review | high | opus | claude-opus-5.5 | CLI 기본값 | auto |
| security | security.md 감사 절차 | security-scan, ai-red-team, app-pentest, graphify, verification-before-completion | high | opus | claude-opus-5.5 | CLI 기본값 | auto |
| dba | dba.md 스키마·쿼리 검토 | whodb-dba, graphify, verification-before-completion, systematic-debugging | high | opus | claude-opus-5.5 | CLI 기본값 | auto |
| investment | investment.md 근거·반대 근거 검토 | graphify, pdf-analyze, verification-before-completion | high | opus | claude-opus-5.5 | CLI 기본값 | auto |
| quant | quant.md 전문 검토 | graphify, pdf-analyze, verification-before-completion | high | opus | claude-opus-5.5 | CLI 기본값 | auto |
| investment-risk | investment-risk.md 전문 검토 | graphify, pdf-analyze, verification-before-completion | high | opus | claude-opus-5.5 | CLI 기본값 | auto |
| qa | verification-before-completion | systematic-debugging, graphify | mid | sonnet | claude-sonnet-5.5 | CLI 기본값 | auto |
| cicd | verification-before-completion | finishing-a-development-branch(점검 절차만) | mid | sonnet | claude-sonnet-5.5 | CLI 기본값 | auto |
| orchestrator | 공통 역할 라우팅(내장) | verification-before-completion | mid | sonnet | claude-sonnet-5.5 | CLI 기본값 | auto |

tier 정의(`.agent-config.json` `model_tiers`): high = opus / claude-opus-5.5 / auto, mid = sonnet / claude-sonnet-5.5 / auto,
low = haiku / claude-haiku-5.5 / flash-lite (현재 low 역할 없음). Codex 는 로컬 카탈로그에서 확인한 slug 가 없어 미지정이며
CLI 기본값(`~/.codex/config.toml` 의 `model`)을 쓴다. 스킬 원본은 `standards/reference/role-skills.md` 다.

- **직접 세션은 세션 모델을 따른다.** 대화 중인 세션이 역할을 직접 수행하면 그 세션의 모델로 실행된다. tier 는 Claude subagent(`.claude/agents` `model:`), Copilot custom agent(`.github/agents` `model:`), wrapper(`run`/`*_run`) 선택에만 적용된다.
- **별칭과 갱신:** Claude(`opus`/`sonnet`/`haiku`)와 Gemini(`auto`/`flash-lite`)는 별칭이다. 별칭은 설치된 CLI 버전에 들어 있는 모델 표로 해석되므로 CLI 를 업데이트해야 바뀐다. 스스로 최신 모델을 따라가지는 않는다. Gemini high/mid 는 `auto` 다. Gemini CLI 0.70.0 에서 `-m auto` 는 `-m` 을 주지 않은 것과 같은 CLI 기본값(요청마다 Pro/Flash 를 고르는 auto 라우팅)이다(`bundle/gemini-*.js` `resolvedModel`). preview 접근이 있으면 3.x preview 계열, 없으면 `gemini-2.5-pro` 계열로 해석되므로 계정에 따라 다르다. low 의 `flash-lite` 는 0.70.0 에서 `gemini-3.1-flash-lite`(최신 GA 접근이 있으면 `gemini-3.5-flash-lite`)다. Copilot 과 Codex 는 정확한 ID 가 필요하므로 `python3 scripts/models_refresh.py` 로 로컬 CLI 카탈로그(`copilot help config`, `codex debug models`)와 비교한다. 기본은 보고만 한다(AI 호출 없음, CLI 가 없으면 `unavailable`, 일부만 실패하거나 카탈로그가 이상하면 그 backend 만 `error`). `--write --backend copilot|codex [--tier high|mid|low]` 일 때만 고른 backend(·tier)의 `model_tiers` 값을 바꾸며, 상태가 `ok` 가 아닌 backend 는 쓰지 않는다. 그 뒤 `python3 scripts/sync_claude_settings.py --agents-only` 로 adapter 를 갱신한다.
- 역할의 tier 를 바꾸려면 `role_tiers` 만 고친다. 특정 역할만 고정하려면 `host_models.<host>.<role>`(또는 Claude 의 legacy `claude_models.<role>`)을 쓴다. 명시 `--model` 이 항상 우선이다. adapter(`.claude/agents`, `.github/agents` 의 `model:`)는 wrapper 와 같은 순서로 해석한다: `routing.roles.<role>.models.<host>` > `cli_models.<host>` > `host_models.<host>.<role>` > `claude_models.<role>`(Claude 만) > tier. 프로젝트별 route 는 wrapper 에만 적용된다. `role_tiers` 에 정의되지 않은 tier 나 모르는 역할이 있으면 sync 와 `--check` 가 오류로 끝난다.

반려 개입 임계는 설정이 아니라 `state review-status --threshold`(기본 3) 로 조회 시 지정한다.

`AGENT_PLATFORM_STATE_DB` 환경변수로 state DB 경로를 바꿀 수 있다.

## 14. 알려진 제한

- 승인(`approved`)·프로필 검토·AC 매핑은 사람이 한다. 플랫폼은 fingerprint 를 제안할 뿐 자동 승격하지 않는다.
- `policy_status`/`reviewed_hash`/커밋은 독립 검토의 증명이 아니다. 같은 저장소에서 검증기와 구현을 같은 AI 가 고칠 수 있다.
- 검증기는 코드 sandbox 가 아니다. build script 는 현재 프로세스 권한으로 실행된다.
- state usage는 직접 세션의 토큰을 포함하지 않는다. 직접 세션의 로그 기반 토큰은 LLM 조회 화면에서 확인한다. Codex wrapper는 `--json`의 확인된 필드만 집계한다.
- 자동 재개·원격 관측 서비스 운영·Git 스킬 설치·분산 실행은 범위 밖. 로컬 LLM 조회 화면은 `observe serve`로 제공한다.
- work 계약의 위험 검사는 프로젝트가 **git 작업 트리 루트**여야 하고 `risk_rules.paths` 가 필요하다(없으면 `unverified` → 선언 항목 실패).
- 기본 gate 는 OpenAPI 문법·Mermaid 렌더링을 검증하지 않는다.

## 15. Reference

`standards/reference/` — `getting-started.md` `setup.md` `mcp-tools.md` `role-skills.md` `harness2-usage.md` `evidence-gates.md` `run-recovery.md` `run-events.md` `observability-otel.md` `skill-management.md` `backend-capabilities.md` `backend-phase-flow.md` `cicd-release-policy.md` `apidog-integration.md` `confluence-integration.md` `notion-integration.md` `evolution-closeout.md` · `workflows/feature-flow.md` `hotfix-flow.md` · `evals/README.md`

## License

Internal use. 팀 표준에 맞춰 수정·확장한다.


## 투자 리서치 에이전트 (`investment`)

종목·시장·전략의 출처와 반대 근거, 백테스트의 시점·비용·체결 한계를 검토하고
`docs/<type>/<name>/INVESTMENT-REPORT.md`를 작성한다. 개발 제안은 planner에 전달한다.
[역할 지침](standards/agents/investment.md), [보고서 템플릿](templates/INVESTMENT-REPORT.md),
[투자 개발 기준](standards/reference/investment-development.md)을 함께 사용한다.

현재 세션에 바로 요청할 수 있다:

```text
investment 역할로 research/strategy-review를 검토해줘.
root는 /path/to/my-stock, 기준일은 2026-09-23.
현재 전략과 백테스트의 근거·반대 근거·시점 누출 가능성을 조사하고 개발 인수 기준을 작성해줘.
```

다른 CLI에 명시적으로 위임할 때만 아래 wrapper를 사용한다. `apa`는 앞서 설정한 CLI 별칭이다.
`--root`는 허용된 경로 또는 등록된 project_id이고 `my-stock` ID는 등록된 경우에 사용한다.

```bash
apa new-feature research/strategy-review --root my-stock
apa run investment research/strategy-review --root my-stock --as-of 2026-09-23 --requirements "전략 근거와 백테스트 시점·비용·체결 검토" --dry-run
# 명시적으로 실행하려면 위 명령에서 --dry-run을 제거한다.
```

기존 작업 폴더라면 new-feature를 반복하지 않는다. 기본 scaffold는 PRD/TASK를 생성하며,
투자 보고서는 investment 실행이 추가한다. 직접 세션은 보고서만 작성할 수도 있다.
MCP는 `investment_run(feature, requirements, as_of, root=...)`를 제공한다.
wrapper는 read-only sandbox로 분석하고 부모 프로세스가 보고서를 저장한다.
Claude adapter는 파일 조회·보고서 작성·웹 조회 도구를 사용하며 Bash와 주문 도구를 등록하지 않는다.

보고서는 항상 draft에서 시작한다. 형식 검사는 금융 주장의 진위를 검증하지 않으며
READY도 거래 승인이 아니다. 조회 도구·자료가 없으면 INSUFFICIENT/ERROR로 기록한다.
제품 코드 변경·브로커 주문·자동 실거래 전환은 이 역할의 범위에 포함되지 않는다.
기존 planner/backend/reviewer/security/qa 흐름에 투자 보고서를 필수로 강제하지 않는다.

### 전략 검증과 투자 위험 역할

| 역할 | 산출물 | 책임 |
|---|---|---|
| `investment` | `INVESTMENT-REPORT.md` | 투자 가설·출처·반대 근거 |
| `quant` | `QUANT-REPORT.md` | 전략 명세·통계·백테스트 타당성 |
| `investment-risk` | `INVESTMENT-RISK.md` | 노출·손실 시나리오·위험 통제 |

`INVESTMENT-REPORT`·`QUANT-REPORT`는 백테스트 검증 항목에 **평가 구간 길이·포함 레짐 수·
구간 선택 근거**를 요구한다. 선택 근거가 없으면 결과를 한계로 표시하고 짧거나 단일 레짐
구간의 성과를 일반화하지 않는다. 외부 연구를 인용할 때는 평가 구간·표본·기준선·비용 가정을
함께 적고, 본문과 표가 다르면 단위·각주·정정본을 확인한 뒤 미해결 불일치를 표시한다
(`standards/reference/investment-development.md`).

세 역할은 같은 target 작업 폴더를 사용하며 결과를 planner에 전달한다.
`quant`는 qa의 테스트 실행을, `investment-risk`는 security의 소프트웨어 보안 감사를 대체하지 않는다.
CLI는 `run quant` / `run investment-risk`, MCP는 `quant_run` / `investment_risk_run`이며
investment와 동일하게 `requirements`·`as_of`·`root`를 받는다.
[my-stock 실행 요청문과 연결 절차](standards/reference/my-stock-investment-workflow.md)를 참고한다.


### ECC 기반 추가 스킬

agent-platform 프로젝트에는 `skill-stocktake`, `search-first`, `security-scan`,
`continuous-learning-v2`, `eval-harness`, `iterative-retrieval` 6개가 관리 패키지로
추가돼 있다. 패키지 원본은 `skills/packages/`만 git 에 두고, Claude용 `.claude/skills/`와
Codex용 `.agents/skills/`는 `scripts/setup.sh`가 생성한다(gitignore). 글로벌 설정이나 다른 프로젝트는 변경하지 않는다.

### 플랫폼 자체 스킬

`ai-red-team`과 `app-pentest`는 security 역할의 모의 해킹 보조로 플랫폼에서 직접
작성했다(같은 3개 위치에 배치). `ai-red-team`은 플랫폼 자체(에이전트·MCP·hook·도구
권한)를 적대적으로 검증하는 `security-scan`의 능동 대응판이고, `app-pentest`는 대상
백엔드 앱을 OWASP 관점으로 침투 테스트한다. 둘 다 능동 테스트는 사용자가 서면 승인한
스코프·스테이징에서만, payload 레시피가 아니라 절차·증거·조치 중심으로 수행한다.
예: `security로 app-pentest 써서 payment-cancel 침투 테스트해줘`,
`ai-red-team으로 플랫폼 프롬프트 인젝션 점검해줘`.

`pdf-analyze`는 기존 PDF의 **내용 분석**용으로 플랫폼에서 직접 작성했다(같은 3개
위치에 배치). 논문·리포트·공시 PDF를 읽고 근거를 뽑을 때 쓴다. PDF 병합·분할·폼
작성 등 **조작**은 해당 환경에서 사용할 수 있는 별도 PDF 도구·스킬을 사용한다.
기존 추출 도구를 우선 사용하고, 필요하고 허용된 경우에만 pypdf를 임시 venv에 설치한다.
저장소에 포함된 native 사본이며 managed registry 활성화나 실제 수행 성공을 뜻하지 않는다.
예: `docs/research 의 pdf 분석해줘`.

`api-flow-page`는 API 하나의 서비스 로직을 **플로우차트 + 단계별 아키텍처 구성도** 페이지로 만드는 스킬이다(플랫폼
직접 작성, drawio-skill 의존). 같은 아키텍처 그림을 단계마다 다시 그려 그 단계가 다루는 구성요소만 주황으로, 아직
지나지 않은 부분은 회색 점선으로 보여 준다. 사용자가 요청할 때만 만들고, 원본(`model.json`, `*.drawio`, `page.md`)은
대상 프로젝트의 `docs/specs/<slug>/flow/` 에 둔다. Confluence 페이지는 게시 결과물이다.
`python3 skills/packages/api-flow-page/scripts/stepframes.py model.json -o flow/ --page flow/page.md` 로 그림과 본문 뼈대를
만든다. 새로 추가된 패키지는 `apa skill enable api-flow-page <project_id>`(또는 `scripts/setup.sh`)로 켠다.
예: `주문 생성 API 서비스 흐름 페이지 만들어줘`, `api-flow-page로 인증서 발급 API 흐름 그려줘`.

Codex에서는 다음 턴부터 새 스킬을 확인할 수 있다. 기존 Claude 세션에서 보이지 않으면
새 세션을 시작한다. 예: `search-first로 도입 대안 비교해줘`,
`skill-stocktake로 프로젝트 스킬 점검해줘`, `security-scan으로 hook 설정 검토해줘`.

ECC 원본을 플랫폼 정책에 맞춘 수정본(`ecc-e482e57-platform.1`)으로,
각 패키지에 고정 커밋·원본 해시·MIT 라이선스·변경 범위를 기록한다.
continuous-learning-v2는 명시적 피드백의 학습 후보 작성 절차이며 자동 학습 daemon은 아니다.
security-scan은 수동 점검을 제공하고 AgentShield는 선택 도구로 별도 설치하지 않았다.
역할별 조건은 [Role Skill Policy](standards/reference/role-skills.md)를 따른다.

```bash
uv --directory mcp-server run agent-platform-agent skill list --project-id agent-platform
```


### 수집 진단과 명시적 피드백

```bash
uv --directory mcp-server run agent-platform-agent doctor --root "$PWD"
uv --directory mcp-server run agent-platform-agent observe status --root "$PWD"
# summary JSON을 stdin으로 전달 (대화 전체가 아닌 선택한 피드백)
uv --directory mcp-server run agent-platform-agent feedback add --root "$PWD" --source-kind manual --kind correction < feedback.json
uv --directory mcp-server run agent-platform-agent feedback list --root "$PWD"
uv --directory mcp-server run agent-platform-agent feedback show FEEDBACK_ID --root "$PWD"
uv --directory mcp-server run agent-platform-agent feedback purge --root "$PWD"
```

`doctor`는 hook 설정과 실제 실행을 구분하고 backend별 최근 기록 및 수집 heartbeat를
표시한다. `observed`는 최근 polling 증거이며 현재 세션 수집 완료를 보증하지 않는다.
피드백 본문은 별도 `.local/learning.db`에 30일 보관하며 state export에는 포함하지 않는다.
Claude에는 `/doctor`, `/feedback` 진입점이 있고 Codex에서도 같은 CLI를 사용할 수 있다.
규칙 자동 수정이나 학습 daemon은 실행하지 않는다. 업데이트 후 기존 조회 서버는 재시작한다.
Claude SessionStart는 agent adapter만 동기화하며 오류를 경고로 표시한다.
[계약·보관·한계](standards/reference/feedback-observation.md)를 참고한다.

### 경험 라이브러리 (harness2)

역할이 handoff 직전에 근거 파일이 있는 교훈(cue/lesson/evidence)을 대상 프로젝트의 `docs/experience/<role>/` 에 draft 로 남긴다. 승인한 항목만 `INDEX.md` 에 모이고, 다음 작업의 같은 역할이 시작할 때 읽는다. `handoff_validate` 는 기록이 없으면 경고만 한다.

```bash
apa experience add --root . --role backend --feature fix/login-bug < lesson.json
#  lesson.json: {"cue":"...","lesson":"...","evidence_note":"...","evidence":["docs/fix/login-bug/REVIEW.md"],"source_handoff":"reviewer->backend"}
apa experience list --root . --status draft
apa experience approve backend/fix__login-bug__1 --root .
apa experience reject backend/fix__login-bug__2 --root . --reason "재현 안 됨"
apa experience promote --root <platform> --entry /path/a::backend/fix__x__1 /path/b::backend/features__y__2
```

전체 사용법(호스트 선택·경험 라이브러리·PPC): [standards/reference/harness2-usage.md](standards/reference/harness2-usage.md)

항목당 4KB·역할당 approved 30개 상한, 근거 파일 실존·비밀 패턴 검사. `promote` 는 서로 다른 프로젝트 2곳 이상의 approved 교훈을 feedback 으로 묶고, 이후 `improvement propose` 로 `standards/agents/<role>.md` 개선 후보를 만든다. 자동 승인·커밋은 없다.

### 피드백을 지침 개선으로 연결

`improvement propose/list/show/evaluate/review/apply/revert`로 선택한 피드백에서
개선 후보를 만들고, Claude/Codex 기존·후보 지침을 각각 3회 이상 평가한 뒤
명시적 검토를 거쳐 적용할 수 있다. 모든 명령에 `--root`가 필요하며 후보 JSON은
`trigger`, `action`, `target`, `replacement`를 받는다.

```bash
uv --directory mcp-server run agent-platform-agent improvement list --root "$PWD"
uv --directory mcp-server run agent-platform-agent improvement show CANDIDATE_ID --root "$PWD"
uv --directory mcp-server run agent-platform-agent improvement apply CANDIDATE_ID --root "$PWD" --dry-run
```

적용 대상은 이 플랫폼의 `standards/agents/*.md`, `standards/reference/*.md`로
제한한다. 평가 통과가 자동 승인은 아니며 원본·평가 기록 변경과 근거 소실은
적용을 차단한다. 되돌리기는 이후 사용자 수정이 없을 때만 가능하다.
Claude `/improve`와 양쪽 backend 공통 CLI의
[전체 절차·평가 한계·중단 복구](standards/reference/improvement-workflow.md)를 참고한다.
state DB schema 7 업데이트 후 기존 관측 서버를 재시작해야 한다.

### 토큰 사용량 점검과 맥락 절약

```bash
uv --directory mcp-server run agent-platform-agent observe efficiency --root "$PWD"
```

최근 전역 500개 기록 중 해당 프로젝트 표본을 backend·모델·수집 경로별로 요약한다.
입력·출력·캐시 토큰의 확인된 합계와 누락 건수, 실패/중단 기록 수, 그룹별 입력 사용량 상위
실행을 제공한다. 조회 화면의 **토큰 사용량과 점검할 실행**에서도 최근 표시 표본의
요약과 상위 실행을 확인할 수 있다. 검색 필터는 실행 목록에만 적용되며 요약은 로드된
표본 전체 기준이다. native/wrapper 중복 가능성과 backend별 토큰 정의 차이 때문에
전체 합계·캐시 적중률·절감률은 추정하지 않는다. 재시도 비용과 승인 완료 업무당
비용은 아직 업무 연결이 필요하며 이번 요약에 포함하지 않는다.

Claude `/efficiency`는 이 결과를 보고 기존 graphify/iterative-retrieval 등에서
필요한 맥락과 스킬만 선택하도록 안내한다. SessionStart의 startup 이벤트에만 짧은
안내를 추가하고 resume/compact에는 반복하지 않는다. 추가 LLM 호출은 없다.
[Claude 공식 hook 계약](https://code.claude.com/docs/en/hooks#sessionstart)을 따른
handler 테스트를 수행했으며 실제 native hook 호출 검증과 토큰 절감 효과 측정은 별도다.
Codex에서는 같은 `observe efficiency` CLI와 기존 스킬을 사용한다.


### 역할별 CLI·모델 선택

각 역할 실행에서 `--ai auto|claude|codex|gemini|copilot`와 `--model`을 선택할 수 있다.
기본 `auto`는 프로젝트별 역할 설정 → 공통 역할 설정 → preferred_cli 순서로 선택한다.
명시적 선택이 기본값보다 우선하지만 허용 backend·모델 정책은 항상 적용한다.

```bash
uv --directory mcp-server run agent-platform-agent route reviewer --root "$PWD" --ai claude --model sonnet
uv --directory mcp-server run agent-platform-agent run reviewer FEATURE --root "$PWD" --ai claude --model sonnet --dry-run
```

`route`는 모델 호출 없이 선택 결과·이유를 보여준다. 모든 역할 MCP 도구에도 `model`을
전달할 수 있다. 관측에는 요청한 모델과 선택 이유를 기록하며 실제 모델 확인과 구분한다.
자동 장애 전환·재시도·최적 모델 추천은 수행하지 않는다.
[설정·권한·실행 계약](standards/reference/backend-model-routing.md)을 참고한다.
