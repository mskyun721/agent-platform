---
description: MCP 툴로 새 feature 디렉터리와 PRD/TASK(또는 work-v1 WORK) 템플릿을 생성하고 다음 단계를 안내
argument-hint: <feature-name>|<type>/<feature-name>
allowed-tools:
  - mcp__agent-platform__feature_scaffold
  - Read
  - Write
  - Edit
---

새 feature `$ARGUMENTS` 를 생성하라.

`--contract work-v1`이 있으면 이름과 옵션을 분리하고 MCP에 `contract: "work-v1"`을 전달한다.
이 경우 templates/WORK.md만 생성되며 WORK의 목표·범위·위험 선언을 현재 세션에서 작성한다. 기본값은 PRD/TASK다.

이름 접두(`fix/`·`hotfix/` 등)와 `--contract` 가 모두 없어 유형이 모호하면, scaffold 전에
`standards/agents/orchestrator.md` 의 Work-type Triage로 계약을 제안하고 사용자 확인을 받는다.
사용자가 `--contract` 나 이름 접두를 명시했으면 다시 묻지 않는다.

1. `mcp__agent-platform__feature_scaffold({ name: "<이름>" })`(work-v1이면 `contract` 포함)를 호출한다.
   `/`가 있는 이름은 `docs/<type>/<name>/`, 없는 이름은 `docs/features/<name>/` 에 생긴다.
2. 반환된 `created_files` 를 그대로 보여 주고 다음 단계(planner 또는 WORK 작성)를 안내한다.
   이미 있는 디렉터리 오류면 중단하고 알린다.
3. MCP 서버가 응답하지 않으면 파일을 직접 복사하지 말고, 사용자에게
   `uv --directory mcp-server run agent-platform-agent new-feature <이름> [--root <root>] [--contract work-v1]` 실행을 안내한다.
