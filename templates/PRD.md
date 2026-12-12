---
agent: planner
feature: <feature-name>
status: draft
created: YYYY-MM-DD
updated: YYYY-MM-DD
links:
  task: docs/features/<feature-name>/TASK.md
  api: docs/features/<feature-name>/API-SPEC.md
---

# PRD: <기능명> (Backend Spec)

> 백엔드 서버 기능 명세. Backend Agent가 추가 해석 없이 구현에 착수할 수 있는 수준.
> UI/UX·사용자 여정 등 프론트 관점은 범위 밖.

## 검토 요청 (사람이 결정할 것)
> 승인·질문 항목을 본문보다 먼저 배치. 없으면 표 대신 "없음 — <사유>" 한 줄.
> 결정 열이 모두 `[x]` 가 되기 전 `approved` 승격 불가(`feature_gate_check` 검사).

| # | 항목 | 제안 | 결정 |
|---|---|---|---|
| A-1 | <승인이 필요한 결정 — 무엇이 걸려 있는지 한 문장, 관련 BR/§> | <planner 제안과 근거> | [ ] 승인 |
| Q-1 | <열린 질문> | <답이 없을 때 기본값으로 삼을 것> | [ ] 동의 |

## 1. 개요
- **한 줄 요약**: 제공 기능
- **문제/배경**: 추가·변경 이유
- **Consumer**: 호출 주체(내부 서비스, 앱, 외부 파트너 등)

## 2. 범위
### In-Scope
- 구현 대상 엔드포인트·배치·이벤트 핸들러
- 변경 대상 도메인·테이블

### Out-of-Scope
- 명시적 제외 항목

## 3. API 요약
- 상세 명세: [API-SPEC.md](API-SPEC.md), API 변경 시 [openapi.yaml](openapi.yaml)
- API 변경이 없으면 명세에 해당 없음 사유 기록

| 메서드 | 경로 | 목적 | 권한 | 멱등성 |
|---|---|---|---|---|
| <METHOD> | `/v1/<path>` | <목적> | <권한> | <예/아니오와 방식> |

## 4. 도메인 모델
### 엔티티 변경
- 신규·변경 엔티티와 필드(타입, null 여부, 키·인덱스)

### 상태 전이 (State Machine)
- 상태와 전이 조건(코드 블록 또는 표). 상태가 없으면 해당 없음

### DB 마이그레이션
- 마이그레이션 파일, 기존 데이터 백필, 인덱스

## 5. 비즈니스 규칙 (Business Rules)
| ID | 규칙 |
|---|---|
| BR-1 | <검증 가능한 규칙 한 문장> |

## 6. 처리 흐름 (Flow)
- FLOW.drawio 미작성. 정상·실패·분기 흐름을 6.0 표와 mermaid/텍스트로 기록하고 BR/AC/operationId 연결

### 6.0 흐름-규칙 연결
| 노드/분기 | BR | AC | operationId 또는 이벤트/배치 | 결과/오류 |
|---|---|---|---|---|
| <노드 → 분기> | BR-<n> | AC-<n> | <operationId> | <HTTP 상태·결과> |
### 6.0a 흐름도 (mermaid)
```mermaid
flowchart TD
    n0["요청 수신 · operationId"] --> n1{"입력 유효? BR-<n>"}
    n1 -->|"아니오"| n2["4xx · AC-<n>"]
    n1 -->|"예"| n3["처리 · 200 · AC-<n>"]
```

### 6.1 동기 처리
- 진입점 → use case → port·repository 호출 순서

### 6.2 비동기/이벤트
| 이벤트 | Producer | Consumer | 동작 |
|---|---|---|---|
| <이벤트> | <발행 주체> | <구독 주체> | <동작> |

### 6.3 배치/스케줄
- Job, 주기, 대상 조건, 처리 내용. 없으면 해당 없음

## 7. 트랜잭션 & 동시성
- 트랜잭션 경계, 격리 수준, 락, 멱등성 처리

## 8. 외부 의존성 (Ports)
| Port | 대상 | 호출 방식 | 실패 대응 |
|---|---|---|---|
| <Port> | <대상 시스템> | <HTTP·메시지 등> | <timeout·fallback·재시도> |

## 9. 에러 케이스
| Code | HTTP | 조건 | 메시지 |
|---|---|---|---|
| <ERROR_CODE> | <상태> | <조건·위반 BR> | <메시지> |

## 10. 비기능 요구사항 (NFR)
| 항목 | 기준 |
|---|---|
| <성능·가용성·보안 등> | <정량 기준> |

## 11. 관측성 (Observability)
- 로그: 레벨, 필수 필드, PII 원문 금지
- 메트릭: 이름·유형·태그
- 추적·알람: 전파 ID, 알람 조건

## 12. 수락 기준 (Acceptance Criteria)
| ID | 조건 | 검증 방법 |
|---|---|---|
| AC-1 | <관찰 가능한 결과> | <Unit / Integration / API / Load> |

## 13. Assumption (합의 필요)
- 확인 전 가정과 합의 대상

## 14. 참고 자료
- 관련 티켓:
- 기존 관련 코드:
- 외부 API 문서:

## Quality Gate (Planner → Backend Handoff 전 체크리스트)
- [ ] 모든 BR에 ID 부여, 6.0 연결표와 6.0a 흐름도의 정상·실패·분기 확인
- [ ] API-SPEC.md·openapi.yaml(해당 시)과 흐름도·오류·응답 일치
- [ ] 외부 의존성 실패 대응, 에러 코드, NFR 정량 기준 명시
- [ ] 모든 AC에 검증 방법 명시, Assumption 합의 완료
