---
agent: planner
feature: <feature-name>
status: draft
created: YYYY-MM-DD
updated: YYYY-MM-DD
links:
  prd: docs/<type>/<feature-name>/PRD.md
---

# API-SPEC: <기능명>

> REST API 상세 명세. `standards/api-contract.md` 규약 준수.
> - 기획 단계 작성, 개발 단계에서 구현과 일치하도록 갱신
> - API 변경 없음: 해당 없음 사유 기록, Endpoint 절 제거
> - 기계 판독 계약: [openapi.yaml](openapi.yaml) (API 변경 시)

## 공통
- Base URL (dev): <주소>
- 인증: <방식>
- Content-Type: `application/json; charset=UTF-8`
- 공통 에러 포맷: `ErrorResponse` (`error.code`, `error.message`)
- 도메인 표기법: <기존 도메인 규칙>
- 시각: `YYYY-MM-DD HH:mm:ss`; 타임존: <합의된 타임존>
- 스코프: <PROJECT / ORGANIZATION / MGMT / 해당 없음 및 사유>
- 계약 예외·기존 소비자 전환: <없음 또는 영향과 합의 내용>

---

## Endpoint 1: <한 줄 설명>

### 기본 정보
| 항목 | 값 |
|---|---|
| operationId | `<operationId>` |
| Method | `<METHOD>` |
| Path | `/v1/<path>` |
| 권한 | <권한> |
| x-permission | <service.resource.action 또는 none + 사유> |
| x-permission-space | <PROJECT / ORGANIZATION / MGMT; 해당 시> |
| Apidog | folder: <도메인>, status: designing, maintainer: <실제 담당자> |
| 멱등성 | <예/아니오와 방식> |
| Rate Limit | <한도 또는 없음> |

### Request
#### Headers
| Name | Required | 설명 |
|---|---|---|
| <헤더> | <Y/N> | <설명. 스코프 헤더는 필요한 것만, 누락 400·인가 실패 403> |

#### Path Parameters
- <이름·타입·제약 또는 없음>

#### Query Parameters
- <이름·타입·제약 또는 없음>

#### Body
| Field | Type | Required | 제약 | 설명 |
|---|---|---|---|---|
| <field> | <type> | <Y/N> | <제약> | <설명> |

### Response
#### <상태 코드>
- 응답 예시(JSON)와 필드 표
- null·빈 배열·boolean·목록 봉투·204 규칙: `standards/api-contract.md`

#### 에러
| HTTP | code | 조건 |
|---|---|---|
| <상태> | `<ERROR.CODE>` | <조건> |

### curl 예시
- 실제 경로·헤더·본문의 호출 예시 한 개

---

## 이벤트 스펙
- 이벤트별 Topic/Channel, Producer, Consumer, Payload, Schema Version, Ordering. 없으면 해당 없음

---

## Backward Compatibility
- 하위 호환 규칙: `standards/api-contract.md`
- 이번 변경의 breaking 여부와 소비자 영향

## Quality Gate
- [ ] named schema/$ref, 도메인 우선 이름, ErrorCode enum과 x-apidog-enum 작성
- [ ] required와 null 구분, 날짜 pattern/타임존, ID string, 필드 description/example/제약 명시
- [ ] 권한·인증·스코프 헤더 및 Apidog folder/status/maintainer 확정
- [ ] 목록의 필터/검색/정렬 지원·제외 필드, 배열 style/explode, page/size 범위 명시
- [ ] Create/Update 분리, PATCH 생략/null/중첩 수정 의미 명시 (해당 시)
- [ ] 실제 HTTP 응답의 null/빈 배열/false/오류/204 및 Apidog round-trip 검증 결과 기록
- [ ] 모든 엔드포인트 Request/Response 예시와 에러 케이스 포함
- [ ] 이벤트 스펙(있는 경우) 작성, OpenAPI YAML과 일치 확인
