---
agent: investment
feature: <feature-name>
status: draft
created: YYYY-MM-DD
updated: YYYY-MM-DD
as_of: YYYY-MM-DD
---

# INVESTMENT REPORT: <feature-name>

## 1. Summary
- 질문 / 대상 종목·시장·통화:
- 기준일 / 시간대 / cutoff 시각:
- 요청 관점: thesis / strategy / risk (요청하지 않은 절은 `not_reviewed`)
- 연구 상태: INSUFFICIENT (READY / INSUFFICIENT / INVALID / ERROR 중 선택하고 근거 기록; 거래 승인 아님)
- 확인한 사실 / 추론 / 가정 / 미확인 사항 / 중대한 미해결 위험:

## 2. Evidence, Thesis and Counterevidence
| source_id | 출처 URL·문서 위치 | published_at | available_at | retrieved_at | 버전·해시(확인 시) |
|---|---|---|---|---|---|

수치마다 source_id·단위·통화를 명시한다. 미래 공개·수정 자료를 기준 시점의 자료로 취급하지 않는다.

| 주장 | 근거 source_id | 반대 근거 source_id | 무효화 조건 | 불확실성 |
|---|---|---|---|---|

## 3. Strategy and Statistics
진입·청산·보유기간·리밸런싱·포지션 크기 규칙과 무효화 조건을 측정 가능한 명세로 정의한다. 데이터 버전, universe, 코드 revision, 비용·체결 가정, 학습/검증/보류 구간을 기록한다.

| 항목 | 확인한 근거 | 결과(passed/failed/not_run) | 잔여 한계 |
|---|---|---|---|
| 시점 누출·수정 이력 | | not_run | |
| universe·생존 편향 | | not_run | |
| 수수료·세금·슬리피지·체결 | | not_run | |
| 다중 검정·과최적화·표본·민감도 | | not_run | |
| 보류 데이터·워크포워드 | | not_run | |
| 평가 구간 길이·포함 레짐·구간 선택 근거 | | not_run | |
| 기준선(동일 입력·비용) 비교 | | not_run | |

실행한 명령·데이터 snapshot·코드 revision을 기록한다. 미실행 성과를 기입하지 않는다.

## 4. Risk: Exposure, Scenarios, Controls
| 구분 | 항목 | 출처·코드·실행 근거 | 결과(passed/failed/not_run/unknown) | 잔여 위험 |
|---|---|---|---|---|
| 노출 | 집중도·상관·유동성·레버리지·현금/증거금·회전율 | | unknown | |
| 시나리오 | 급락·갭·거래 정지·유동성 고갈·데이터 지연·상관 급등·중복 주문 | | not_run | |
| 통제 | BuyGate/RiskCheck·예산 예약·거래 정지·멱등성·주문 경로 우회 | | not_run | |

시나리오 가정값을 실제 예측이나 측정된 손실로 표시하지 않는다. 코드 존재만으로 통제 효과가 검증됐다고 하지 않는다.

## 5. Counter-review
not_reviewed

작성자는 채우지 않는다. 새 세션의 별도 실행(가능하면 다른 backend, `parts=["challenge"]`)이 보고서와 인용 출처만 받아 채운다.

| 검토 backend | 대상 절 | 반대 근거·오류 | 근거 source_id | 판단(agree/dispute/unverified) |
|---|---|---|---|---|

## 6. Development Handoff
| 문제 | 심각도 | 실제 파일 / 신규 제안 구분 | 제안 | 인수 기준 | 검증 방법 |
|---|---|---|---|---|---|

보고서는 planner의 개발 기획 입력이며 거래 명령·승인이 아니다.

## 7. Skill Usage
| skill | tier | mode | version | status | reason / evidence |
|---|---|---|---|---|---|
