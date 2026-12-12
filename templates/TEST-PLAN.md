---
agent: qa
feature: <feature-name>
status: draft
created: YYYY-MM-DD
updated: YYYY-MM-DD
links:
  prd: docs/<type>/<feature-name>/PRD.md
  api: docs/<type>/<feature-name>/API-SPEC.md
---

# TEST-PLAN: <기능명>

> PRD Acceptance Criteria(AC)와 API-SPEC 에러 케이스 기반 시나리오. `standards/test-policy.md` 준수.

## 1. 테스트 범위
### In-Scope
- 대상 엔드포인트·업무 규칙·이벤트·배치

### Out-of-Scope
- 제외 대상과 사유

## 2. 테스트 레벨별 매트릭스
| AC ID | Unit | Integration | E2E | Load |
|---|:-:|:-:|:-:|:-:|
| AC-<n> (<요약>) | | | | |

## 3. 시나리오 상세
### TC-<n>: <시나리오> (AC-<n>)
- **Given**: 전제 상태
- **When**: 요청·동작
- **Then**: HTTP 결과, DB 상태, 이벤트, 로그
- **Level**: Unit / Integration / E2E
- **결과**: passed / failed / blocked / not_run (실행 명령·revision)

## 4. 비기능 테스트
- 부하: 도구, 시나리오, 합격 기준(해당 시)
- 보안: 권한 우회(IDOR), 입력 검증, 민감정보 로그

## 5. 회귀 테스트 대상
- 영향받는 기존 흐름

## 6. 테스트 데이터
- DB 환경, 시드 데이터, 외부 API mock

## 7. 실행 방법
- 전체·이번 기능 범위의 실제 실행 명령

## 8. 결함 발견 시 대응
- 결함 기록: `bugs/BUG-*.md` (`templates/BUG-REPORT.md`), 심각도 P0~P3

## Quality Gate (QA → CICD Handoff 전 체크리스트)
- [ ] 모든 AC·에러 케이스에 대응 TC 존재
- [ ] 커버리지 기준 충족 (`standards/test-policy.md`)
- [ ] 회귀 테스트 통과, P0/P1 결함 없음
- [ ] 부하 테스트 기준 충족 (해당 시)
