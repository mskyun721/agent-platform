---
description: MCP 툴로 Quality Gate 검증 후 다음 Agent로 handoff
argument-hint: <next-agent> <feature-name>
allowed-tools:
  - mcp__agent-platform__handoff_validate
  - Read
  - Glob
  - Grep
---

`$2` feature 를 `$1` Agent 에게 handoff 하라.

1. 이전 역할은 서버가 추론하지 않으므로 `$1` 에서 역산한다: backend ← planner, reviewer·security·dba ← backend,
   qa ← reviewer·security·dba(셋 다 각각 호출해 모두 `passed: true` 여야 진행), cicd ← qa.
2. `mcp__agent-platform__handoff_validate({ from_agent, to_agent: "$1", feature: "$2" })` 를 호출한다.
   - `purpose` 는 역할 쌍에서 추론된다: planner→reviewer/security = `plan_review`(문서만),
     reviewer/security/qa→backend = `rework`(반려 문서가 `rejected` 여야 함, 테스트 요구 없음),
     그 외 = `implementation_complete`(소스 산출물 `approved` + 검증 프로필 실행).
   - 반려 수정 요청은 `to_agent: "backend"`, `from_agent: <반려한 역할>` 로 호출한다.
   - 검증 프로필이 필요하면 `verify_profile` 을 넘긴다(`.agent-config.json` `verify_profiles`).
   - PR 범위의 완료 인계는 실제 기준 revision을 `risk_base` 로 넘긴다(`--risk-base`). 생략하면 미커밋 변경만 검사한다.
   - dba 반려(DB-REVIEW HIGH)는 `rework` purpose 를 지원하지 않는다. DB-REVIEW 를 `rejected` 로 두고 backend 수정을 직접 지시한다.
3. 통과하면 현재 세션에서 `standards/agents/$1.md` 역할을 이어서 수행한다(다른 AI 위임은 사용자가 명시 요청한 경우만).
4. 실패하면 인계를 멈추고 `purpose`, `source_output_errors`, 실패한 gate 파일과 오류, `risk.status`(conflict 면 `path_hits`),
   `verification_status`·`policy_status` 를 보고한 뒤 이전 역할에 반려를 제안한다. conflict/invalid/unverified 는 해결 전 인계하지 않는다.
