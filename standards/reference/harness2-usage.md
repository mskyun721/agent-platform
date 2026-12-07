# harness2 기능 사용법

google-research/harness2 개념을 도입한 두 기능의 실사용 안내다.

| 기능 | 무엇을 하나 | 과금 |
|---|---|---|
| 호스트 동등 지원 | Claude Code·Gemini CLI·Copilot CLI 중 하나로 전체 흐름을 단독 수행 | 평소 사용과 같음 |
| 경험 라이브러리 | handoff 직전 근거 있는 교훈을 draft로 기록 → 승인한 것만 다음 작업에서 참고 | 없음 (파일 기록) |

아래 `apa`는 다음 별칭이다.

```bash
alias apa='uv --directory /ABS/PATH/agent-platform/mcp-server run agent-platform-agent'
```

---

## 1. 호스트 선택 (Claude / Gemini / Copilot)

AI를 역할별로 섞지 않고, **한 AI로 기획→개발→리뷰→QA 전체 흐름**을 수행하는 방식이다.

### 1.1 준비

| 호스트 | 설치 | 인증 |
|---|---|---|
| Claude Code | `claude` | Claude 계정 |
| Gemini CLI | `npm i -g @google/gemini-cli` | 첫 실행 시 Google 로그인 또는 `GEMINI_API_KEY` 환경변수 |
| Copilot CLI | `npm i -g @github/copilot` | 첫 실행 시 `/login` (Copilot 구독이 있는 GitHub 계정) |

- 인증은 각 CLI가 직접 관리한다. 플랫폼은 인증 파일을 읽거나 저장하지 않는다.
- API 키는 셸 환경변수나 각 CLI의 사용자 설정(`~/.gemini/` 등, repo 밖)에만 둔다. repo 안 파일에 넣지 않는다.

설치 상태 확인:

```bash
apa doctor --root .        # hosts 섹션: 설치 여부·버전·adapter 파일·관측 지원
gemini mcp list            # agent-platform 이 Connected 인지
```

`doctor`는 파일 존재만 확인한다. 실제 로드 여부는 CLI 안에서 확인한다.

### 1.2 실행

플랫폼 루트에서 원하는 CLI를 연다.

```bash
cd /ABS/PATH/agent-platform
claude      # 또는 gemini, copilot
```

그 다음은 호스트와 무관하게 같은 방식으로 요청한다.

```text
> /new-feature payment-cancel
> planner 로 payment-cancel PRD/TASK 작성해줘
> backend 로 payment-cancel 구현해줘
> reviewer 로 payment-cancel 리뷰해줘
> /gate-check payment-cancel
> /handoff qa payment-cancel
```

| 호스트 | 공통 지시문 | MCP 서버 | 역할·커맨드 |
|---|---|---|---|
| Claude | `CLAUDE.md` → `AGENTS.md` | `.mcp.json` | `.claude/agents/`, `.claude/commands/` |
| Gemini | `GEMINI.md` → `@AGENTS.md` | `.gemini/settings.json` | `.gemini/commands/*.toml` (`/handoff`, `/gate-check` …) |
| Copilot | `AGENTS.md` | `.mcp.json` | `.github/agents/<role>.agent.md` (`/agent`로 선택) |

### 1.3 wrapper로 다른 AI에 위임

현재 세션은 그대로 두고 한 역할만 다른 CLI로 실행할 때 쓴다.

```bash
apa route reviewer --root . --ai gemini                      # 어떤 모델로 갈지 미리보기
apa run reviewer FEATURE --root "$PWD" --ai gemini --dry-run
apa run reviewer FEATURE --root "$PWD" --ai copilot
```

- Gemini/Copilot wrapper 산출물도 `status: draft`로 남는다.
- 리뷰 계열은 읽기 전용으로 실행된다. Gemini는 `plan` 모드이고, Copilot은 쓰기와 셸을 금지한다.
- Gemini/Copilot은 세션 관측(transcript 수집)과 hook을 지원하지 않는다. Copilot은 토큰 사용량도 `unavailable`로 기록된다.

### 1.4 호스트별 모델 고정

`.agent-config.json`:

```json
"host_models": {
  "gemini":  {"reviewer": "<gemini 모델 ID 또는 pro>"},
  "copilot": {"backend": "<copilot 모델 ID>"}
}
```

라우팅 우선순위: 명시 `--model` > project_role > role > `cli_models` > `host_models` > `claude_models` > `role_tiers`/`model_tiers` > CLI 기본값.
기본 모델은 `role_tiers`·`model_tiers`(backend-model-routing.md 의 역할별 표)에서 오며 `host_models` 는 역할별 예외 핀이다.
Copilot은 이 값이 `.github/agents/<role>.agent.md`의 `model`에도 반영된다(아래 동기화 후).

### 1.5 adapter 동기화

`GEMINI.md`, `.gemini/`, `.github/agents/`는 생성 파일이라 직접 고치지 않는다.
원본(`standards/agents/*.md`, `.claude/commands/*.md`, `.mcp.json`, `.agent-config.json`)을 고친 뒤:

```bash
python3 scripts/sync_claude_settings.py --agents-only   # Claude adapter + 위 호스트 파일까지
python3 scripts/sync_hosts.py --check                   # drift 시 exit 1
```

---

## 2. 경험 라이브러리

역할이 작업 중 **근거 파일로 확인된** 교훈을 남기고, 사람이 승인한 것만 다음 작업의 같은 역할이 읽는다.

### 2.1 흐름

```text
역할 작업 → handoff 직전 experience_add (draft)
         → 사람이 list/show 로 검토 → approve 또는 reject
         → approved 만 docs/experience/<role>/INDEX.md 에 모임
         → 다음 작업에서 같은 역할이 시작할 때 INDEX.md 를 읽음
```

- 저장 위치: `{TARGET_PROJECT}/docs/experience/<role>/<type>__<name>__<n>.md`. Git으로 관리한다.
- 역할은 handoff 직전에 교훈 0~3개를 자동으로 기록한다(MCP `experience_add`).
- 근거가 없으면 기록하지 않는 것이 정상이다.
- `handoff_validate`는 기록이 없으면 `experience: none recorded for <role>` 경고만 남기고 handoff를 막지 않는다.

### 2.2 직접 기록

```bash
apa experience add --root . --role backend --feature fix/login-bug < lesson.json
```

`lesson.json`:

```json
{
  "cue": "토큰 만료 직후 재시도 요청이 들어오는 경우",
  "lesson": "만료 판정과 재발급을 같은 트랜잭션 경계에서 검증하는 테스트를 먼저 추가한다",
  "evidence_note": "리뷰 반려 사유가 경계 테스트 누락이었다",
  "evidence": ["docs/fix/login-bug/REVIEW.md"],
  "source_handoff": "reviewer->backend"
}
```

검증 규칙 (위반 시 거부):

| 항목 | 제한 |
|---|---|
| 크기 | 항목당 4KB 이하 |
| 승인 개수 | 역할당 approved 30개 이하 |
| 근거 | 프로젝트 안 실존 파일 1~10개. 절대경로·`..`·symlink 금지 |
| 내용 | 비밀값 패턴, `#` 헤딩, `---`, `evidence_note`의 목록 줄 금지 |

### 2.3 검토·승인

```bash
apa experience list --root . --status draft             # 메타데이터 목록
apa experience show backend/fix__login-bug__1 --root .  # 본문 확인
apa experience approve backend/fix__login-bug__1 --root .
apa experience reject  backend/fix__login-bug__2 --root . --reason "재현 안 됨"
```

자동 승인은 없다. 승인·반려는 사용자나 담당 역할이 명시적으로 결정한다.

### 2.4 플랫폼 지침으로 반영

서로 다른 프로젝트 2곳 이상에서 같은 교훈이 approved 되었으면 사람이 검토해 `standards/agents/<role>.md`를 직접 고친다. 자동 승격 도구는 없다.

---

## 3. 추천 순서

1. 사용할 호스트를 하나 정하고 `apa doctor --root .`로 확인한다.
2. 그 호스트로 실제 기능 몇 개를 끝까지 진행한다. handoff마다 `experience list --status draft`를 확인한다.
3. 근거가 확실한 교훈만 approve한다.
4. 여러 프로젝트에서 반복된 approved 교훈은 검토 후 역할 지침에 직접 반영한다.
