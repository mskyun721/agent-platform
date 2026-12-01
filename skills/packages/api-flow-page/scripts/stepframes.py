#!/usr/bin/env python3
"""단계별 아키텍처 그림과 플로우차트를 모델 JSON 하나에서 만든다.

  python3 stepframes.py model.json -o out/            # <name>-full, <name>-<step>, <name>-flow .drawio
  python3 stepframes.py model.json -o out/ --page out/page.md
  python3 stepframes.py model.json --check            # 모델 검사만

같은 아키텍처 그림을 단계 수만큼 다시 그리되, 그 단계가 다루는 구성요소만 주황으로,
아직 지나지 않은 부분은 회색 점선으로 그린다. 좌표와 선의 꺾임점은 모델에 직접 적는다.
모델 형식은 references/model.md 를 본다. 표준 라이브러리만 쓴다.
"""
import argparse
import html
import json
import sys
from pathlib import Path

E = html.escape
FG, MUT, ACC, HL, PEND = "#1a2332", "#586578", "#0a66c2", "#d9480f", "#c5ccd6"
CONTAINERS = {  # 채움, 테두리, 두께, 추가 스타일
    "frame": ("#ffffff", FG, "1.5", ""),
    "group": ("#eef5fd", ACC, "1.2", ""),
    "panel": ("#fafbfc", FG, "1.2", ""),
    "zone": ("#f5f7fa", MUT, "1.2", "dashed=1;dashPattern=6 4;"),
}
LEAVES = ("box", "chip", "store", "opt")
EDGES = ("flow", "rel", "thin", "optflow", "optrel")
LEGEND_STEP = "파랑 실선: 요청·데이터 경로   ·   점선 화살표: 참조·제어 관계   ·   주황: 이 단계에서 다루는 부분   ·   회색 점선: 아직 지나지 않은 부분"
LEGEND_FULL = "파랑 실선: 요청·데이터 경로   ·   점선 화살표: 참조·제어 관계"


def text_width(text, latin=6.2):
    return sum(11.5 if ord(c) > 0x2E80 else latin for c in text)


def slug(key):
    return "".join(c if c.isalnum() else "-" for c in str(key)).strip("-").lower()


def load(path):
    model = json.loads(Path(path).read_text(encoding="utf-8"))
    for key in ("name", "nodes", "edges", "steps"):
        if key not in model:
            raise SystemExit(f"model: '{key}' 가 없습니다")
    return model


# ---------------------------------------------------------------- 검사

def _rect(n):
    return n["x"], n["y"], n["x"] + n["w"], n["y"] + n["h"]


def _hits(seg, rect):
    """축에 평행한 선분이 상자 안쪽을 지나는지."""
    (x1, y1), (x2, y2) = seg
    left, top, right, bottom = rect
    if x1 == x2:
        return left < x1 < right and max(min(y1, y2), top) < min(max(y1, y2), bottom)
    if y1 == y2:
        return top < y1 < bottom and max(min(x1, x2), left) < min(max(x1, x2), right)
    return False


def check(model):
    """모델 오류 목록을 돌려준다. 비어 있으면 통과."""
    errors = []
    nodes, edges, steps = model["nodes"], model["edges"], model["steps"]
    ids = [n["id"] for n in nodes] + [e["id"] for e in edges]
    for dup in sorted({i for i in ids if ids.count(i) > 1}):
        errors.append(f"id 중복: {dup}")
    by_id = {n["id"]: n for n in nodes}
    keys = [str(s["key"]) for s in steps]
    for dup in sorted({k for k in keys if keys.count(k) > 1}):
        errors.append(f"step key 중복: {dup}")
    if len({slug(k) for k in keys}) != len(set(keys)):
        errors.append("step key 가 파일 이름으로 바꾸면 서로 겹칩니다")
    for n in nodes:
        kind = n.get("kind", "box")
        if kind not in CONTAINERS and kind not in LEAVES:
            errors.append(f"{n['id']}: 알 수 없는 kind '{kind}'")
        if n.get("step") is not None and str(n["step"]) not in keys:
            errors.append(f"{n['id']}: step '{n['step']}' 이 steps 에 없습니다")
        parent = n.get("parent")
        if parent is None:
            continue
        if parent not in by_id:
            errors.append(f"{n['id']}: parent '{parent}' 가 없습니다")
            continue
        l, t, r, b = _rect(n)
        pl, pt, pr, pb = _rect(by_id[parent])
        if l < pl or t < pt or r > pr or b > pb:
            errors.append(f"{n['id']}: parent '{parent}' 밖으로 나갑니다")
    leaves = [n for n in nodes if n.get("kind", "box") in LEAVES]
    for i, a in enumerate(leaves):
        for b in leaves[i + 1:]:
            al, at, ar, ab = _rect(a)
            bl, bt, br, bb = _rect(b)
            if al < br and bl < ar and at < bb and bt < ab:
                errors.append(f"상자가 겹칩니다: {a['id']} / {b['id']}")
    for e in edges:
        if e.get("kind", "flow") not in EDGES:
            errors.append(f"{e['id']}: 알 수 없는 kind '{e.get('kind')}'")
        if e.get("step") is not None and str(e["step"]) not in keys:
            errors.append(f"{e['id']}: step '{e['step']}' 이 steps 에 없습니다")
        pts = e.get("points", [])
        if e.get("from") not in by_id or e.get("to") not in by_id:
            errors.append(f"{e['id']}: from/to 노드가 없습니다")
            continue
        if len(pts) < 2:
            errors.append(f"{e['id']}: points 는 시작점과 끝점까지 2개 이상이어야 합니다")
            continue
        for end, pt in ((e["from"], pts[0]), (e["to"], pts[-1])):
            l, t, r, b = _rect(by_id[end])
            on_border = (l <= pt[0] <= r and t <= pt[1] <= b) and (pt[0] in (l, r) or pt[1] in (t, b))
            if not on_border:
                errors.append(f"{e['id']}: 점 {pt} 이 '{end}' 테두리 위에 있지 않습니다")
        for a, b in zip(pts, pts[1:]):
            if a[0] != b[0] and a[1] != b[1]:
                errors.append(f"{e['id']}: {a}→{b} 구간이 직교가 아닙니다")
            for n in leaves:
                if n["id"] not in (e["from"], e["to"]) and _hits((a, b), _rect(n)):
                    errors.append(f"{e['id']}: 선이 상자 '{n['id']}' 를 지납니다")
    known = set(ids)
    for s in steps:
        for ref in s.get("extra", []):
            if ref not in known:
                errors.append(f"step {s['key']}: extra '{ref}' 가 없습니다")
    badge_on = model.get("badge_on")
    if badge_on is not None and badge_on not in by_id:
        errors.append(f"badge_on '{badge_on}' 노드가 없습니다")
    flow = model.get("flow")
    if flow:
        fids = [n["id"] for n in flow["nodes"]]
        for dup in sorted({i for i in fids if fids.count(i) > 1}):
            errors.append(f"flow id 중복: {dup}")
        cells = [(n.get("col", 0), n.get("row", i)) for i, n in enumerate(flow["nodes"])]
        if len(set(cells)) != len(cells):
            errors.append("flow: 같은 col/row 에 노드가 둘 이상 있습니다")
        for n in flow["nodes"]:
            if n.get("step") is not None and str(n["step"]) not in keys:
                errors.append(f"flow {n['id']}: step '{n['step']}' 이 steps 에 없습니다")
        for e in flow.get("edges", []):
            if e["from"] not in fids or e["to"] not in fids:
                errors.append(f"flow edge {e['from']}→{e['to']}: 노드가 없습니다")
    return errors


# ---------------------------------------------------------------- 단계별 아키텍처 그림

def _node_style(kind, state):
    if kind in CONTAINERS:
        fill, stroke, width, extra = CONTAINERS[kind]
        if state == "hl":
            stroke, width = HL, "2.5"
        valign = "verticalAlign=bottom;spacingBottom=1;" if kind == "zone" else "verticalAlign=top;spacingTop=1;"
        return ("rounded=1;arcSize=2;whiteSpace=wrap;html=1;container=1;collapsible=0;recursiveResize=0;align=left;"
                f"{valign}spacingLeft=8;fontStyle=1;fontSize=12;fontColor={FG};fillColor={fill};strokeColor={stroke};"
                f"strokeWidth={width};{extra}")
    shape = "shape=cylinder3;boundedLbl=1;size=8;" if kind == "store" else "rounded=1;arcSize=8;"
    base = shape + "whiteSpace=wrap;html=1;fontSize=11;"
    if state == "hl":
        return base + f"fillColor=#ffe8cc;strokeColor={HL};strokeWidth=2.5;fontColor={FG};fontStyle=1;"
    if state == "pend":
        return base + f"fillColor=#ffffff;strokeColor={PEND};dashed=1;fontColor=#aab3bf;"
    if kind == "opt":
        return base + f"fillColor=#ffffff;strokeColor={MUT};dashed=1;fontColor={MUT};"
    if kind == "chip":
        return base + f"fillColor=#eef1f5;strokeColor=#8b96a5;fontColor={FG};"
    return base + f"fillColor=#ffffff;strokeColor={FG};fontColor={FG};"


def _label(lines, state):
    """'~' 로 시작하는 줄은 작은 고정폭 글씨로 쓴다."""
    out = []
    for line in [lines] if isinstance(lines, str) else lines:
        if line.startswith("~"):
            color = "" if state == "pend" else f' color="{MUT}"'
            out.append(f'<font face="Courier New" style="font-size:10px"{color}>{E(line[1:])}</font>')
        else:
            out.append(E(line))
    return "<br>".join(out)


def _edge_style(kind, state, elbow):
    style = ("edgeStyle=orthogonalEdgeStyle;" if elbow else "") + "rounded=0;html=1;"
    optional = kind.startswith("opt")
    base = kind[3:] if optional else kind
    if state == "pend":
        return style + f"strokeColor={PEND};dashed=1;strokeWidth=1;endArrow=none;"
    if optional and state != "hl":
        return style + f"strokeColor={MUT};dashed=1;dashPattern=2 3;strokeWidth=1;endArrow=open;endSize=5;"
    color = HL if state == "hl" else {"flow": ACC, "rel": MUT, "thin": FG}[base]
    width = {"flow": 2.2, "rel": 1.2, "thin": 1}[base] + (0.8 if state == "hl" else 0)
    arrow = {"flow": "endArrow=block;endFill=1;endSize=5;", "rel": "dashed=1;endArrow=open;endSize=6;",
             "thin": "endArrow=block;endFill=1;endSize=4;"}[base]
    return style + f"strokeColor={color};strokeWidth={width};" + arrow


def _wrap(name, cells):
    head = (f'<mxfile host="app.diagrams.net"><diagram id="{name}" name="{name}"><mxGraphModel dx="1200" dy="800" '
            'grid="0" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="0" pageScale="1" math="0" '
            'shadow="0"><root><mxCell id="0"/><mxCell id="1" parent="0"/>')
    return "\n".join([head, *cells, "</root></mxGraphModel></diagram></mxfile>"]) + "\n"


def render_frame(model, index, name):
    """index: 1부터 세는 단계 번호. None 이면 완성 그림."""
    nodes, edges, steps = model["nodes"], model["edges"], model["steps"]
    order = {str(s["key"]): i for i, s in enumerate(steps, 1)}
    extra = set(steps[index - 1].get("extra", [])) if index else set()
    by_id = {n["id"]: n for n in nodes}

    def state(item, optional):
        if index is None:
            return "norm"
        first = order.get(str(item.get("step")), 0)
        if item["id"] in extra or first == index:
            return "hl"
        if optional:
            return "norm"
        return "pend" if first > index else "norm"

    cells = []
    for n in nodes:
        kind = n.get("kind", "box")
        st = state(n, kind == "opt")
        parent = by_id.get(n.get("parent"))
        ox, oy = (parent["x"], parent["y"]) if parent else (0, 0)
        pid = f'{name}-{parent["id"]}' if parent else "1"
        cells.append(f'<mxCell id="{name}-{n["id"]}" value="{E(_label(n.get("label", n["id"]), st), quote=True)}" '
                     f'style="{_node_style(kind, st)}" vertex="1" parent="{pid}"><mxGeometry x="{n["x"] - ox}" '
                     f'y="{n["y"] - oy}" width="{n["w"]}" height="{n["h"]}" as="geometry"/></mxCell>')
    for e in edges:
        kind = e.get("kind", "flow")
        pts = e["points"]

        def frac(node, pt):
            return (round(min(1, max(0, (pt[0] - node["x"]) / node["w"])), 3),
                    round(min(1, max(0, (pt[1] - node["y"]) / node["h"])), 3))

        (ex, ey), (nx, ny) = frac(by_id[e["from"]], pts[0]), frac(by_id[e["to"]], pts[-1])
        mid = "".join(f'<mxPoint x="{x}" y="{y}"/>' for x, y in pts[1:-1])
        array = f'<Array as="points">{mid}</Array>' if mid else ""
        cells.append(f'<mxCell id="{name}-{e["id"]}" value="{E(e.get("label", ""), quote=True)}" '
                     f'style="{_edge_style(kind, state(e, kind.startswith("opt")), bool(mid))}labelBackgroundColor=#ffffff;'
                     f'fontSize=10;fontColor={MUT};exitX={ex};exitY={ey};exitDx=0;exitDy=0;entryX={nx};entryY={ny};'
                     f'entryDx=0;entryDy=0;" edge="1" parent="1" source="{name}-{e["from"]}" target="{name}-{e["to"]}">'
                     f'<mxGeometry relative="1" as="geometry">{array}</mxGeometry></mxCell>')
    texts = list(model.get("texts", []))
    legend = model.get("legend")
    if legend:
        text = (model.get("legend_step") or LEGEND_STEP) if index else (model.get("legend_full") or LEGEND_FULL)
        texts.append({"text": text, "x": legend["x"], "y": legend["y"], "anchor": "middle"})
    for i, t in enumerate(texts):
        width = text_width(t["text"]) + 14
        left = t["x"] if t.get("anchor", "start") == "start" else t["x"] - width / 2
        align = "left" if t.get("anchor", "start") == "start" else "center"
        cells.append(f'<mxCell id="{name}-txt{i}" value="{E(t["text"], quote=True)}" style="text;html=1;align={align};'
                     f'verticalAlign=middle;strokeColor=none;fillColor=none;fontColor={MUT};fontSize=11;" vertex="1" '
                     f'parent="1"><mxGeometry x="{left:g}" y="{t["y"] - 12}" width="{width:g}" height="24" as="geometry"/></mxCell>')
    if index:
        step = steps[index - 1]
        badge = step.get("badge") or f'{step["key"]} 단계'
        on = by_id.get(model.get("badge_on")) or next(n for n in nodes if n.get("parent") is None)
        width = text_width(badge, 6.6) + 22
        cells.append(f'<mxCell id="{name}-badge" value="{E(badge, quote=True)}" style="rounded=1;arcSize=50;whiteSpace=wrap;'
                     f'html=1;fillColor={HL};strokeColor=none;fontColor=#ffffff;fontSize=11;fontStyle=1;" vertex="1" '
                     f'parent="1"><mxGeometry x="{on["x"] + on["w"] - 10 - width:g}" y="{on["y"] + 6}" width="{width:g}" '
                     f'height="20" as="geometry"/></mxCell>')
    return _wrap(name, cells)


# ---------------------------------------------------------------- 플로우차트

FLOW_SIZE = {"start": (130, 36), "end": (130, 36), "step": (200, 48), "decision": (170, 76), "error": (200, 48)}
FLOW_STYLE = {
    "start": f"rounded=1;arcSize=50;fillColor=#eef1f5;strokeColor=#8b96a5;fontColor={FG};",
    "end": f"rounded=1;arcSize=50;fillColor=#eef1f5;strokeColor=#8b96a5;fontColor={FG};",
    "step": f"rounded=1;arcSize=8;fillColor=#ffffff;strokeColor={FG};fontColor={FG};",
    "decision": f"rhombus;fillColor=#eef5fd;strokeColor={ACC};fontColor={FG};",
    "error": "rounded=1;arcSize=8;fillColor=#fdecea;strokeColor=#c92a2a;fontColor=#c92a2a;",
}
COL_W, ROW_H = 260, 104


def render_flow(model, name):
    """col/row 격자에 놓는 위→아래 플로우차트. 노드 순서가 row 기본값이다."""
    flow = model["flow"]
    place = {}
    cells = []
    kinds = {n["id"]: n.get("type", "step") for n in flow["nodes"]}
    for i, n in enumerate(flow["nodes"]):
        kind = n.get("type", "step")
        w, h = FLOW_SIZE[kind]
        cx, cy = n.get("col", 0) * COL_W, n.get("row", i) * ROW_H
        place[n["id"]] = (n.get("col", 0), n.get("row", i), cx, cy, w, h)
        label = (f'{n["step"]}. ' if n.get("step") is not None else "") + n.get("label", n["id"])
        cells.append(f'<mxCell id="{name}-{n["id"]}" value="{E(E(label), quote=True)}" style="{FLOW_STYLE[kind]}whiteSpace=wrap;'
                     f'html=1;fontSize=11;" vertex="1" parent="1"><mxGeometry x="{cx - w / 2:g}" y="{cy - h / 2:g}" '
                     f'width="{w}" height="{h}" as="geometry"/></mxCell>')
    min_x = min(cx - w / 2 for _, _, cx, _, w, _ in place.values())
    for i, e in enumerate(flow.get("edges", [])):
        sc, sr, sx, sy, sw, sh = place[e["from"]]
        tc, tr, tx, ty, tw, th = place[e["to"]]
        points = ""
        if sc == tc and tr > sr:        # 아래로
            ports = "exitX=0.5;exitY=1;entryX=0.5;entryY=0;"
        elif sr == tr:                  # 옆으로
            ports = "exitX=1;exitY=0.5;entryX=0;entryY=0.5;" if tc > sc else "exitX=0;exitY=0.5;entryX=1;entryY=0.5;"
        elif tr > sr and kinds[e["from"]] == "decision":   # 분기에서 옆 칸 아래로: 옆으로 나가 위로 들어감
            ports = ("exitX=1;" if tc > sc else "exitX=0;") + "exitY=0.5;entryX=0.5;entryY=0;"
        elif tr > sr:                   # 옆 칸에서 합류: 아래로 나가 옆으로 들어감
            ports = "exitX=0.5;exitY=1;" + ("entryX=0;" if tc > sc else "entryX=1;") + "entryY=0.5;"
        else:                           # 위로 되돌아감: 왼쪽 바깥으로 돌린다
            ports = "exitX=0;exitY=0.5;entryX=0;entryY=0.5;"
            x = min_x - 40
            points = f'<Array as="points"><mxPoint x="{x:g}" y="{sy:g}"/><mxPoint x="{x:g}" y="{ty:g}"/></Array>'
        cells.append(f'<mxCell id="{name}-e{i}" value="{E(e.get("label", ""), quote=True)}" style="edgeStyle=orthogonalEdgeStyle;'
                     f'rounded=0;html=1;strokeColor={FG};strokeWidth=1.2;endArrow=block;endFill=1;endSize=5;fontSize=10;'
                     f'fontColor={MUT};labelBackgroundColor=#ffffff;{ports}exitDx=0;exitDy=0;entryDx=0;entryDy=0;" edge="1" '
                     f'parent="1" source="{name}-{e["from"]}" target="{name}-{e["to"]}"><mxGeometry relative="1" '
                     f'as="geometry">{points}</mxGeometry></mxCell>')
    return _wrap(name, cells)


# ---------------------------------------------------------------- 페이지 뼈대

def page_skeleton(model):
    """Confluence 로 올릴 markdown 뼈대. 명세 표와 설명은 사람이(에이전트가) 채운다."""
    name = model["name"]
    out = [f"<{model.get('title', name)}: 무엇을 하는 API 인지 한두 문장>", "## 전체 구성도",
           f"![전체 구성도](drawio:{name}-full.drawio)"]
    if model.get("flow"):
        out += ["## 처리 흐름", f"![처리 흐름](drawio:{name}-flow.drawio)"]
    out.append("## 단계별 명세와 구성")
    for s in model["steps"]:
        title = f'{s["key"]}. {s.get("title", "")}'.strip()
        if s.get("when"):
            title += f' ({s["when"]})'
        out += [f"### {title}", s.get("call") and f'`{s["call"]}`' or "<호출·처리 대상>",
                "| 항목 | 내용 |\n|---|---|\n| 입력 | |\n| 처리 | |\n| 출력 | |\n| 실패 시 | |",
                f'![{title.replace("[", "(").replace("]", ")")}](drawio:{name}-{slug(s["key"])}.drawio)']
    rows = "\n".join(f'| {s["key"]} | {s.get("title", "")} | {s.get("call", "")} | {s.get("when", "")} |' for s in model["steps"])
    out += ["## 단계 목록", "| 단계 | 하는 일 | 호출·처리 대상 | 조건 |\n|---|---|---|---|\n" + rows, "## 근거", "- <코드 경로, 문서 링크>"]
    return "\n\n".join(out) + "\n"


def build(model, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    name = model["name"]
    written = []
    files = [(f"{name}-full", None)] + [(f'{name}-{slug(s["key"])}', i) for i, s in enumerate(model["steps"], 1)]
    for file_name, index in files:
        (out / f"{file_name}.drawio").write_text(render_frame(model, index, file_name), encoding="utf-8")
        written.append(f"{file_name}.drawio")
    if model.get("flow"):
        (out / f"{name}-flow.drawio").write_text(render_flow(model, f"{name}-flow"), encoding="utf-8")
        written.append(f"{name}-flow.drawio")
    return written


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model")
    parser.add_argument("-o", "--out", help="그림을 쓸 디렉터리")
    parser.add_argument("--page", help="markdown 뼈대를 쓸 경로 (이미 있으면 덮어쓰지 않는다)")
    parser.add_argument("--check", action="store_true", help="검사만 한다")
    args = parser.parse_args(argv)
    model = load(args.model)
    errors = check(model)
    for error in errors:
        print("ERROR", error, file=sys.stderr)
    if errors:
        return 1
    if args.check:
        print("ok")
        return 0
    if not args.out:
        parser.error("-o 가 필요합니다")
    written = build(model, args.out)
    print(f"wrote {len(written)} files to {args.out}")
    if args.page:
        page = Path(args.page)
        if page.exists():
            print(f"skip page: {page} 가 이미 있습니다", file=sys.stderr)
        else:
            page.write_text(page_skeleton(model), encoding="utf-8")
            print(f"wrote {page}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
