#!/usr/bin/env python3
"""render_map.py -- draw the Bitsy room graph of a generated game as SVG maps.

Usage:
    python3 tools/render_map.py [output/<game>] [--labels] [--columns]

Reads <out>/summary.json (written by generate.py) and writes ONE SVG PER LEVEL:
<out>/map_level1.svg, map_level2.svg, ...

The room graph is directed: every EXT prop is a one-way Bitsy exit. The default
layout is force-directed (Fruchterman-Reingold, grid-approximated repulsion), so
positions emerge from connectivity alone; solution-route edges get much stronger,
shorter springs so the cloud arranges around the route. --columns gives the old
BFS-depth columns, --labels adds room ids to the nodes.

Each SVG header also shows a small thumbnail of the PuzzleScript level itself.

Colors / marks:
  green  room can still reach a win room (reverse-reachable from a win room) --
         drawn ON TOP of the red, dominant; connections slightly thicker than red
  red    dead room -- no directed path to any win room anymore (unwinnable), pale
  blue   one straight-segment polyline: the scripted solution route
         (start room -> win room), drawn last but slimmer than before
  gold   win rooms, orange dot = level start room
  all dots the same size (fixed radius); win rooms slightly larger
"""
import json
import math
import os
import random
import sys
from collections import deque

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
args = [a for a in sys.argv[1:] if not a.startswith("--")]
OPTS = set(a for a in sys.argv[1:] if a.startswith("--"))
OUT = os.path.abspath(args[0] if args else os.path.join(ROOT, "output", "sokoban_basic"))
LABELS = "--labels" in OPTS
COLUMNS = "--columns" in OPTS

summary = json.load(open(os.path.join(OUT, "summary.json")))
rooms = summary["rooms"]
levels = summary["levels"]

# ---------------------------------------------------------------- graph ----
edges = {}          # rid -> [dest rid] (directed, as Bitsy exits are one-way)
for rid, r in rooms.items():
    edges[rid] = [p.split()[2] for p in r["props"] if p.startswith("EXT ")]

win_rooms = set()
for lv in levels:
    win_rooms.update(lv["win_rooms"])

# alive = rooms that can still reach a win room via directed exits (rev BFS)
rev = {rid: [] for rid in rooms}
for rid, ds in edges.items():
    for d in ds:
        if d in rev:
            rev[d].append(rid)
alive = set(win_rooms)
q = deque(win_rooms)
while q:
    n = q.popleft()
    for p in rev.get(n, []):
        if p not in alive:
            alive.add(p)
            q.append(p)
dead = set(rooms) - alive

# solution route per level: start room first (the trace begins one key later),
# then the trace-ordered rooms; make sure a win room closes the route.
# This is a BFS shortest path over (room, player-pos) states -- see generate.py
# simulate_level: first time a win/link room is reached = fewest keypresses.
sol_order = {}
sol_nodes = set()
sol_pairs = set()
for li, lv in enumerate(levels):
    seq = [lv["start_room"]]
    for t in lv["trace"]:
        r = t["room"]
        if r in rooms and rooms[r]["level"] == li and (not seq or seq[-1] != r):
            seq.append(r)
    if lv["win_rooms"] and seq[-1] not in win_rooms:
        seq.append(lv["win_rooms"][0])
    sol_order[li] = seq
    sol_nodes.update(seq)
    for a, b in zip(seq, seq[1:]):
        sol_pairs.add((a, b) if a < b else (b, a))

# undirected unique pairs for the layout
pairs = set()
for rid, ds in edges.items():
    for d in ds:
        if d in rooms:
            pairs.add((rid, d) if rid < d else (d, rid))


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ------------------------------------------------------------- layouts -----
def force_layout(node_ids, width, height, sol_set, iters=130, seed=42):
    """Fruchterman-Reingold with uniform-grid repulsion: O(n) per iteration.
    Solution edges get a much stronger, shorter spring so the route pulls the
    cloud into a clearer line (not fully straight -- just legible)."""
    rng = random.Random(seed)
    n = len(node_ids)
    k = math.sqrt(width * height / max(n, 1)) * 0.85
    pos = {rid: [rng.uniform(0, width), rng.uniform(0, height)] for rid in node_ids}
    idx = {rid: i for i, rid in enumerate(node_ids)}
    adj_pairs = [(a, b) for a, b in pairs if a in idx and b in idx]
    t = max(width, height) / 8.0
    cell = k
    for it in range(iters):
        disp = [[0.0, 0.0] for _ in node_ids]
        grid = {}
        for rid in node_ids:
            x, y = pos[rid]
            grid.setdefault((int(x // cell), int(y // cell)), []).append(rid)
        for rid in node_ids:
            x, y = pos[rid]
            i = idx[rid]
            cx, cy = int(x // cell), int(y // cell)
            for gx in (cx - 1, cx, cx + 1):
                for gy in (cy - 1, cy, cy + 1):
                    for o in grid.get((gx, gy), ()):
                        if o == rid:
                            continue
                        dx = x - pos[o][0]
                        dy = y - pos[o][1]
                        d2 = dx * dx + dy * dy
                        if d2 < 0.01:
                            d2 = 0.01
                        d = math.sqrt(d2)
                        f = k * k / d
                        disp[i][0] += dx / d * f
                        disp[i][1] += dy / d * f
        for a, b in adj_pairs:
            ia, ib = idx[a], idx[b]
            dx = pos[a][0] - pos[b][0]
            dy = pos[a][1] - pos[b][1]
            d = math.sqrt(dx * dx + dy * dy) or 0.01
            is_sol = ((a, b) in sol_set) or ((b, a) in sol_set)
            kk = k * 0.4 if is_sol else k
            f = d * d / kk * (6.0 if is_sol else 1.0)
            disp[ia][0] -= dx / d * f
            disp[ia][1] -= dy / d * f
            disp[ib][0] += dx / d * f
            disp[ib][1] += dy / d * f
        cxm, cym = width / 2.0, height / 2.0
        for rid in node_ids:
            i = idx[rid]
            disp[i][0] -= (pos[rid][0] - cxm) * 0.02
            disp[i][1] -= (pos[rid][1] - cym) * 0.02
            d = math.sqrt(disp[i][0] ** 2 + disp[i][1] ** 2) or 0.01
            step = min(d, t)
            pos[rid][0] = min(max(pos[rid][0] + disp[i][0] / d * step, 1), width - 1)
            pos[rid][1] = min(max(pos[rid][1] + disp[i][1] / d * step, 1), height - 1)
        t *= (1.0 - it / iters)
    return pos


def de_overlap(pos, pair_list, width, height, thresh=4.0, passes=3):
    """Push nodes off foreign edge segments: no dot should sit ON an existing
    path. Grid-bucketed segment lookup, a few relaxation passes."""
    cell = 16
    for _ in range(passes):
        grid = {}
        segs = []
        for a, b in pair_list:
            if a not in pos or b not in pos:
                continue
            x1, y1 = pos[a]
            x2, y2 = pos[b]
            segs.append((a, b, x1, y1, x2, y2))
            for gx in range(int(min(x1, x2)) // cell, int(max(x1, x2)) // cell + 1):
                for gy in range(int(min(y1, y2)) // cell, int(max(y1, y2)) // cell + 1):
                    grid.setdefault((gx, gy), []).append(len(segs) - 1)
        for rid, p in pos.items():
            x, y = p
            cx, cy = int(x) // cell, int(y) // cell
            pushx = pushy = 0.0
            for gx in (cx - 1, cx, cx + 1):
                for gy in (cy - 1, cy, cy + 1):
                    for si in grid.get((gx, gy), ()):
                        a, b, x1, y1, x2, y2 = segs[si]
                        if a == rid or b == rid:
                            continue
                        dx, dy = x2 - x1, y2 - y1
                        L2 = dx * dx + dy * dy
                        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / L2))
                        px, py = x1 + t * dx, y1 + t * dy
                        d = math.sqrt((x - px) ** 2 + (y - py) ** 2)
                        if 1e-6 < d < thresh:
                            pushx += (x - px) / d * (thresh - d)
                            pushy += (y - py) / d * (thresh - d)
            if pushx or pushy:
                p[0] = min(max(p[0] + pushx, 1), width - 1)
                p[1] = min(max(p[1] + pushy, 1), height - 1)


def column_layout(node_ids, start):
    depth = {start: 0}
    q = deque([start])
    while q:
        n = q.popleft()
        for d in edges.get(n, []):
            if d in rooms and rooms[d]["level"] == rooms[n]["level"] and d not in depth:
                depth[d] = depth[n] + 1
                q.append(d)
    for rid in node_ids:
        depth.setdefault(rid, (max(depth.values()) + 1) if depth else 0)
    cols = {}
    for rid in node_ids:
        cols.setdefault(depth[rid], []).append(rid)
    NW, NH, HGAP, VGAP = 74, 22, 46, 8
    pos = {}
    for d in sorted(cols):
        for i, rid in enumerate(sorted(cols[d])):
            pos[rid] = (d * (NW + HGAP), i * (NH + VGAP))
    return pos, NW, NH


# ---------------------------------------------------------------- colors ---
C_ALIVE = "#4cc96a"     # dominant, drawn over red
C_DEAD = "#a84848"      # pale, recedes
C_SOL = "#4da3ff"
C_WIN = "#ffd700"
C_START = "#ff9f1c"     # orange dot

MARGIN, TITLE_H = 30, 30
NW, NH = 74, 22  # node box for --columns mode
# header must fit the tallest level thumbnail so it never covers graph paths
LEGEND_H = max(92, 8 + max(len(lv["grid"]) for lv in levels) * 8 + 16)
ICON = 8         # px per level cell in the thumbnail

# thumbnail colors for the PuzzleScript level grid
ICON_COLORS = {"#": "#9a9aa5", ".": "#1c1c22", " ": "#0d0d12",
               "O": "#d84a4a", "*": "#d89a3a", "P": "#4da3ff", "@": "#e0c060"}


def draw_level_icon(grid, x, y):
    """Small thumbnail of the PS level (ASCII grid) at (x,y), 8px per cell."""
    S = []
    for ry, row in enumerate(grid):
        for rx, ch in enumerate(row):
            S.append('<rect x="%d" y="%d" width="%d" height="%d" fill="%s"/>'
                     % (x + rx * ICON, y + ry * ICON, ICON, ICON, ICON_COLORS.get(ch, "#333")))
    S.append('<rect x="%d" y="%d" width="%d" height="%d" fill="none" stroke="#3a3a46"/>'
             % (x, y, len(grid[0]) * ICON, len(grid) * ICON))
    return S


def render_level(li, lv, pos, w, h, out_path):
    n_dead = sum(1 for r in pos if r in dead)
    total_w = w
    total_h = LEGEND_H + h + MARGIN
    S = []
    S.append('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
             % (total_w, total_h, total_w, total_h))
    S.append('<rect width="100%" height="100%" fill="#0d0d12"/>')
    S.append('<defs>'
             '<marker id="aG" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L10 5L0 10z" fill="%s"/></marker>' % C_ALIVE +
             '<marker id="aR" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L10 5L0 10z" fill="%s"/></marker>' % C_DEAD +
             '</defs>')

    def legend_row(y, items):
        x = MARGIN
        for kind, color, text in items:
            if kind == "dot":
                S.append('<circle cx="%d" cy="%d" r="4" fill="%s"/>' % (x + 4, y - 4, color))
            elif kind == "line":
                S.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="1.2"/>' % (x, y - 4, x + 22, y - 4, color))
            elif kind == "thickline":
                S.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="2.4" stroke-linecap="butt"/>' % (x, y - 4, x + 22, y - 4, color))
            S.append('<text x="%d" y="%d" fill="#ccccd4" font-family="monospace" font-size="10">%s</text>'
                     % (x + 28, y, esc(text)))
            x += 28 + int(len(text) * 6.1) + 26

    name = lv["name"]
    if name == "Level %d" % (li + 1):
        name = ""
    title = "%s — level %d %s— %d rooms, %d alive / %d dead" % (
        os.path.basename(OUT), li + 1, (name + " ") if name else "", len(pos), len(pos) - n_dead, n_dead)
    S.append('<text x="%d" y="20" fill="#ffffff" font-family="monospace" font-size="13">%s</text>'
             % (MARGIN, esc(title)))
    legend_row(40, [("dot", C_START, "start"), ("dot", C_WIN, "win"),
                    ("dot", C_ALIVE, "alive"), ("dot", C_DEAD, "dead"), ("dot", C_SOL, "solution")])
    # small level thumbnail, top right — right edge aligned with the frame's right edge
    if lv.get("grid"):
        gw = len(lv["grid"][0]) * ICON
        S += draw_level_icon(lv["grid"], w - 6 - gw, 8)

    S.append('<g transform="translate(0,%d)">' % LEGEND_H)
    if not COLUMNS:
        S.append('<rect x="%d" y="%d" width="%d" height="%d" fill="none" stroke="#23232c"/>'
                 % (MARGIN + 6, TITLE_H + 6, w - MARGIN * 2 - 12, h - TITLE_H - MARGIN - 6))

    if COLUMNS:
        for rid in pos:
            x1, y1 = pos[rid]
            for d in edges.get(rid, []):
                if d not in pos:
                    continue
                x2, y2 = pos[d]
                if (rid, d) in sol_pairs or (d, rid) in sol_pairs:
                    col, mk, wd = C_SOL, None, 2.2
                elif rid in alive and d in alive:
                    col, mk, wd = C_ALIVE, "aG", 1.4
                elif d not in alive:
                    col, mk, wd = C_DEAD, "aR", 1.4
                else:
                    col, mk, wd = "#6a6a78", None, 1.4
                if mk:
                    S.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="%s" marker-end="url(#%s)"/>'
                             % (x1 + NW, y1 + NH // 2, x2, y2 + NH // 2, col, wd, mk))
                else:
                    S.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="%s"/>'
                             % (x1 + NW, y1 + NH // 2, x2, y2 + NH // 2, col, wd))
        for rid, (x, y) in pos.items():
            if rid in win_rooms:
                stroke, sw = C_WIN, 2.6
            elif rid in dead:
                stroke, sw = C_DEAD, 1.8
            elif rid in alive:
                stroke, sw = C_ALIVE, 1.4
            else:
                stroke, sw = "#6a6a78", 1.2
            S.append('<rect x="%d" y="%d" width="%d" height="%d" rx="4" fill="#1a1a20" stroke="%s" stroke-width="%s"/>'
                     % (x, y, NW, NH, stroke, sw))
            if rid in sol_nodes:
                S.append('<rect x="%d" y="%d" width="%d" height="4" fill="%s"/>' % (x, y + NH - 4, NW, C_SOL))
            if rid == lv["start_room"]:
                S.append('<circle cx="%d" cy="%d" r="6" fill="%s"/>' % (x + NW // 2, y + NH // 2, C_START))
            label = "%s %s %d" % (rid, "f" if rooms[rid]["kind"] == "free" else "s", len(rooms[rid]["crates"]))
            S.append('<text x="%d" y="%d" fill="#e8e8ee" font-family="monospace" font-size="9">%s</text>' % (x + 5, y + 14, esc(label)))
    else:
        # art layout: one line per unique room pair; solution pairs are drawn
        # ONLY as the single polyline below (not twice). Red first, green over it.
        drawn = set()
        edge_items = []   # (category, rid, d)
        for rid in pos:
            for d in edges.get(rid, []):
                if d not in pos:
                    continue
                key = (rid, d) if rid < d else (d, rid)
                if key in drawn or key in sol_pairs:
                    continue
                drawn.add(key)
                if rid in alive and d in alive:
                    edge_items.append((1, rid, d))
                elif d not in alive or rid not in alive:
                    edge_items.append((0, rid, d))
                else:
                    edge_items.append((2, rid, d))
        edge_items.sort(key=lambda e: e[0])   # red (0) first, green (1) over it
        for cat, rid, d in edge_items:
            x1, y1 = pos[rid]
            x2, y2 = pos[d]
            dx, dy = x2 - x1, y2 - y1
            ln = math.sqrt(dx * dx + dy * dy) or 1
            if cat == 1:
                col, wd, op = C_ALIVE, 0.8, 0.18      # green connections slightly thicker
            elif cat == 0:
                col, wd, op = C_DEAD, 0.6, 0.20
            else:
                col, wd, op = "#6a6a78", 0.5, 0.18
            S.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="%s" stroke-opacity="%s"/>'
                     % (x1 + dx / ln * 3, y1 + dy / ln * 3, x2 - dx / ln * 3, y2 - dy / ln * 3, col, wd, op))
        # nodes: dead first (pale), then alive/win/sol/start over them
        node_order = sorted(pos.keys(), key=lambda r: (0 if r in dead else 1, r not in win_rooms))
        for rid in node_order:
            x, y = pos[rid]
            r = 3.0   # win rooms keep the same dot size, only the color differs
            if rid in win_rooms:
                fill = C_WIN
            elif rid in sol_nodes:
                fill = C_SOL
            elif rid in dead:
                fill = C_DEAD
            else:
                fill = C_ALIVE
            op = 0.95 if rid in alive else 0.45
            if rid == lv["start_room"]:
                fill, r, op = C_START, 4.0, 1.0       # orange dot, no ring
            S.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s" fill-opacity="%s"/>' % (x, y, r, fill, op))
            if LABELS:
                S.append('<text x="%.1f" y="%.1f" fill="#e8e8ee" font-family="monospace" font-size="6">%s</text>'
                         % (x + r + 1, y + 2, esc(rid)))
        # the solution route: ONE polyline with straight segments, start -> win
        seq = [r for r in sol_order.get(li, []) if r in pos]
        if len(seq) >= 2:
            pts = [pos[r] for r in seq]
            d_attr = "M " + " L ".join("%.1f %.1f" % p for p in pts)
            S.append('<path d="%s" fill="none" stroke="%s" stroke-width="2.0" stroke-linejoin="miter" stroke-opacity="0.85"/>'
                     % (d_attr, C_SOL))
    S.append('</g>')
    S.append('</svg>')
    with open(out_path, "w") as f:
        f.write("\n".join(S))
    return total_w, total_h, len("\n".join(S))


# ------------------------------------------------------------------ main ---
print("render_map: %s (%s layout, one SVG per level)" % (OUT, "columns" if COLUMNS else "force-directed"))
print("  %d rooms (%d alive / %d dead), %d directed edges, %d solution nodes"
      % (len(rooms), len(alive), len(dead), sum(len(v) for v in edges.values()), len(sol_nodes)))
for li, lv in enumerate(levels):
    lvl_rooms = [rid for rid, r in rooms.items() if r["level"] == li]
    n = len(lvl_rooms)
    if COLUMNS:
        pos, nw, nh = column_layout(lvl_rooms, lv["start_room"])
        maxd = max((p[0] // (NW + 46)) for p in pos.values())
        w = MARGIN * 2 + (maxd + 1) * (NW + 46)
        h = TITLE_H + max(len([1 for p in pos.values() if p[0] // (NW + 46) == d]) for d in range(maxd + 1)) * (NH + 8) + 10
    else:
        side = min(2600, max(700, int(95 * math.sqrt(n))))
        lp = force_layout(lvl_rooms, side, side, sol_pairs, seed=1000 + li)
        lvl_set = set(lvl_rooms)
        de_overlap(lp, [p for p in pairs if p[0] in lvl_set and p[1] in lvl_set], side, side)
        xs = [p[0] for p in lp.values()]
        ys = [p[1] for p in lp.values()]
        x0, y0 = min(xs), min(ys)
        bw, bh = max(max(xs) - x0, 1), max(max(ys) - y0, 1)
        pos = {rid: (MARGIN + 14 + (lp[rid][0] - x0), TITLE_H + 14 + (lp[rid][1] - y0))
               for rid in lvl_rooms}
        gw = len(lv["grid"][0]) * ICON
        w = MARGIN * 2 + 28 + max(bw, gw)
        h = TITLE_H + 28 + bh + MARGIN
    out_path = os.path.join(OUT, "map_level%d.svg" % (li + 1))
    tw, th, size = render_level(li, lv, pos, w, h, out_path)
    print("  level %d: %s  (%d x %d px, %.1f KB, %d solution stops)"
          % (li + 1, out_path, tw, th, size / 1024.0, len([r for r in sol_order.get(li, []) if r in pos])))
