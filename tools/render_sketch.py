#!/usr/bin/env python3
"""render_sketch.py -- generate the DATA for the shared p5.js room-graph sketch.

Usage:
    python3 tools/render_sketch.py [output/<game>]     (default output/sokoban_basic)

Writes ONLY <out>/sketch/data.json + data.js (the room graph with the SAME
force-directed layout as the SVG maps, plus per-room tilemaps, bounding boxes and
player-stay positions). The sketch code itself lives ONCE in <repo>/sketch/
(index.html + style.css + sketch.js + p5-fallback.js) and loads the data of any
game via:   sketch/index.html?game=<output folder name>
"""
import json
import math
import os
import random
import sys
from collections import deque

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
args = [a for a in sys.argv[1:] if not a.startswith("--")]
OUT = os.path.abspath(args[0] if args else os.path.join(ROOT, "output", "sokoban_basic"))
SKETCH = os.path.join(OUT, "sketch")

summary = json.load(open(os.path.join(OUT, "summary.json")))
rooms = summary["rooms"]
levels = summary["levels"]
meta = summary["meta"]

# ---------------------------------------------------------------- graph ----
edges = {}
for rid, r in rooms.items():
    edges[rid] = [p.split()[2] for p in r["props"] if p.startswith("EXT ")]

win_rooms = set()
for lv in levels:
    win_rooms.update(lv["win_rooms"])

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

pairs = set()
for rid, ds in edges.items():
    for d in ds:
        if d in rooms:
            pairs.add((rid, d) if rid < d else (d, rid))

# arrival tiles per room (dest pos of every incoming exit)
incoming = {}
for rid, r in rooms.items():
    for p in r["props"]:
        if p.startswith("EXT "):
            parts = p.split()
            xy = parts[3].split(",")
            incoming.setdefault(parts[2], set()).add((int(xy[0]), int(xy[1])))

# ------------------------------------------------------------- layout ------
def force_layout(node_ids, width, height, sol_set, iters=130, seed=42):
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


MARGIN, LEGEND_H = 30, 64


def de_overlap(pos, pair_list, width, height, thresh=4.0, passes=3):
    """Push nodes off foreign edge segments: no dot should sit ON an existing path."""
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


def bbox_of(r):
    """Bounding box [x0, y0, w, h] of the non-void area of a room tilemap."""
    cells = [(x, y) for y, row in enumerate(r["tm_rows"]) for x, ch in enumerate(row) if ch != VOID]
    if not cells:
        return [0, 0, 16, 16]
    xs = [c[0] for c in cells]
    ys = [c[1] for c in cells]
    return [min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1]
WALL, VOID = meta["wall_tile"], meta["void_tile"]

os.makedirs(SKETCH, exist_ok=True)

# per-level layout (same as the SVG maps), stacked vertically
data_levels = []
data_rooms = []
data_edges = []
y_off = LEGEND_H
total_w = 0
for li, lv in enumerate(levels):
    lvl_rooms = [rid for rid, r in rooms.items() if r["level"] == li]
    n = len(lvl_rooms)
    side = min(2600, max(700, int(95 * math.sqrt(n))))
    lp = force_layout(lvl_rooms, side, side, sol_pairs, seed=1000 + li)
    lvl_set = set(lvl_rooms)
    de_overlap(lp, [p for p in pairs if p[0] in lvl_set and p[1] in lvl_set], side, side)
    xs = [p[0] for p in lp.values()]
    ys = [p[1] for p in lp.values()]
    x0, y0 = min(xs), min(ys)
    bw, bh = max(max(xs) - x0, 1), max(max(ys) - y0, 1)
    # reserve the header so the level's minimap (top-right) never sits on a path
    sb = bbox_of(rooms[lv["start_room"]])
    cs_icon = max(4, min(12, int(140 // max(sb[2], sb[3]))))
    header = max(50, sb[3] * cs_icon + 22)
    for rid in lvl_rooms:
        r = rooms[rid]
        x = MARGIN + 14 + (lp[rid][0] - x0)
        y = y_off + header + (lp[rid][1] - y0)
        spr = set(map(tuple, r["sprites"]))
        ext = set()
        for p in r["props"]:
            if p.startswith("EXT "):
                xy = p.split()[1].split(",")
                ext.add((int(xy[0]), int(xy[1])))
            elif p.startswith("END "):
                xy = p.split()[2].split(",")
                ext.add((int(xy[0]), int(xy[1])))
        # where the player can STAY in this room: walkable, no sprite, and either
        # not an exit tile or an arrival point (exits fire when you walk ONTO
        # them; arriving via an exit leaves you standing there). BFS from the
        # room's entry tiles, not expanding through exit tiles. In a STAND room
        # only the landing tile T survives — every neighbor carries an exit.
        entries = set(incoming.get(rid, ()))
        if rid == lv["start_room"]:
            entries.add(tuple(lv["player_b"]))
        seen = set()
        dq = deque(entries)
        while dq:
            t = dq.popleft()
            if t in seen:
                continue
            seen.add(t)
            if t in ext:
                continue  # can stand here (arrived), but walking onward would warp
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nb = (t[0] + dx, t[1] + dy)
                if nb in seen or nb in ext or nb in spr:
                    continue
                if 0 <= nb[0] < 16 and 0 <= nb[1] < 16 and r["tm_rows"][nb[1]][nb[0]] not in (WALL, VOID):
                    dq.append(nb)
        pp = [list(t) for t in sorted(seen)]
        bbox = bbox_of(r)   # cropped minimap: no empty void margin
        if rid in win_rooms:
            state = "win"
        elif rid == lv["start_room"]:
            state = "start"
        elif rid in sol_nodes:
            state = "sol"
        elif rid in dead:
            state = "dead"
        else:
            state = "alive"
        data_rooms.append({
            "id": rid, "level": li, "kind": "free" if r["kind"] == "free" else "stand",
            "x": round(x, 1), "y": round(y, 1), "r": 3.0,   # win dots same size as the rest
            "state": state, "tm": r["tm_rows"], "pp": pp, "bbox": bbox,
            "crates": r["crates"], "content": r["content"],
        })
    # edges, DIRECTED (Bitsy exits are one-way): [from, to, cat],
    # category 0 = into dead, 1 = alive, 2 = solution
    drawn = set()
    for rid in lvl_rooms:
        for d in edges.get(rid, []):
            if d not in rooms or rooms[d]["level"] != li:
                continue
            if (rid, d) in drawn:
                continue
            drawn.add((rid, d))
            ukey = (rid, d) if rid < d else (d, rid)
            if ukey in sol_pairs:
                cat = 2
            elif rid in alive and d in alive:
                cat = 1
            else:
                cat = 0
            data_edges.append([rid, d, cat])
    data_levels.append({
        "name": lv["name"], "grid": lv["grid"],
        "y": y_off, "rooms": lvl_rooms,
        "sol": [r for r in sol_order.get(li, []) if r in rooms and rooms[r]["level"] == li],
        "n": n, "nDead": sum(1 for r in lvl_rooms if r in dead),
        "start": lv["start_room"],
    })
    icon_w = sb[2] * cs_icon
    total_w = max(total_w, MARGIN * 2 + 28 + bw, MARGIN + 14 + icon_w + 22)
    y_off += header + bh + MARGIN + 30

total_h = y_off

data = {
    "game": os.path.basename(OUT),
    "w": int(total_w), "h": int(total_h),
    "margin": MARGIN, "legendH": LEGEND_H,
    "tiles": {"wall": WALL, "void": VOID, "floor": meta["floor_tile"],
              "target": meta["target_tile"], "crate": "d", "crateOnTarget": "e"},
    "levels": data_levels,
    "rooms": data_rooms,
    "edges": data_edges,
}
with open(os.path.join(SKETCH, "data.json"), "w") as f:
    json.dump(data, f, separators=(",", ":"))
# data.js: same payload as a window assignment, so the sketch also works when
# opened via file:// (fetch/loadJSON of .json is blocked there) — and note a
# top-level `const` would NOT create a window property, hence window. prefix
with open(os.path.join(SKETCH, "data.js"), "w") as f:
    f.write("window.SKETCH_DATA = ")
    json.dump(data, f, separators=(",", ":"))
    f.write(";\n")

# per-project entry point: a tiny page that redirects to the ONE shared sketch
PER_GAME_INDEX = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>%(game)s — room graph</title>
<meta http-equiv="refresh" content="0; url=../../../sketch/index.html?game=%(game)s">
</head><body style="background:#0d0d12;color:#ccccd4;font-family:monospace">
loading %(game)s — redirecting to the shared sketch…
</body></html>
"""
with open(os.path.join(SKETCH, "index.html"), "w") as f:
    f.write(PER_GAME_INDEX % {"game": os.path.basename(OUT)})

size = os.path.getsize(os.path.join(SKETCH, "data.json"))
game = os.path.basename(OUT)
print("render_sketch: wrote data only -> %s (data.json + data.js, %.1f KB)" % (SKETCH, size / 1024.0))
print("  %d rooms, %d edges, %d levels, canvas %d x %d" % (len(data_rooms), len(data_edges), len(data_levels), data["w"], data["h"]))
print("  view it with the ONE shared sketch:  sketch/index.html?game=%s" % game)
