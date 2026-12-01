---
name: api-flow-page
description: 사용자가 특정 API(또는 호출 절차)의 서비스 로직을 "플로우차트 + 단계별 아키텍처 구성도" 형식의 문서나 Confluence 페이지로 요청할 때 쓴다. 같은 아키텍처 그림을 단계마다 다시 그려 그 단계가 다루는 구성요소만 강조하는 draw.io 그림과 페이지 본문을 만든다. Use when the user asks for an API service-flow page with a flowchart and per-step highlighted architecture diagrams.
license: MIT
metadata:
  origin: agent-platform
  adaptation: project-scoped
---

# API 서비스 흐름 페이지

API 하나의 처리 과정을 "전체 구성도 → 플로우차트 → 단계별 명세와 그림" 순서로 보여 주는 문서 형식이다.
단계마다 같은 아키텍처 그림을 다시 넣고, 그 단계가 다루는 구성요소만 색으로 구분한다.
사용자가 요청할 때만 만든다. 기획·구현 흐름에서 자동으로 만들지 않는다.

## 페이지 구성

1. **도입**: 무슨 API 이고 누가 부르는지 한두 문장. 관련 문서 링크.
2. **전체 구성도**: 모든 단계가 끝난 뒤의 아키텍처 한 장(`<name>-full.drawio`).
3. **처리 흐름**: 분기와 실패 경로가 보이는 플로우차트(`<name>-flow.drawio`). 노드 번호는 단계 번호와 같다.
4. **단계별 명세와 구성**: 단계마다 제목(`NN. 하는 일`), 호출·처리 대상, 명세 표(입력·처리·출력·실패 시),
   필요하면 요청·응답 예시 코드 블록, 그 아래에 단계 그림(`<name>-<NN>.drawio`).
5. **조건부 단계**: 특정 조건에서만 타는 단계는 제목에 조건을 적고, 그 단계가 실제로 끼어드는 위치에 둔다.
6. **단계 목록**: 단계·하는 일·호출 대상·조건을 한 표로.
7. **확인이 필요한 것**(있을 때)과 **근거**: 코드 경로, 문서 링크. 확인하지 못한 내용은 사실처럼 쓰지 않는다.

단계 그림에서 쓰는 표시는 고정이다.

| 표시 | 뜻 |
|---|---|
| 주황 굵은 테두리 | 이 단계에서 다루는(호출하는·만드는) 구성요소와 선 |
| 회색 점선 | 아직 지나지 않은 부분 |
| 점선 상자(`opt`) | 조건부 단계에서만 쓰는 구성요소 |
| 파랑 실선 | 요청·데이터가 실제로 흐르는 경로 |
| 점선 화살표 | 참조·제어 관계(검증, 조회, 설정) |
| 오른쪽 위 주황 배지 | 단계 번호 |

## 절차

1. **사실 확인**: 대상 API 의 실제 코드 경로를 graphify 로 찾고 읽는다. 단계는 코드의 호출 순서를 따른다.
   구현 전이라면 승인된 PRD §6·API-SPEC 을 기준으로 하고 페이지에 "구현 전 기준"이라고 적는다.
2. **단계 나누기**: 한 단계는 "구성요소 하나가 하는 일 하나"다. 5~15 단계가 적당하다. 조건부 단계를 표시한다.
3. **모델 작성**: `references/model.md` 형식으로 `model.json` 을 쓴다. `examples/order-create.json` 을 복사해 시작한다.
   상자 좌표와 선의 꺾임점을 직접 적는다. 구성요소가 15개를 넘으면 그림을 나누거나 묶는다.
4. **생성과 검사**:

   ```bash
   python3 <this-skill-dir>/scripts/stepframes.py model.json --check
   python3 <this-skill-dir>/scripts/stepframes.py model.json -o flow/ --page flow/page.md
   for f in flow/*.drawio; do python3 <drawio-skill-dir>/scripts/validate.py "$f" --score; done
   ```

   `--check` 는 id 중복, 없는 참조, 부모 밖으로 나간 상자, 겹친 상자, 테두리에 닿지 않은 선 끝점,
   직교가 아닌 구간, 다른 상자를 지나는 선을 잡는다. 오류가 0 이어야 한다.
5. **눈으로 확인**: 완성 그림, 플로우차트, 단계 그림 한 장 이상을 렌더해서 본다(drawio-skill 의 export 절차나
   `encode_drawio_url.py`). 선이 글자·상자 테두리와 겹치거나 라벨이 잘리면 좌표를 고쳐 다시 만든다.
   확인하지 않은 그림을 확인했다고 보고하지 않는다.
6. **본문 작성**: `--page` 가 만든 뼈대의 명세 표와 설명을 채운다. 뼈대는 이미 있으면 덮어쓰지 않는다.
7. **게시(요청받았을 때만)**: `references/publish.md` 를 따른다. 원격 쓰기는 사용자 확인 뒤에 한다.

## 저장 위치

원본은 대상 프로젝트의 `docs/specs/<slug>/flow/` 에 둔다(`model.json`, `*.drawio`, `page.md`).
Confluence 페이지는 게시 결과물이다. 코드가 바뀌면 `model.json` 을 고쳐 다시 만들고 페이지는 바뀐 부분만 고친다.
SPEC 이 없는 API 라면 사용자에게 slug 를 확인한다. `flow/` 는 SPEC 도구(`spec_list`, `publish_spec`)가 읽지 않는다.

## 하지 않는 것

- 그림에 비밀값, 실제 토큰, 내부 접속 정보를 넣지 않는다. 예시 값은 가상 값임을 본문에 적는다.
- 코드에서 확인하지 못한 호출이나 분기를 그리지 않는다.
- 단계 그림마다 배치를 바꾸지 않는다. 모든 단계 그림은 같은 모델에서 나온다.
- drawio 파일을 손으로 고치지 않는다. 모델을 고치고 다시 만든다.
