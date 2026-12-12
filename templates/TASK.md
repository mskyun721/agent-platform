---
agent: planner
feature: <feature-name>
status: draft
created: YYYY-MM-DD
updated: YYYY-MM-DD
links:
  prd: docs/features/<feature-name>/PRD.md
---

# TASK: <기능명>

> PRD를 구현 단위로 분해한 **backend 실행 문서**.
> 사람 검토 대상은 PRD 검토 요청·PRD §6 흐름·API-SPEC, 이 문서는 Phase 요약 표만.

## Phase 요약
| Phase | 범위 (endpoint 또는 기능 단위) | 로직 라인(예상/실측) | 상태 | commit |
|---|---|---|---|---|
| 1 | 공통·기반 | | [ ] | |
| 2 | 도메인·업무 규칙 | | [ ] | |
| 3 | <METHOD /path> | | [ ] | |

## Phase 구성 원칙
- Phase 순서·endpoint 단위·PR 분할 기준: `standards/reference/backend-phase-flow.md`
- 완료 처리 조건: `commit:` 필드의 커밋 해시 기록

## Phase N: <METHOD /path - 기능명>
- 선행 Phase: <공통·도메인 및 의존 endpoint>
- 관련 AC / operationId: <계약 참조>
- PR: <기능 범위 및 로직 변경량>
- [ ] repository: 저장·조회 및 실제 DB 통합 테스트 (해당 없음이면 사유)
- [ ] service: 업무 흐름 및 정상·실패·경계 단위 테스트
- [ ] router: 요청·응답·인증·권한 연결 및 실제 HTTP 테스트
- [ ] API-SPEC/OpenAPI/PRD §6 흐름 정합성 확인 및 실행 결과 기록
- commit: <완료 커밋 해시>

---

## 의존성 & 블로커
| ID | 블로커 | 해결 상태 |
|---|---|---|
| <ID> | <블로커> | [ ] 해결 |

## Quality Gate (전체 완료 기준)
- [ ] 전 Phase 체크박스 완료
- [ ] 전 Phase `commit:` 해시 기록 완료
- [ ] 모든 AC(PRD의 Acceptance Criteria) 통과
- [ ] 커버리지 기준 충족 (`standards/test-policy.md`)
- [ ] API-SPEC, DECISIONS `status: approved`
