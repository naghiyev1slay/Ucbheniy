"""Рисование схем для отчётов: блок-схемы (ГОСТ 19.701), схемы БД, диаграммы классов, архитектура, графики.
Всё рисуется локально, без интернета: Claude присылает только описание схемы в JSON."""
import io
import math
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

S = 2  # масштаб для чёткости при печати
LINE = (0, 0, 0)
BG = (255, 255, 255)


def _font(size, bold=False):
    names = (["arialbd.ttf", "DejaVuSans-Bold.ttf"] if bold else ["arial.ttf", "DejaVuSans.ttf"])
    dirs = ["C:/Windows/Fonts", "/usr/share/fonts/truetype/dejavu", "/Library/Fonts", "/System/Library/Fonts/Supplemental"]
    for d in dirs:
        for n in names:
            p = Path(d) / n
            if p.exists():
                return ImageFont.truetype(str(p), size * S)
    return ImageFont.load_default()


F = _font(13)
FB = _font(13, True)
FS = _font(11)


def _w(text, font=F):
    return font.getlength(text) if hasattr(font, "getlength") else len(text) * 7 * S


def wrap(text, width, font=F):
    out = []
    for para in str(text).split("\n"):
        line = ""
        for word in para.split():
            cand = (line + " " + word).strip()
            if _w(cand, font) <= width or not line:
                line = cand
            else:
                out.append(line)
                line = word
        out.append(line)
    return out or [""]


def _text_block(d, cx, cy, lines, font=F):
    lh = int(font.size * 1.25)
    y = cy - lh * len(lines) / 2
    for ln in lines:
        d.text((cx - _w(ln, font) / 2, y), ln, fill=LINE, font=font)
        y += lh


def _arrow(d, a, b, head=True):
    d.line([a, b], fill=LINE, width=2 * S // 2 + 1)
    if head:
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        L = 9 * S
        p1 = (b[0] - L * math.cos(ang - 0.4), b[1] - L * math.sin(ang - 0.4))
        p2 = (b[0] - L * math.cos(ang + 0.4), b[1] - L * math.sin(ang + 0.4))
        d.polygon([b, p1, p2], fill=LINE)


def _poly(d, pts):
    d.line(pts + [pts[0]], fill=LINE, width=2 * S // 2 + 1)


def _save(img):
    bio = io.BytesIO()
    img.save(bio, "PNG", dpi=(220, 220))
    return bio.getvalue()


# ---------- блок-схема ----------
# ГОСТ 19.701: ширина блока b = 1,5 высоты a; терминатор (начало/конец) высотой a/2
BW, BH, GAP = 165 * S, 110 * S, 26 * S


class Node:
    def __init__(self, step):
        self.s = step
        t = step.get("t", "process")
        self.t = t
        lh = int(F.size * 1.25)
        if t in ("if", "loop"):
            self.lines = wrap(step.get("text", ""), BW * 0.62)
            self.dw = BW
            self.dh = max(BH, lh * len(self.lines) * 2 + 10 * S)
            self.dw = max(BW, self.dh * 1.5)
        else:
            self.lines = wrap(step.get("text", ""), BW - 24 * S)
        need = lh * len(self.lines) + 18 * S
        self.bh = max(BH // 2, need) if t in ("start", "end") else max(BH, need)
        if t == "if":
            self.yes = Seq(step.get("yes") or [])
            self.no = Seq(step.get("no") or [])
            self.offL = max(self.yes.wr + GAP // 2, self.dw / 2 + 14 * S) if self.yes.items else self.dw / 2 + 14 * S
            self.offR = max(self.no.wl + GAP // 2, self.dw / 2 + 14 * S) if self.no.items else self.dw / 2 + 14 * S
            self.wl = self.offL + (self.yes.wl if self.yes.items else 0)
            self.wr = self.offR + (self.no.wr if self.no.items else 0)
            self.h = self.dh + GAP + max(self.yes.h, self.no.h, 0) + GAP
        elif t == "loop":
            self.body = Seq(step.get("body") or [])
            self.wl = max(self.body.wl, self.dw / 2) + 28 * S
            self.wr = max(self.body.wr, self.dw / 2) + 34 * S
            self.h = self.dh + GAP + self.body.h + GAP + 14 * S
        else:
            self.wl = self.wr = BW / 2
            self.h = self.bh

    def draw(self, d, cx, y):
        t = self.t
        if t in ("start", "end"):
            r = self.bh / 2
            d.rounded_rectangle([cx - BW / 2, y, cx + BW / 2, y + self.bh], radius=r, outline=LINE, width=2 * S // 2 + 1)
        elif t == "io":
            k = 16 * S
            _poly(d, [(cx - BW / 2 + k, y), (cx + BW / 2, y), (cx + BW / 2 - k, y + self.bh), (cx - BW / 2, y + self.bh)])
        elif t == "sub":
            d.rectangle([cx - BW / 2, y, cx + BW / 2, y + self.bh], outline=LINE, width=2 * S // 2 + 1)
            d.line([(cx - BW / 2 + 12 * S, y), (cx - BW / 2 + 12 * S, y + self.bh)], fill=LINE, width=2)
            d.line([(cx + BW / 2 - 12 * S, y), (cx + BW / 2 - 12 * S, y + self.bh)], fill=LINE, width=2)
        elif t in ("if", "loop"):
            dw, dh = self.dw, self.dh
            _poly(d, [(cx, y), (cx + dw / 2, y + dh / 2), (cx, y + dh), (cx - dw / 2, y + dh / 2)])
            _text_block(d, cx, y + dh / 2, self.lines)
            if t == "if":
                return self._draw_if(d, cx, y)
            return self._draw_loop(d, cx, y)
        else:
            d.rectangle([cx - BW / 2, y, cx + BW / 2, y + self.bh], outline=LINE, width=2 * S // 2 + 1)
        _text_block(d, cx, y + self.bh / 2, self.lines)

    def _draw_if(self, d, cx, y):
        dw, dh = self.dw, self.dh
        mid = y + dh / 2
        lx, rx = cx - self.offL, cx + self.offR
        top = y + dh + GAP
        merge = y + self.h - GAP / 2
        d.line([(cx - dw / 2, mid), (lx, mid)], fill=LINE, width=2)
        d.text((cx - dw / 2 - 26 * S, mid - 18 * S), "Да", fill=LINE, font=FS)
        d.line([(cx + dw / 2, mid), (rx, mid)], fill=LINE, width=2)
        d.text((cx + dw / 2 + 6 * S, mid - 18 * S), "Нет", fill=LINE, font=FS)
        for axis, seq in ((lx, self.yes), (rx, self.no)):
            if seq.items:
                _arrow(d, (axis, mid), (axis, top))
                end = seq.draw(d, axis, top)
                d.line([(axis, end), (axis, merge)], fill=LINE, width=2)
            else:
                d.line([(axis, mid), (axis, merge)], fill=LINE, width=2)
        d.line([(lx, merge), (cx, merge)], fill=LINE, width=2)
        _arrow(d, (rx, merge), (cx + 2 * S, merge))  # линия справа налево: по ГОСТ со стрелкой
        return merge

    def _draw_loop(self, d, cx, y):
        dw, dh = self.dw, self.dh
        mid = y + dh / 2
        top = y + dh + GAP
        _arrow(d, (cx, y + dh), (cx, top))
        d.text((cx + 6 * S, y + dh + 2 * S), "Да", fill=LINE, font=FS)
        end = self.body.draw(d, cx, top)
        back_x = cx - self.wl + 6 * S
        # линия возврата идёт влево и вверх: по ГОСТ 19.701 на таких направлениях нужны стрелки
        d.line([(cx, end), (cx, end + 10 * S)], fill=LINE, width=2)
        _arrow(d, (cx, end + 10 * S), (back_x, end + 10 * S))
        _arrow(d, (back_x, end + 10 * S), (back_x, y - 10 * S))
        d.line([(back_x, y - 10 * S), (cx, y - 10 * S)], fill=LINE, width=2)
        _arrow(d, (cx, y - 10 * S), (cx, y))
        exit_x = cx + self.wr - 6 * S
        d.text((cx + dw / 2 + 6 * S, mid - 18 * S), "Нет", fill=LINE, font=FS)
        d.line([(cx + dw / 2, mid), (exit_x, mid), (exit_x, y + self.h)], fill=LINE, width=2)
        _arrow(d, (exit_x, y + self.h), (cx + 2 * S, y + self.h))
        return y + self.h


class Seq:
    def __init__(self, steps):
        self.items = [Node(s) for s in steps if isinstance(s, dict)]
        self.wl = max([n.wl for n in self.items] or [BW / 2])
        self.wr = max([n.wr for n in self.items] or [BW / 2])
        self.h = sum(n.h for n in self.items) + GAP * max(0, len(self.items) - 1)

    def draw(self, d, cx, y):
        for i, n in enumerate(self.items):
            r = n.draw(d, cx, y)
            y = (r if r is not None and n.t in ("if", "loop") else y + n.h)
            if n.t == "if":
                y = r
            if i < len(self.items) - 1:
                _arrow(d, (cx, y), (cx, y + GAP))
                y += GAP
        return y


def flowchart(spec):
    steps = spec.get("steps") or []
    if not steps or steps[0].get("t") != "start":
        steps = [{"t": "start", "text": "Начало"}] + steps
    if steps[-1].get("t") != "end":
        steps = steps + [{"t": "end", "text": "Конец"}]
    seq = Seq(steps)
    pad = 30 * S
    W, H = int(seq.wl + seq.wr + 2 * pad), int(seq.h + 2 * pad + 20 * S)
    img = Image.new("RGB", (max(W, 300 * S), H), BG)
    d = ImageDraw.Draw(img)
    seq.draw(d, pad + seq.wl + max(0, (300 * S - W) / 2), pad)
    return _save(img)


# ---------- сущности: схема БД и диаграмма классов ----------
def _boxes(items, title_key, rows_fn, min_w=170 * S):
    out = []
    lh = int(F.size * 1.3)
    for it in items:
        rows = rows_fn(it)
        title = str(it.get(title_key, ""))
        w = max([min_w, _w(title, FB) + 30 * S] + [_w(r[0], F) + 30 * S for r in rows])
        h = 34 * S + lh * max(1, len(rows)) + 10 * S
        out.append({"name": title, "rows": rows, "w": w, "h": h})
    return out


def _above(r, er_mode):
    """Какой блок рисовать выше: (верхний, нижний)."""
    a, b, k = r.get("from"), r.get("to"), str(r.get("kind", "")).lower()
    if er_mode:
        k = k.replace("m", "n")
        return (b, a) if k in ("n:1", "*:1") else (a, b)
    if k in ("inherit", "implement"):
        return b, a  # родитель выше
    return a, b  # владелец или вызывающий выше


def _layout(boxes, rels, er_mode=False, max_row=4, hgap=60 * S):
    """Слоистая раскладка: ряды по связям, порядок в ряду по соседям, у каждой линии свой порт и своя полоса."""
    by = {b["name"]: b for b in boxes}
    names = [b["name"] for b in boxes]
    edges = []
    for r in rels:
        if r.get("from") in by and r.get("to") in by and r.get("from") != r.get("to"):
            edges.append(r)
    # ориентированный граф «выше-ниже» без циклов
    down = {n: [] for n in names}
    for r in edges:
        u, v = _above(r, er_mode)
        down[u].append(v)
    state, dag = {}, {n: [] for n in names}

    def dfs(u):
        state[u] = 1
        for v in down[u]:
            if state.get(v) == 1:
                continue  # обратное ребро рвёт цикл
            dag[u].append(v)
            if v not in state:
                dfs(v)
        state[u] = 2
    deg = {n: 0 for n in names}
    for r in edges:
        deg[r["from"]] += 1
        deg[r["to"]] += 1
    for n in sorted(names, key=lambda n: -deg[n]):
        if n not in state:
            dfs(n)
    layer = {n: 0 for n in names}
    changed = True
    while changed:
        changed = False
        for u in names:
            for v in dag[u]:
                if layer[v] < layer[u] + 1:
                    layer[v] = layer[u] + 1
                    changed = True
    # блоки только с потомками опускаем к ближайшему потомку: родитель встаёт прямо над ним
    parents = {v for u in names for v in dag[u]}
    for u in sorted(names, key=lambda n: -layer[n]):
        if u not in parents and dag[u]:
            layer[u] = max(layer[u], min(layer[v] for v in dag[u]) - 1)
    rows = {}
    for n in names:
        rows.setdefault(layer[n], []).append(n)
    rows = [rows[k] for k in sorted(rows)]
    # длинные ряды переносим
    fixed = []
    for row in rows:
        while len(row) > max_row:
            fixed.append(row[:max_row])
            row = row[max_row:]
        fixed.append(row)
    rows = fixed
    nb = {n: set() for n in names}
    for r in edges:
        nb[r["from"]].add(r["to"])
        nb[r["to"]].add(r["from"])
    # порядок в ряду: барицентр соседей, несколько проходов вниз и вверх
    for _ in range(4):
        for seq in (range(1, len(rows)), range(len(rows) - 2, -1, -1)):
            for i in seq:
                pos = {n: j for k, row in enumerate(rows) if k != i for j, n in enumerate(row)}
                def key(n, i=i):
                    xs = [pos[m] for m in nb[n] if m in pos]
                    return sum(xs) / len(xs) if xs else rows[i].index(n)
                rows[i].sort(key=key)
    def layer_cross(rows):
        """Пересечения рёбер между соседними рядами по порядку блоков (классический подсчёт для двух слоёв)."""
        pos = {n: (i, j) for i, row in enumerate(rows) for j, n in enumerate(row)}
        tot = 0
        for i in range(len(rows) - 1):
            es = [(pos[r["from"]][1], pos[r["to"]][1]) if pos[r["from"]][0] == i else (pos[r["to"]][1], pos[r["from"]][1])
                  for r in edges if {pos[r["from"]][0], pos[r["to"]][0]} == {i, i + 1}]
            tot += sum(1 for x in range(len(es)) for y in range(x + 1, len(es))
                       if (es[x][0] - es[y][0]) * (es[x][1] - es[y][1]) < 0)
        return tot

    def transpose(rows):
        """DIAG-01: меняем местами соседей в ряду, пока это уменьшает пересечения."""
        rows = [list(r) for r in rows]
        best = layer_cross(rows)
        for _ in range(6):
            better = False
            for row in rows:
                for j in range(len(row) - 1):
                    row[j], row[j + 1] = row[j + 1], row[j]
                    c = layer_cross(rows)
                    if c < best:
                        best, better = c, True
                    else:
                        row[j], row[j + 1] = row[j + 1], row[j]
            if not better:
                break
        return rows

    def route(rows):
        ri = {n: (i, j) for i, row in enumerate(rows) for j, n in enumerate(row)}
        # стороны подключения
        plan = []
        for r in edges:
            a, b = r["from"], r["to"]
            (ra, ca), (rb, cb) = ri[a], ri[b]
            if ra == rb and abs(ca - cb) == 1:
                sa, sb = ("R", "L") if ca < cb else ("L", "R")
                plan.append([r, sa, sb, "side"])
            elif ra == rb:
                plan.append([r, "T", "T", "over"])
            elif ra < rb:
                plan.append([r, "B", "T", "down" if rb - ra == 1 else "skip"])
            else:
                plan.append([r, "T", "B", "up" if ra - rb == 1 else "skip"])
        # полосы в промежутках между рядами: gap i лежит над рядом i
        gap_use = {i: 0 for i in range(len(rows) + 1)}
        for e in plan:
            r, sa, sb, mode = e
            ra, rb = ri[r["from"]][0], ri[r["to"]][0]
            if mode == "over":
                gap_use[ra] += 1
            elif mode in ("down", "up"):
                gap_use[max(ra, rb)] += 1
            elif mode == "skip":
                gap_use[min(ra, rb) + 1] += 1
                gap_use[max(ra, rb)] += 1
        n_skip = sum(1 for e in plan if e[3] == "skip")
        margin = 40 * S
        left = margin + n_skip * 18 * S
        gaps = [max(64 * S, 60 * S + gap_use[i] * 16 * S) for i in range(len(rows) + 1)]
        gaps[0] = margin + gap_use[0] * 16 * S
        gaps[-1] = margin
        widths = [sum(by[n]["w"] for n in row) + hgap * (len(row) - 1) for row in rows]
        W = int(left + max(widths or [0]) + margin)
        y = gaps[0]
        row_y = []
        for i, row in enumerate(rows):
            x = left + (max(widths) - widths[i]) / 2
            h = max(by[n]["h"] for n in row)
            row_y.append((y, h))
            for n in row:
                by[n]["x"], by[n]["y"] = x, y
                x += by[n]["w"] + hgap
            y += h + gaps[i + 1]
        H = int(y - gaps[-1] + margin)
        # порты: равномерно по стороне, порядок по положению второго конца
        ports = {}
        for idx, (r, sa, sb, mode) in enumerate(plan):
            for end, side, other in (("from", sa, r["to"]), ("to", sb, r["from"])):
                o = by[other]
                k = (o["x"] + o["w"] / 2) if side in "TB" else (o["y"] + o["h"] / 2)
                if mode == "skip":
                    k = -1e9 - idx  # обходная линия уходит влево, ей крайний левый порт: иначе она пересечёт соседние

                ports.setdefault((r[end], side), []).append((k, idx, end))
        pt = {}
        for (n, side), lst in ports.items():
            b = by[n]
            lst.sort()
            cnt = len(lst)
            for j, (_, idx, end) in enumerate(lst):
                f = (j + 1) / (cnt + 1)
                if side == "T":
                    p = (b["x"] + b["w"] * f, b["y"])
                elif side == "B":
                    p = (b["x"] + b["w"] * f, b["y"] + b["h"])
                elif side == "L":
                    p = (b["x"], b["y"] + 30 * S + (min(b["h"], by[n]["h"]) - 30 * S) * f)
                else:
                    p = (b["x"] + b["w"], b["y"] + 30 * S + (b["h"] - 30 * S) * f)
                pt[(idx, end)] = p
        # маршруты
        lanes = {i: 0 for i in range(len(gaps))}

        def lane(i):
            lanes[i] += 1
            if i == 0:
                return row_y[0][0] - 24 * S - (lanes[i] - 1) * 16 * S
            return row_y[i - 1][0] + row_y[i - 1][1] + 30 * S + (lanes[i] - 1) * 16 * S
        paths = []
        skip_k = 0
        # обходные линии получают полосы последними, ближе к целевому ряду: так они не режут обычные связи
        order = [i for i, e in enumerate(plan) if e[3] != "skip"] + [i for i, e in enumerate(plan) if e[3] == "skip"]
        for idx in order:
            r, sa, sb, mode = plan[idx]
            p1, p2 = pt[(idx, "from")], pt[(idx, "to")]
            ra, rb = ri[r["from"]][0], ri[r["to"]][0]
            if mode == "side":
                if abs(p1[1] - p2[1]) < 3 * S:
                    path = [p1, (p2[0], p1[1])]
                else:
                    mx = (p1[0] + p2[0]) / 2
                    path = [p1, (mx, p1[1]), (mx, p2[1]), p2]
            elif mode == "over":
                ly = lane(ra)
                path = [p1, (p1[0], ly), (p2[0], ly), p2]
            elif mode in ("down", "up"):
                if 2 < abs(p1[0] - p2[0]) < 24 * S:
                    mx = (p1[0] + p2[0]) / 2
                    A, B = by[r["from"]], by[r["to"]]
                    if A["x"] + 10 * S < mx < A["x"] + A["w"] - 10 * S and B["x"] + 10 * S < mx < B["x"] + B["w"] - 10 * S:
                        p1, p2 = (mx, p1[1]), (mx, p2[1])
                ly = lane(max(ra, rb))
                path = [p1] if abs(p1[0] - p2[0]) < 2 else [p1, (p1[0], ly), (p2[0], ly)]
                path.append(p2)
            else:
                skip_k += 1
                cx = left - skip_k * 18 * S
                if ra < rb:
                    l1, l2 = lane(ra + 1), lane(rb)
                else:
                    l1, l2 = lane(ra), lane(rb + 1)
                path = [p1, (p1[0], l1), (cx, l1), (cx, l2), (p2[0], l2), p2]
            paths.append((r, path))
        return W, H, paths

    # DIAG-01: несколько вариантов порядка, берём тот, где у готовых линий меньше пересечений и наездов на блоки
    cands = [rows, transpose(rows), transpose([list(reversed(r)) for r in rows])]
    best = None
    for cand in cands:
        snap = {n: (by[n].get("x"), by[n].get("y")) for n in names}
        W, H, paths = route(cand)
        g = geometry(paths, [by[n] for n in names])
        score = g["crossings"] * 10 + g["through"] * 40 + g["overlap"] * 100
        if best is None or score < best[0]:
            best = (score, W, H, paths, {n: (by[n]["x"], by[n]["y"]) for n in names}, g)
        for n, (x, y) in snap.items():
            if x is not None:
                by[n]["x"], by[n]["y"] = x, y
    _, W, H, paths, xy, g = best
    for n, (x, y) in xy.items():
        by[n]["x"], by[n]["y"] = x, y
    LAST_GEOMETRY.clear()
    LAST_GEOMETRY.update(g)
    return W, H, paths


LAST_GEOMETRY = {}


def _segs(path):
    return [(path[i], path[i + 1]) for i in range(len(path) - 1)]


def _cross(s1, s2):
    """Пересекаются ли два отрезка во внутренних точках (общие концы и касания не считаются)."""
    (x1, y1), (x2, y2) = s1
    (x3, y3), (x4, y4) = s2
    d = (x2 - x1) * (y4 - y3) - (y2 - y1) * (x4 - x3)
    if abs(d) < 1e-9:
        return False
    t = ((x3 - x1) * (y4 - y3) - (y3 - y1) * (x4 - x3)) / d
    u = ((x3 - x1) * (y2 - y1) - (y3 - y1) * (x2 - x1)) / d
    eps = 0.02
    return eps < t < 1 - eps and eps < u < 1 - eps


def _hits_box(seg, b, pad=2):
    """Отрезок заходит внутрь прямоугольника блока (по краю и в порту можно)."""
    (x1, y1), (x2, y2) = seg
    L, T, R, B = b["x"] + pad, b["y"] + pad, b["x"] + b["w"] - pad, b["y"] + b["h"] - pad
    if abs(x1 - x2) < 1e-6:  # вертикальный
        return L < x1 < R and max(min(y1, y2), T) < min(max(y1, y2), B)
    if abs(y1 - y2) < 1e-6:  # горизонтальный
        return T < y1 < B and max(min(x1, x2), L) < min(max(x1, x2), R)
    return False


def geometry(paths, boxes):
    """DIAG-01: проверка готовой схемы. crossings: пересечения линий разных связей; through: линия проходит
    сквозь чужой блок; overlap: блоки налезают друг на друга."""
    segs = [(k, sg) for k, (_, p) in enumerate(paths) for sg in _segs(p)]
    crossings = sum(1 for i in range(len(segs)) for j in range(i + 1, len(segs))
                    if segs[i][0] != segs[j][0] and _cross(segs[i][1], segs[j][1]))
    through = 0
    for k, (r, p) in enumerate(paths):
        ends = {r.get("from"), r.get("to")}
        for b in boxes:
            if b["name"] in ends:
                continue
            through += sum(1 for sg in _segs(p) if _hits_box(sg, b))
    overlap = sum(1 for i in range(len(boxes)) for j in range(i + 1, len(boxes))
                  if boxes[i]["x"] < boxes[j]["x"] + boxes[j]["w"] and boxes[j]["x"] < boxes[i]["x"] + boxes[i]["w"]
                  and boxes[i]["y"] < boxes[j]["y"] + boxes[j]["h"] and boxes[j]["y"] < boxes[i]["y"] + boxes[i]["h"])
    return {"crossings": crossings, "through": through, "overlap": overlap}


def _edge_point(b, tx, ty):
    cx, cy = b["x"] + b["w"] / 2, b["y"] + b["h"] / 2
    dx, dy = tx - cx, ty - cy
    if dx == 0 and dy == 0:
        return cx, cy
    sx = (b["w"] / 2) / abs(dx) if dx else 1e9
    sy = (b["h"] / 2) / abs(dy) if dy else 1e9
    sc = min(sx, sy)
    return cx + dx * sc, cy + dy * sc


def _draw_boxes(d, boxes, section_split=None):
    lh = int(F.size * 1.3)
    for b in boxes:
        x, y, w, h = b["x"], b["y"], b["w"], b["h"]
        d.rectangle([x, y, x + w, y + h], outline=LINE, width=2 * S // 2 + 1, fill=BG)
        d.text((x + w / 2 - _w(b["name"], FB) / 2, y + 8 * S), b["name"], fill=LINE, font=FB)
        d.line([(x, y + 30 * S), (x + w, y + 30 * S)], fill=LINE, width=2)
        yy = y + 36 * S
        split = section_split(b) if section_split is not None else None
        for i, (txt, under) in enumerate(b["rows"]):
            if split is not None and i == split and i > 0:
                # граница между полями и методами с отступом, чтобы не задевать текст
                d.line([(x, yy + 2 * S), (x + w, yy + 2 * S)], fill=LINE, width=2)
                yy += 8 * S
            d.text((x + 10 * S, yy), txt, fill=LINE, font=F)
            if under:
                d.line([(x + 10 * S, yy + F.size + 2), (x + 10 * S + _w(txt, F), yy + F.size + 2)], fill=LINE, width=2)
            yy += lh


def _dash_line(d, pts, w, dash=8 * S, gap=6 * S):
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        L = math.hypot(x2 - x1, y2 - y1)
        if not L:
            continue
        t = 0.0
        while t < L:
            t2 = min(L, t + dash)
            d.line([(x1 + (x2 - x1) * t / L, y1 + (y2 - y1) * t / L), (x1 + (x2 - x1) * t2 / L, y1 + (y2 - y1) * t2 / L)], fill=LINE, width=w)
            t = t2 + gap


def _end_label(d, tip, nxt, text):
    """Подпись кратности у конца линии: чуть отступив от блока и сбоку от линии."""
    ang = math.atan2(nxt[1] - tip[1], nxt[0] - tip[0])
    cx = tip[0] + 14 * S * math.cos(ang) + 9 * S * math.cos(ang - math.pi / 2)
    cy = tip[1] + 14 * S * math.sin(ang) + 9 * S * math.sin(ang - math.pi / 2)
    tw = _w(text, FB)
    d.text((cx - tw / 2, cy - FB.size / 2 - 2), text, fill=LINE, font=FB)


def er(spec):
    ents = [e for e in (spec.get("entities") or []) if isinstance(e, dict)]

    def rows(e):
        out = []
        for f in e.get("fields") or []:
            if isinstance(f, str):
                f = {"name": f}
            key = (f.get("key") or ("PK" if f.get("pk") else "FK" if f.get("fk") else "")).upper()
            label = str(f.get("name", "")) + (f"  {f.get('type')}" if f.get("type") else "") + (f"  ({key})" if key else "")
            out.append((label, key == "PK"))
        return out
    boxes = _boxes(ents, "name", rows)
    rels = [r for r in (spec.get("relations") or []) if isinstance(r, dict)]
    W, H, paths = _layout(boxes, rels, er_mode=True)
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    lw = 2 * S // 2 + 1
    for r, pts in paths:
        d.line(pts, fill=LINE, width=lw)
        kind = str(r.get("kind", "1:N")).upper().replace("M", "N")
        left, right = (kind.split(":") + ["N"])[:2]
        for tip, nxt, lab in ((pts[0], pts[1], left), (pts[-1], pts[-2], right)):
            _end_label(d, tip, nxt, "∞" if lab.strip() in ("N", "*") else lab.strip())
    _draw_boxes(d, boxes)
    return _save(img)


def classes(spec):
    cls = [c for c in (spec.get("classes") or []) if isinstance(c, dict)]

    def rows(c):
        f = [(str(x), False) for x in (c.get("fields") or [])]
        m = [(str(x), False) for x in (c.get("methods") or [])]
        return f + m
    boxes = _boxes(cls, "name", rows)
    for b, c in zip(boxes, cls):
        b["split"] = len(c.get("fields") or [])
        if b["split"] and c.get("methods"):
            b["h"] += 10 * S
    rels = [r for r in (spec.get("relations") or []) if isinstance(r, dict)]
    W, H, paths = _layout(boxes, rels, hgap=70 * S)
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    lw = 2 * S // 2 + 1
    for r, pts in paths:
        kind = str(r.get("kind", "assoc")).lower()
        pts = list(pts)
        # наконечник у «to», ромб у «from»: укорачиваем крайний отрезок под фигуру
        tip, prev = pts[-1], pts[-2]
        ang = math.atan2(tip[1] - prev[1], tip[0] - prev[0])
        dashed = kind in ("depend", "implement", "dependency")
        if kind in ("inherit", "implement"):
            L = 16 * S
            base = (tip[0] - L * math.cos(ang), tip[1] - L * math.sin(ang))
            pts[-1] = base
        if kind in ("compose", "aggregate", "composition", "aggregation"):
            st, nx = pts[0], pts[1]
            a2 = math.atan2(nx[1] - st[1], nx[0] - st[0])
            L = 13 * S
            q = [st, (st[0] + L * math.cos(a2 - 0.45), st[1] + L * math.sin(a2 - 0.45)),
                 (st[0] + 2 * L * math.cos(a2) * 0.92, st[1] + 2 * L * math.sin(a2) * 0.92),
                 (st[0] + L * math.cos(a2 + 0.45), st[1] + L * math.sin(a2 + 0.45))]
            pts[0] = q[2]
        if dashed:
            _dash_line(d, pts, lw)
        else:
            d.line(pts, fill=LINE, width=lw)
        if kind in ("inherit", "implement"):
            t1 = (base[0] + 9 * S * math.sin(ang), base[1] - 9 * S * math.cos(ang))
            t2 = (base[0] - 9 * S * math.sin(ang), base[1] + 9 * S * math.cos(ang))
            d.polygon([tip, t1, t2], outline=LINE, fill=BG)
            d.line([tip, t1, t2, tip], fill=LINE, width=2)
        elif kind in ("compose", "aggregate", "composition", "aggregation"):
            d.polygon(q, outline=LINE, fill=LINE if kind.startswith("compos") else BG)
            d.line(q + [q[0]], fill=LINE, width=2)
        else:
            L = 10 * S
            d.line([tip, (tip[0] - L * math.cos(ang - 0.45), tip[1] - L * math.sin(ang - 0.45))], fill=LINE, width=lw)
            d.line([tip, (tip[0] - L * math.cos(ang + 0.45), tip[1] - L * math.sin(ang + 0.45))], fill=LINE, width=lw)
        if r.get("label"):
            mid = pts[len(pts) // 2 - 1], pts[len(pts) // 2]
            mx, my = (mid[0][0] + mid[1][0]) / 2, (mid[0][1] + mid[1][1]) / 2
            t = str(r["label"])[:30]
            d.text((mx + 4 * S, my - F.size - 4 * S), t, fill=LINE, font=F)
    _draw_boxes(d, boxes, section_split=lambda b: b.get("split", 0))
    return _save(img)


# ---------- архитектура ----------
def arch(spec):
    nodes = spec.get("nodes") or []
    layers = {}
    for n in nodes:
        layers.setdefault(int(n.get("layer", 0)), []).append(n)
    keys = sorted(layers)
    bw, bh, gx, gy = 200 * S, 64 * S, 50 * S, 70 * S
    maxn = max(len(v) for v in layers.values()) if layers else 1
    W = int(80 * S + maxn * bw + (maxn - 1) * gx)
    H = int(80 * S + len(keys) * bh + (len(keys) - 1) * gy)
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    pos = {}
    for li, k in enumerate(keys):
        row = layers[k]
        total = len(row) * bw + (len(row) - 1) * gx
        x0 = (W - total) / 2
        for i, n in enumerate(row):
            x, y = x0 + i * (bw + gx), 40 * S + li * (bh + gy)
            pos[n.get("id")] = {"x": x, "y": y, "w": bw, "h": bh}
    for e in spec.get("edges") or []:
        a, b = pos.get(e.get("from")), pos.get(e.get("to"))
        if not a or not b:
            continue
        p1 = _edge_point(a, b["x"] + bw / 2, b["y"] + bh / 2)
        p2 = _edge_point(b, a["x"] + bw / 2, a["y"] + bh / 2)
        _arrow(d, p1, p2)
        if e.get("text"):
            mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
            d.text((mx + 6 * S, my - 8 * S), e["text"], fill=LINE, font=FS)
    for n in nodes:
        p = pos[n.get("id")]
        d.rounded_rectangle([p["x"], p["y"], p["x"] + bw, p["y"] + bh], radius=10 * S, outline=LINE, width=2 * S // 2 + 1, fill=BG)
        _text_block(d, p["x"] + bw / 2, p["y"] + bh / 2, wrap(n.get("text", ""), bw - 20 * S))
    return _save(img)


# ---------- графики ----------
def _num(v):
    if isinstance(v, (int, float)):
        return float(v)
    t = re.sub(r"[^\d,.\-−]", "", str(v)).replace("−", "-").replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return 0.0


def chart(spec):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    x = [str(v) for v in spec.get("x") or []]
    series = [dict(s, values=[_num(v) for v in (s.get("values") or [])]) for s in (spec.get("series") or []) if isinstance(s, dict)]
    kind = spec.get("kind", "bar")
    if kind == "pie" and series:
        vals = series[0]["values"]
        # круговая не умеет минус и одни нули: рисуем столбцы, чтобы шаг не падал
        if not vals or any(v < 0 for v in vals) or sum(vals) <= 0:
            kind = "bar"
    fig, ax = plt.subplots(figsize=(7, 4.2), dpi=200)
    if kind == "pie" and series:
        vals = series[0]["values"]
        lab = (x + [""] * len(vals))[:len(vals)]
        ax.pie(vals, labels=lab, autopct="%1.0f%%", startangle=90,
               colors=["#4c72b0", "#dd8452", "#55a868", "#c44e52", "#8172b3", "#937860", "#da8bc3"])
        ax.axis("equal")
    else:
        n = max(1, len(series))
        width = 0.8 / n
        for i, s in enumerate(series):
            vals = s.get("values") or []
            if kind == "line":
                ax.plot(x[:len(vals)], vals, marker="o", label=s.get("name", ""))
            else:
                idx = [j + (i - (n - 1) / 2) * width for j in range(len(vals))]
                bars = ax.bar(idx, vals, width=width, label=s.get("name", ""))
                ax.bar_label(bars, fmt="%g", fontsize=8, padding=2)
        if any(v < 0 for s_ in series for v in s_["values"]):
            ax.axhline(0, color="#333", linewidth=0.8)
        if kind != "line":
            ax.set_xticks(range(len(x)), x)
        ax.set_xlabel(spec.get("xlabel", ""))
        ax.set_ylabel(spec.get("ylabel", ""))
        ax.grid(axis="y", alpha=0.3)
        ax.spines[["top", "right"]].set_visible(False)
        if n > 1 or (series and series[0].get("name")):
            ax.legend(frameon=False)
    fig.tight_layout()
    bio = io.BytesIO()
    fig.savefig(bio, format="png", facecolor="white")
    plt.close(fig)
    return bio.getvalue()


RENDERERS = {"flowchart": flowchart, "er": er, "class": classes, "arch": arch, "chart": chart}


def render(spec):
    t = (spec or {}).get("type")
    if t not in RENDERERS:
        raise ValueError(f"неизвестный тип схемы: {t}")
    return RENDERERS[t](spec)


# ---------- схема ответа модели для structured outputs ----------
def _obj(props, req=()):
    return {"type": "object", "properties": props, "required": list(req), "additionalProperties": False}


def _arr(item):
    return {"type": "array", "items": item}


def figure_schema(depth=4):
    """JSON-схема всех типов рисунков. Рекурсию схема не допускает, поэтому вложенность шагов блок-схемы ограничена."""
    S_ = {"type": "string"}
    defs = {}
    for lvl in range(depth, -1, -1):
        props = {"t": {"type": "string", "enum": ["start", "end", "process", "io", "if", "loop", "sub"]}, "text": S_}
        if lvl < depth:
            child = {"$ref": f"#/$defs/step{lvl + 1}"}
            props.update(yes=_arr(child), no=_arr(child), body=_arr(child))
        defs[f"step{lvl}"] = _obj(props, ["t", "text"])
    rel = _obj({"from": S_, "to": S_, "kind": S_, "label": S_, "text": S_}, ["from", "to"])
    field = _obj({"name": S_, "type": S_, "key": {"type": "string", "enum": ["", "PK", "FK"]}}, ["name"])
    schema = _obj({
        "type": {"type": "string", "enum": ["flowchart", "er", "class", "arch", "chart", "skip"]},
        "steps": _arr({"$ref": "#/$defs/step0"}),
        "entities": _arr(_obj({"name": S_, "fields": _arr(field)}, ["name", "fields"])),
        "classes": _arr(_obj({"name": S_, "fields": _arr(S_), "methods": _arr(S_)}, ["name"])),
        "relations": _arr(rel),
        "nodes": _arr(_obj({"id": S_, "text": S_, "layer": {"type": "integer"}}, ["id", "text"])),
        "edges": _arr(rel),
        "kind": {"type": "string", "enum": ["bar", "line", "pie"]},
        "x": _arr(S_),
        "series": _arr(_obj({"name": S_, "values": _arr({"type": "number"})}, ["values"])),
        "xlabel": S_, "ylabel": S_,
    }, ["type"])
    schema["$defs"] = defs
    return schema
