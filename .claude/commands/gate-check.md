---
description: MCP 툴로 feature 산출물의 Front-matter·링크 정합성 검사
argument-hint: [feature-name]
allowed-tools:
  - mcp__agent-platform__feature_gate_check
  - mcp__agent-platform__feature_list_artifacts
  - Read
  - Glob
  - Bash(ls:*)
---

Front-matter 및 링크 정합성을 검사하라.

`--risk-base <revision>` 옵션은 feature 이름에서 분리하여 MCP의 `risk_base`로 전달한다.
PR/구현 완료 범위 검토는 실제 기준 브랜치를 명시한다. 생략 시 pending-only임을 결과에 표시한다.
`risk.status`가 conflict/invalid/unverified이면 통과로 보고하지 않는다. undeclared는 기존 계약의 보고 상태다.

1. 대상: `$ARGUMENTS` 가 있으면 그 feature 하나, 없으면 대상 프로젝트 `docs/*/` 아래 모든 작업 폴더.
2. 각 feature 에 `mcp__agent-platform__feature_gate_check({ name: <feature> })` 를 호출한다.
   역할 선행조건까지 보려면 `agent` 를 함께 넘긴다.
3. 통과·실패 파일 수를 요약하고 실패한 파일마다 오류를 그대로 나열한다. `config_warnings` 가 있으면 함께 보인다.
