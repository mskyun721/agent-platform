# <type>(<scope>): <subject>

<!-- 제목 형식: standards/commit-convention.md -->

## Summary
- 달성 목표 1~3줄
- 핵심 변경 사항

## Related
- PRD 또는 WORK: `docs/<type>/<name>/`
- Issue/Ticket: #<번호>

## Changes
### Domain / Application
- 추가·변경한 use case와 도메인 로직

### Adapter
- 엔드포인트, repository·외부 연동 변경

### DB / Migration
- 마이그레이션 파일 또는 없음

### Config / Infra
- 설정 변경 또는 없음

## How to Test
- 실행한 테스트 명령과 수동 검증 절차

## Test Results
- [ ] Unit tests 통과
- [ ] Integration tests 통과
- [ ] 커버리지 기준 충족
- [ ] 대상 빌드의 lint 통과

## Checklist (머지 전 확인)
- [ ] 모든 AC 통과 (PRD 또는 WORK 기준)
- [ ] `DECISIONS.md`·`API-SPEC.md` 갱신 (해당 시)
- [ ] Breaking change 없음 (있으면 아래에 명시)

## Breaking Changes
- 없음 또는 영향 범위와 전환 방법

## Deploy Notes
- 마이그레이션 필요: [ ]
- 설정 변경: [ ]
- 외부 시스템 조율: [ ]
- 피처 플래그: [ ]
