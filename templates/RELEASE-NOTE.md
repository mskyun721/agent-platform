---
agent: cicd
feature: <feature-name>
status: draft
created: YYYY-MM-DD
updated: YYYY-MM-DD
version: vX.Y.Z
---

# Release Note: <버전> - <기능명>

## 릴리즈 정보
- **버전**: vX.Y.Z
- **릴리즈 일시**: YYYY-MM-DD HH:mm (타임존)
- **배포 환경**: <환경 순서>
- **관련 PR**: #<번호>

## 변경 요약
### ✨ 신규 기능 (Features)
- 사용자에게 보이는 기능과 엔드포인트

### 🔧 개선 (Improvements)
- 성능·동작 개선

### 🐛 버그 수정 (Bug Fixes)
- 수정한 결함과 BUG ID

### ⚠️ Breaking Changes
- 없음 또는 영향 범위와 전환 방법

## 배포 체크리스트
- 배포 전·중·후 확인 항목. 상세 절차는 `DEPLOY-CHECKLIST.md`

## 마이그레이션
### DB 스키마
- 마이그레이션 파일, forward·rollback, 데이터 손실 여부

### 데이터 마이그레이션
- 백필·변환 대상과 방식

### 설정 변경
- 추가·변경 설정 키, 시크릿 변경 여부(값 기록 금지)

## 의존성
- 외부 시스템 최소 버전, 라이브러리 변경

## 롤백 절차
- 대상 배포 방식의 롤백 단계와 DB 롤백 시 주의점

## 모니터링 포인트
- 핵심 메트릭과 알람 임계치

## 알려진 이슈 / 제약
- 없음 또는 내용

## 참고 자료
- PRD: `docs/<type>/<name>/PRD.md`
- API-SPEC: `docs/<type>/<name>/API-SPEC.md`
- TEST-PLAN: `docs/<type>/<name>/TEST-PLAN.md`

## Quality Gate
- [ ] 배포 전 체크 완료
- [ ] 롤백 절차 검증 완료
- [ ] 모니터링 준비 완료
