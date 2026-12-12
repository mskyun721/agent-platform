# Role Skill Policy

역할 시작 시 아래 매핑에서 해당 역할 행만 보고 메인(작업 절차)과 보조(특정 작업 도구)를 고른다.
사용자 요청 범위, 승인된 계약, 플랫폼 정책과 실행 환경 권한이 스킬보다 우선한다.

## 역할 매핑

모든 역할 공통: 코드 탐색·영향 분석은 graphify, 완료 선언 전에는 verification-before-completion.
메인이 "역할 절차"인 역할은 `standards/agents/<role>.md` 의 절차가 메인이다.

| 역할 | 메인 | 보조와 적용 조건 |
|---|---|---|
| orchestrator | 역할 절차 | 요청된 스킬 정리는 skill-stocktake; 명시적 회고·학습 요청은 continuous-learning-v2 |
| investment | 역할 절차 | 논문·공시 PDF 분석은 pdf-analyze; 기준은 standards/reference/investment-development.md |
| planner | 요구사항이 불명확하면 brainstorming, 계획 작성에는 writing-plans | 서비스 흐름은 PRD §6 텍스트/mermaid(drawio-skill 미사용); 소속 기능 제안은 플랫폼 CLI `spec list`(스킬 아님); 새 의존성·통합 도입 전 search-first; 지침·스킬 변경 전후 효과 평가는 eval-harness |
| backend | 기능 구현은 test-driven-development, 버그/실패 재현은 systematic-debugging | 승인 계획 실행은 executing-plans; 흐름 수정은 drawio-skill; 리뷰 대응은 receiving-code-review; 단순화는 ponytail(lite); 새 의존성·통합 도입 전 search-first |
| reviewer | 역할 절차 | 리뷰 피드백 검토 시 receiving-code-review. requesting-code-review 는 리뷰 요청 절차이므로 메인으로 쓰지 않는다. 요청된 스킬 정리는 skill-stocktake; 명시적 회고·학습 요청은 continuous-learning-v2 |
| security | 역할 절차 | 플랫폼 설정 정적 리뷰는 security-scan; 플랫폼 자체 능동 적대 검증은 ai-red-team; 대상 앱 침투 테스트는 app-pentest |
| dba | 역할 절차 | 실측(Workflow 3)은 whodb-dba; 실패 재현은 systematic-debugging |
| qa | verification-before-completion | 실패 분석은 systematic-debugging; standards/api-contract.md와 standards/test-policy.md로 실제 통합 검증; 지침·스킬 변경 전후 효과 평가는 eval-harness |
| cicd | verification-before-completion | 릴리스 준비에 finishing-a-development-branch의 점검 절차만 사용; SPEC 반영은 플랫폼 CLI `spec history-add`·`spec index`(스킬 아님), 머지 후 게시는 사용자 확인 |
| 역할 무관 | - | 사용자가 요청한 다이어그램은 drawio-skill; API 서비스 흐름 페이지는 api-flow-page; 맥락이 부족하면 iterative-retrieval |

Superpowers 스킬의 호출 namespace 는 현재 backend 가 공개한 이름을 쓴다(예: superpowers:brainstorming).

## 선택과 실행

1. 매핑의 조건에 해당하는 스킬만 고른다. 단순 질문, 문서 수정, 승인된 계획의 일부 실행에 전체
   brainstorming/TDD 흐름을 강제하지 않는다.
2. 네이티브 스킬 호출이 되면 그것을 쓴다. 안 되면 접근 가능한 SKILL.md 를 직접 읽고 필요한 절차만 수행하되
   manual 로 기록한다. 플랫폼 관리 스킬의 설치 상태는 `skill list --project-id` 로 본다(외부 플러그인은 포함하지 않음).
   특정 사용자 홈·캐시 경로를 실행 경로로 하드코딩하지 않는다.
3. 사용할 수 없으면 unavailable 과 이유를 남기고 역할 절차로 대체한다. 사용자가 지정한 필수 스킬이거나 대체할 수
   없는 검증 도구라면 blocked 로 알리고 설치·활성화 승인을 요청한다.
4. 설치·활성화·설명 읽기는 사용이 아니다. 절차를 실제로 수행한 것만 used 로 기록하고, 대체 실행을 원래 스킬의
   성공으로 보고하지 않는다.
5. 스킬이 실패하거나 꺼져 있어도 공통 정책과 필수 테스트·보안 검토는 그대로 수행한다.
6. 스킬이 제안해도 설치, 재위임, 승인 범위 밖의 외부 액션을 자동 실행하지 않는다.

## 도구별 조건

- ponytail: 기존 코드·표준 라이브러리 재사용과 불필요한 추상화 억제에만 쓴다. 승인된 요구사항, 필수 단위/통합
  테스트, 보안·예외 처리·API 계약·실행 증거는 줄이지 않는다. 스킬의 self-check 권장이나 출력 길이 제한은
  플랫폼 테스트·산출물 계약을 대체하지 않는다.
- drawio-skill: 이미 있는 FLOW.drawio 의 수정·검사·텍스트 뷰 변환과, 사용자가 요청한 다이어그램의 신규 작성에 사용한다.
  기획·구현 흐름에서 FLOW.drawio 를 자동으로 새로 만들지는 않는다(planner 는 PRD §6 텍스트/mermaid). Claude/Codex의
  프로젝트 스킬 또는 플랫폼 관리 패키지를 확인한다. 실제 validate 결과를 남긴다.
  다이어그램(아키텍처·리소스·FLOW 등)을 그리거나 고칠 때는 항상 다음 선 규칙을 지키고, 렌더 이미지를 직접
  확인해 위반이 없을 때만 게시한다: 선(엣지)은 글자·아이콘·다른 도형·상자(그룹) 테두리와 겹치지 않는다.
  엣지는 직교(orthogonal)에 exit/entry 지점과 waypoint 를 명시하고, 선끼리의 불필요한 교차·중첩을 피한다.
  그룹 경계를 넘는 선의 라벨은 경계와 아이콘 사이 구간에 둔다. 선이 라벨을 가리면 라벨이나 경로를 옮긴다.
- api-flow-page: 사용자가 특정 API 의 서비스 로직을 "플로우차트 + 단계별 아키텍처 구성도" 형식으로 요청할 때만 쓴다
  (역할 무관, 자동 실행 없음). 실제 코드 경로를 graphify 로 확인해 단계를 나누고, `model.json` 하나에서 완성 구성도·
  플로우차트·단계별 그림(그 단계가 다루는 부분만 주황, 아직 지나지 않은 부분은 회색 점선)을 `stepframes.py` 로 만든다.
  원본은 `{TARGET_PROJECT}/docs/specs/<slug>/flow/`(`model.json`, `*.drawio`, `page.md`)에 두고 Confluence 는 게시 결과물로
  취급한다. `stepframes.py --check` 와 drawio-skill `validate.py` 결과, 렌더로 직접 본 그림을 보고에 남긴다.
  drawio-skill 에 의존한다. 게시는 standards/reference/confluence-integration.md 의 "API 서비스 흐름 페이지"를 따른다.
- graphify: 스킬이 노출되지 않아도 CLI 는 직접 쓸 수 있다(manual 로 기록). 그래프가 없거나 오래됐으면 직접 코드
  확인으로 대체한다. 그래프 생성·갱신은 대상 경로 쓰기 권한과 요청 범위를 확인한 뒤 실행한다.
- Superpowers: brainstorming과 writing-plans는 기존 PRD(§6 흐름)/TASK/WORK/API-SPEC
  계약을 사용한다. 별도의 docs/superpowers 산출물 체계를 만들지 않는다.
  executing-plans는 승인된 범위만 실행하며 기능별 순수 로직 500라인 제한을 지킨다.
  worktree 생성, dispatching-parallel-agents, subagent-driven-development,
  requesting-code-review의 위임은 별도 사용자 지시 없이 자동 실행하지 않는다.
  finishing-a-development-branch가 제안해도 push/PR/merge/deploy/브랜치 삭제는
  승인 범위를 넘어 수행하지 않는다. wrapper 안에서는 재위임하지 않는다.
- whodb-dba: 연결은 staging·Testcontainers 만, read-only 로 쓴다. 접속 정보는 환경 변수·키링으로만 받는다.
- ai-red-team(대상: agent-platform 자체)·app-pentest(대상: 등록된 TARGET_PROJECT 의 실행 중 앱): 사용자가 서면
  승인한 스코프와 스테이징에서만 수행한다. 운영 환경·제3자 시스템 금지, 실제 비밀값 미반출, 작동 exploit/payload
  전문 미저장. 권한·프롬프트·설정·코드 변경을 자동 적용하지 않는다(ai-red-team 은 발견·권장까지, app-pentest 의
  코드 수정은 backend 몫). 미해결 Critical/High 는 반려 보고한다. 결과는 `SECURITY-AUDIT.md` 에 통합하고
  (app-pentest 는 Penetration Test 섹션), 쿼리·마이그레이션 발견은 dba 로 넘긴다.
- search-first·skill-stocktake·security-scan·continuous-learning-v2·eval-harness·iterative-retrieval: 조건부 보조
  스킬이다. 자동 설치·자동 삭제·자동 위임·background 실행을 하지 않는다. iterative-retrieval 은 graphify 를 먼저
  쓰고 기본 최대 3회 탐색한다. 학습 후보는 현재 작업 문서에 기록하며 검토 전에 규칙으로 적용하지 않는다.
- Apidog 은 선택 실행 도구이며 단위·실제 DB 통합 테스트를 대체하지 않는다.

## 사용 기록

기존 역할 산출물에 `## Skill Usage` 표를 추가한다. 메인 후보와 이번 작업에 해당하는 보조 후보만 적는다.

| skill | tier | mode | version | status | reason / evidence |
|---|---|---|---|---|---|
| <실제 이름> | main / auxiliary | native / manual / fallback | <확인값 또는 unknown> | selected / used / skipped / unavailable / failed | <선택·미사용 이유 또는 수행 단계·명령·결과> |

- planning-only/dry-run 에서는 selected 만 기록한다.
- used 는 절차를 실제 수행했다는 뜻이며 테스트 성공이나 사람 승인이 아니다.
- 시크릿·원문 프롬프트·코드를 기록하지 않는다. 이 표는 에이전트의 실행 보고이며 자동 수집 telemetry 가 아니다.

## 읽기 범위와 관측

- 각 역할 원본의 `# Read Scope` 표가 스킬보다 먼저 적용된다. 스킬은 읽기 범위를 넓히는 근거가 아니다.
  최소 범위 밖을 읽을 때는 graphify(`graphify affected`)나 iterative-retrieval 로 찾은 근거를 산출물에 적는다.
  보관(`archived: true`) 작업 폴더는 스킬이 제안해도 읽지 않는다.
- 토큰 점검 요청은 `observe efficiency --root <explicit-root>` 로 기존 관측 표본을 먼저 본다. 입력 사용량이 큰
  실행은 조사 후보이며 낭비로 단정하지 않는다. 절감 효과는 같은 업무·평가 조건에서 품질·사용량·사용자 개입을
  함께 비교해야 한다.
