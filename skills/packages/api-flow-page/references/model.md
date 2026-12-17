# model.json 형식

좌표 단위는 px 이고 왼쪽 위가 원점이다. 모든 좌표는 페이지 기준 절대 좌표다(부모 기준이 아니다).

```json
{
  "name": "order-create",
  "title": "주문 생성 API (POST /orders)",
  "badge_on": "svc",
  "legend": {"x": 520, "y": 566},
  "texts": [{"text": "HTTPS", "x": 128, "y": 428}],
  "steps": [{"key": "01", "title": "요청 수신·인증", "call": "POST /orders → OrderController.create()", "extra": ["cli"]}],
  "nodes": [{"id": "ctl", "parent": "app", "kind": "box", "x": 60, "y": 110, "w": 120, "h": 52,
             "label": ["OrderController", "~POST /orders"], "step": "01"}],
  "edges": [{"id": "f1", "from": "ctl", "to": "val", "kind": "flow", "points": [[180, 136], [210, 136]], "step": "02"}],
  "flow": {"nodes": [{"id": "n1", "step": "01", "label": "요청 수신·인증"}], "edges": [{"from": "s", "to": "n1"}]}
}
```

## 최상위

| 필드 | 필수 | 설명 |
|---|---|---|
| `name` | Y | 파일 이름 접두사. `<name>-full.drawio`, `<name>-<step>.drawio`, `<name>-flow.drawio` |
| `title` | N | 페이지 뼈대의 도입 문구에 쓴다 |
| `badge_on` | N | 단계 배지를 오른쪽 위에 붙일 노드 id. 없으면 parent 가 없는 첫 노드 |
| `legend` | N | 범례를 놓을 중심 좌표. 없으면 범례를 그리지 않는다. 문구는 `legend_step`, `legend_full` 로 바꿀 수 있다 |
| `texts` | N | 선 옆 설명 같은 자유 글자. `anchor` 는 `start`(기본) 또는 `middle` |
| `steps` | Y | 단계 목록. 순서가 곧 진행 순서다 |
| `nodes`, `edges` | Y | 아키텍처 그림 |
| `flow` | N | 플로우차트. 없으면 만들지 않는다 |

## steps

| 필드 | 필수 | 설명 |
|---|---|---|
| `key` | Y | 단계 번호. 문자열(`"01"`, `"D08"`). 파일 이름과 플로우차트 번호에 쓴다 |
| `title` | N | 하는 일. 페이지 제목과 단계 목록에 쓴다 |
| `call` | N | 호출·처리 대상(`POST /orders → OrderController.create()`) |
| `when` | N | 조건부 단계의 조건 |
| `badge` | N | 배지 문구. 기본은 `<key> 단계` |
| `extra` | N | 이 단계에서 함께 강조할 노드·선 id. 이미 지난 구성요소를 다시 강조할 때 쓴다 |

## nodes

| 필드 | 필수 | 설명 |
|---|---|---|
| `id` | Y | 노드와 선을 통틀어 유일 |
| `kind` | N | 묶음: `frame`(서비스 전체), `group`(강조 묶음), `panel`(보조 묶음), `zone`(외부 영역, 점선). 구성요소: `box`(기본), `chip`, `store`(DB·큐), `opt`(조건부) |
| `parent` | N | 속한 묶음의 id. 상자는 부모 안에 들어가야 한다 |
| `x`, `y`, `w`, `h` | Y | 절대 좌표와 크기 |
| `label` | N | 문자열 또는 문자열 배열. `~` 로 시작하는 줄은 작은 고정폭 글씨(메서드, 경로, 테이블 이름) |
| `step` | N | 이 구성요소를 처음 다루는 단계 key. 없으면 처음부터 있는 것으로 그린다 |

## edges

| 필드 | 필수 | 설명 |
|---|---|---|
| `id`, `from`, `to` | Y | 선 id 와 양 끝 노드 id |
| `kind` | N | `flow`(요청·데이터 경로, 기본), `rel`(참조·제어), `thin`(가는 실선), `optflow`·`optrel`(조건부) |
| `points` | Y | 시작점, 꺾임점들, 끝점. 시작·끝점은 각 노드의 테두리 위에 있어야 하고 모든 구간은 수평이거나 수직이다 |
| `step` | N | 이 선을 처음 지나는 단계 key |
| `label` | N | 선 위 글자 |

## flow

`nodes[]`: `id`, `label`, `type`(`start`, `step`(기본), `decision`, `error`, `end`), `step`(단계 key, 라벨 앞에 번호가 붙는다),
`col`(기본 0), `row`(기본은 배열 순서). 본줄기는 `col` 0 에 위에서 아래로 놓고, 분기 결과와 실패 응답은 `col` 1 이상에 둔다.
`edges[]`: `from`, `to`, `label`. 선은 위치 관계에 따라 자동으로 꺾인다(아래로, 옆으로, 분기에서 옆 칸 아래로, 옆 칸에서 합류, 위로 되돌아감).

## 배치 요령

- 본 경로는 왼쪽에서 오른쪽 한 줄로 놓고, 딸린 구성요소(저장소, 발행자)는 그 아래 줄에 둔다.
- 상자 사이는 30px 이상 띄운다. 선이 지나갈 통로를 먼저 정하고 상자를 놓는다.
- 같은 줄에서 오른쪽 바깥으로 나가는 선은 그 줄의 마지막 상자에서만 낸다. 그렇지 않으면 사이 상자를 지난다.
- 묶음 제목은 왼쪽 위(`zone` 은 왼쪽 아래)에 그려진다. 그 자리로 선이 지나가지 않게 한다.
- 한글 한 글자는 약 11.5px, 영문은 약 6.2px 로 잡고 상자 폭을 정한다.
- `~` 줄(Courier New 10px)은 영문 약 6.1px, 한글 약 10px 다. 줄마다 (상자 폭 - 14px) 안에 드는지 계산한다.
  로컬 미리보기는 글꼴이 달라 넘침이 안 보이므로 계산으로 확인한다.
