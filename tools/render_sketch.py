#!/usr/bin/env python3
"""render_sketch.py -- generate a p5.js sketch per generated game.

Usage:
    python3 tools/render_sketch.py [output/<game>]     (default output/sokoban_basic)

Writes <out>/sketch/ with externalized files:
    index.html   loads p5.js (CDN) + style.css + sketch.js
    style.css    page styling
    data.json    the room graph with the SAME force-directed layout as the SVG
                 maps (tools/render_map.py), plus per-room tilemaps and possible
                 player positions for the hover overlay
    sketch.js    p5.js renderer: graph like the SVG; hovering a room dot shows a
                 tiny overlay with the room's outline (mini tilemap) and the
                 possible player positions as smaller rects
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

INDEX_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>%(game)s — room graph sketch</title>
<link rel="stylesheet" href="style.css">
<script>
  window.onerror = function (msg) {
    var s = document.getElementById("status");
    if (s) s.textContent = "error: " + msg;
  };
</script>
<script src="https://cdn.jsdelivr.net/npm/p5@1.9.4/lib/p5.min.js"></script>
<script>
  // if the CDN is unreachable, fall back to the local minimal p5-compatible shim
  if (!window.p5 && !window.__p5shim) {
    document.write('<script src="p5-fallback.js"><\/script>');
  }
</script>
</head>
<body>
<div id="status">loading…</div>
<main id="wrap"></main>
<script src="data.js"></script>
<script src="sketch.js"></script>
</body>
</html>
""" % {"game": os.path.basename(OUT)}

STYLE_CSS = """/* sketch page — dark, centered canvas */
html, body {
  margin: 0;
  padding: 0;
  background: #0d0d12;
}
#status {
  color: #ccccd4;
  font-family: monospace;
  font-size: 12px;
  padding: 6px 12px;
}
#wrap {
  display: flex;
  justify-content: center;
  padding: 12px;
}
canvas {
  box-shadow: 0 0 0 1px #23232c;
}
"""

SKETCH_JS = r"""// sketch.js — p5.js renderer for the Bitsy room graph of a generated game.
// Same look as the SVG maps (tools/render_map.py): force-directed positions are
// precomputed in data.json. Hover a room dot -> tiny overlay with the room's
// outline (mini tilemap) + possible player positions as smaller rects.
let data;
var selected = null;      // var -> window.selected, so it is easy to inspect
let roomById = {};

const C = {
  bg: "#0d0d12", panel: "#16161d", frame: "#23232c",
  alive: "#4cc96a", dead: "#a84848", sol: "#4da3ff", solDark: "#2f6fb8",
  win: "#ffd700", start: "#ff9f1c",
  // brighter variants of each edge/state color, used for the selection highlight
  bright: { alive: "#6fe08a", dead: "#f09393", sol: "#4da3ff", win: "#ffe066", start: "#ffc46b" },   // sol blue stays, green/red toned down
  text: "#ccccd4", white: "#ffffff",
  wall: "#9a9aa5", voidc: "#0d0d12", floor: "#1c1c22", target: "#d84a4a",
  crate: "#d89a3a", crateOT: "#e0c060", pp: "#4da3ff",
};

// p5 has no alpha() function — drive the canvas context directly
function setA(a) { drawingContext.globalAlpha = a; }

function setup() {
  data = window.SKETCH_DATA;               // loaded via data.js (works on file:// too)
  const cnv = createCanvas(data.w, data.h);
  cnv.parent("wrap");
  textFont("monospace");
  for (const r of data.rooms) roomById[r.id] = r;
  document.title = "sketch-ok rooms=" + data.rooms.length;
  const s = document.getElementById("status");
  if (s) s.textContent = "";   // status line is only for errors now
  noLoop();
}

function tileColor(ch) {
  const t = data.tiles;
  if (ch === t.wall) return C.wall;
  if (ch === t.void) return C.voidc;
  if (ch === t.target) return C.target;
  if (ch === t.crate) return C.floor;          // crate tiles are hollow; the crate itself is drawn as a frame
  if (ch === t.crateOnTarget) return C.target;  // target shows through the crate frame
  return C.floor;
}

function drawLegend() {
  noStroke();
  fill(C.white); textSize(13);
  text(data.game + " — Bitsy room graph", data.margin, 20);
  const row1 = [["start", C.start], ["win", C.win], ["alive", C.alive], ["dead", C.dead], ["solution", C.sol]];
  let x = data.margin;
  textSize(10);
  for (const [label, col] of row1) {
    fill(col); circle(x + 4, 36, 8);
    fill(C.text); text(label, x + 28, 40);
    x += 28 + label.length * 6.1 + 26;
  }
}

function drawLevel(lv) {
  noStroke(); fill(C.white); textSize(12);
  text("level " + (lvIdx(lv) + 1) + (lv.name && lv.name !== "Level " + (lvIdx(lv) + 1) ? " " + lv.name : "") +
       " — " + lv.n + " rooms, " + (lv.n - lv.nDead) + " alive / " + lv.nDead + " dead", data.margin, lv.y + 18);
  // frame geometry first, so the minimap's right edge can align with the frame's
  const rs = lv.rooms.map(id => roomById[id]);
  const xs = rs.map(r => r.x), ys = rs.map(r => r.y);
  const frameRight = Math.max(...xs) + 8;
  noFill(); stroke(C.frame); strokeWeight(1);
  rect(Math.min(...xs) - 8, Math.min(...ys) - 8, frameRight - Math.min(...xs) + 8, Math.max(...ys) - Math.min(...ys) + 16);
  // this level's INDIVIDUAL minimap in its top-right corner: the selected room
  // if it belongs to this level, otherwise the level's start room (same view type)
  const showRoom = (selected && selected.level === lvIdx(lv)) ? selected : roomById[lv.start];
  if (showRoom) {
    const bb = showRoom.bbox;
    const cs = Math.max(4, Math.min(12, Math.floor(140 / Math.max(bb[2], bb[3]))));
    drawRoomMinimap(showRoom, Math.max(data.margin, frameRight - bb[2] * cs), lv.y + 6, cs);
  }
}

function lvIdx(lv) { return data.levels.indexOf(lv); }

function draw() {
  background(C.bg);
  drawLegend();
  // edges: red first, green over
  const order = { 0: 0, 1: 1, 2: 2 };
  const sorted = [...data.edges].sort((a, b) => order[a[2]] - order[b[2]]);
  strokeWeight(1);
  for (const [a, b, cat] of sorted) {
    const ra = roomById[a], rb = roomById[b];
    if (cat === 2) { stroke(C.solDark); strokeWeight(2); setA(0.8); }   // solution path darker, so highlights stand out
    else if (cat === 1) { stroke(C.alive); strokeWeight(0.8); setA(0.18); }
    else { stroke(C.dead); strokeWeight(0.6); setA(0.2); }
    line(ra.x, ra.y, rb.x, rb.y);
  }
  // solution polylines (straight segments, per level) — darker blue
  stroke(C.solDark); strokeWeight(2); setA(0.8);
  for (const lv of data.levels) {
    for (let i = 0; i + 1 < lv.sol.length; i++) {
      const ra = roomById[lv.sol[i]], rb = roomById[lv.sol[i + 1]];
      if (ra && rb) line(ra.x, ra.y, rb.x, rb.y);
    }
  }
  setA(1); noStroke();
  // nodes: dead first, then the rest
  const stOrder = { dead: 0, alive: 1, sol: 1, win: 2, start: 3 };
  const nodes = [...data.rooms].sort((a, b) => stOrder[a.state] - stOrder[b.state]);
  for (const r of nodes) {
    fill(r.state === "win" ? C.win : r.state === "start" ? C.start : r.state === "sol" ? C.sol : r.state === "dead" ? C.dead : C.alive);
    setA(r.state === "dead" ? 0.45 : 0.95);
    circle(r.x, r.y, r.r * 2);
  }
  setA(1);
  for (const lv of data.levels) drawLevel(lv);
  if (selected) {
    // highlight ONLY the outgoing connections (where you can go FROM this room),
    // each in a BRIGHTER version of its own original color (brighter green for
    // green paths, brighter red for dead ones, …) and a bit thicker
    strokeWeight(2.5); setA(0.95);
    for (const e of data.edges) {
      if (e[0] !== selected.id) continue;
      const base = e[2] === 2 ? "sol" : e[2] === 1 ? "alive" : "dead";
      stroke(C.bright[base]);
      const ra = roomById[e[0]], rb = roomById[e[1]];
      line(ra.x, ra.y, rb.x, rb.y);
    }
    setA(1); strokeWeight(1);
    // selected room = a bigger FILLED dot in its brightened state color
    noStroke(); fill(C.bright[selected.state] || C.bright.alive);
    circle(selected.x, selected.y, (selected.r + 4) * 2);
  }
}

// room minimap, cropped to the level's bounding box (no void margin):
// label ABOVE the map, tilemap + crate frames + stay positions
function drawRoomMinimap(r, px, py, cs) {
  const bb = r.bbox;                       // [x0, y0, w, h]
  const mw = bb[2] * cs, mh = bb[3] * cs;
  noStroke(); fill(C.white); textSize(12);   // same font size as the "level N …" title
  text("room " + r.id + " · " + r.kind, px, py - 6);
  fill(C.panel); rect(px - 6, py, mw + 12, mh + 8, 4);
  noFill(); stroke(C.frame); rect(px - 6, py, mw + 12, mh + 8, 4);
  noStroke();
  for (let y = 0; y < bb[3]; y++)
    for (let x = 0; x < bb[2]; x++) {
      fill(tileColor(r.tm[bb[1] + y][bb[0] + x]));
      rect(px + x * cs, py + y * cs, cs, cs);
    }
  // crates as hollow frames over the tilemap (targets below stay visible)
  noFill(); stroke(C.crate); strokeWeight(1.5);
  for (const [cx, cy] of r.crates) {
    const gx = cx - bb[0], gy = cy - bb[1];
    if (gx >= 0 && gy >= 0 && gx < bb[2] && gy < bb[3]) rect(px + gx * cs, py + gy * cs, cs, cs);
  }
  noStroke(); strokeWeight(1);
  fill(C.pp); setA(0.9);
  for (const [x, y] of r.pp) {
    const gx = x - bb[0], gy = y - bb[1];
    if (gx >= 0 && gy >= 0 && gx < bb[2] && gy < bb[3])
      rect(px + gx * cs + 1, py + gy * cs + 1, Math.max(2, cs - 3), Math.max(2, cs - 3));
  }
  setA(1);
}

// click a room -> select it (circled highlight, shown in the top-right corner);
// click next to a room -> deselect
function mousePressed() {
  selected = null;
  if (mouseX >= 0 && mouseY >= 0 && mouseX <= width && mouseY <= height) {
    for (const r of data.rooms)
      if (dist(mouseX, mouseY, r.x, r.y) <= r.r + 4) { selected = r; break; }
  }
  redraw();
  return false;
}

// arrow keys / WASD: move the selection from room to room ALONG the graph edges,
// picking the neighbor most aligned with the pressed direction
function keyPressed() {
  let d = null;
  if (keyCode === 37 || key === "a" || key === "A") d = [-1, 0];
  else if (keyCode === 39 || key === "d" || key === "D") d = [1, 0];
  else if (keyCode === 38 || key === "w" || key === "W") d = [0, -1];
  else if (keyCode === 40 || key === "s" || key === "S") d = [0, 1];
  if (!d) return;
  if (!selected) selected = roomById[data.levels[0].start];
  else {
    // ONLY along the highlighted paths: the outgoing edges of the selected room
    const outs = data.edges.filter(e => e[0] === selected.id).map(e => e[1]);
    let best = null, bestScore = -1e9;
    for (const nid of outs) {
      const nr = roomById[nid];
      const dx = nr.x - selected.x, dy = nr.y - selected.y;
      const len = Math.hypot(dx, dy) || 1;
      const score = (dx * d[0] + dy * d[1]) / len;
      if (score > bestScore) { bestScore = score; best = nid; }
    }
    if (best) selected = roomById[best];
  }
  redraw();
  return false;
}
"""

P5_FALLBACK = r"""// p5-fallback.js — minimal p5-compatible shim covering only what sketch.js
// uses (canvas 2d). Loaded ONLY when the p5 CDN is unreachable, so the sketch
// still renders offline / from file://.
(function () {
  if (window.p5 || window.__p5shim) return;
  window.__p5shim = true;
  var canvas, ctx, W = 0, H = 0;
  var fillOn = true, strokeOn = true, fillCol = "#000", strokeCol = "#000", weight = 1, size = 12;
  function paint() {
    if (fillOn) { ctx.fillStyle = fillCol; ctx.fill(); }
    if (strokeOn) { ctx.lineWidth = weight; ctx.strokeStyle = strokeCol; ctx.stroke(); }
  }
  window.createCanvas = function (w, h) {
    W = w; H = h; window.width = w; window.height = h;
    canvas = document.createElement("canvas");
    canvas.width = w; canvas.height = h;
    (document.getElementById("wrap") || document.body).appendChild(canvas);
    ctx = canvas.getContext("2d");
    window.drawingContext = ctx;
    canvas.addEventListener("mousemove", function (e) {
      var r = canvas.getBoundingClientRect();
      window.mouseX = e.clientX - r.left; window.mouseY = e.clientY - r.top;
    });
    canvas.addEventListener("mousedown", function (e) {
      var r = canvas.getBoundingClientRect();
      window.mouseX = e.clientX - r.left; window.mouseY = e.clientY - r.top;
      if (window.mousePressed) window.mousePressed();
    });
    window.keyCode = 0; window.key = "";
    window.LEFT_ARROW = 37; window.RIGHT_ARROW = 39; window.UP_ARROW = 38; window.DOWN_ARROW = 40;
    window.addEventListener("keydown", function (e) {
      window.keyCode = e.keyCode; window.key = e.key;
      if (window.keyPressed) window.keyPressed();
    });
    return { parent: function () {} };
  };
  window.textFont = function () {};
  window.noLoop = function () {};
  window.redraw = function () { if (window.draw) window.draw(); };
  window.background = function (c) { ctx.globalAlpha = 1; ctx.fillStyle = c; ctx.fillRect(0, 0, W, H); };
  window.noStroke = function () { strokeOn = false; };
  window.noFill = function () { fillOn = false; };
  window.fill = function (c) { fillOn = true; fillCol = c; };
  window.stroke = function (c) { strokeOn = true; strokeCol = c; };
  window.strokeWeight = function (w) { weight = w; };
  window.textSize = function (s) { size = s; ctx.font = s + "px monospace"; };
  window.circle = function (x, y, d) { ctx.beginPath(); ctx.arc(x, y, d / 2, 0, 7); paint(); };
  window.line = function (x1, y1, x2, y2) {
    ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2);
    ctx.lineWidth = weight; ctx.strokeStyle = strokeCol; if (strokeOn) ctx.stroke();
  };
  window.rect = function (x, y, w, h) {
    if (fillOn) { ctx.fillStyle = fillCol; ctx.fillRect(x, y, w, h); }
    if (strokeOn) { ctx.lineWidth = weight; ctx.strokeStyle = strokeCol; ctx.strokeRect(x, y, w, h); }
  };
  window.text = function (s, x, y) { ctx.fillStyle = fillCol; ctx.font = size + "px monospace"; ctx.fillText(String(s), x, y); };
  window.dist = function (x1, y1, x2, y2) { return Math.hypot(x2 - x1, y2 - y1); };
  window.mouseX = 0; window.mouseY = 0;
  window.addEventListener("load", function () {
    if (window.setup) window.setup();
    if (window.draw) window.draw();
    var s = document.getElementById("status");
    if (s && s.textContent.indexOf("loading") === 0) s.textContent += " (p5 fallback shim)";
  });
})();
"""

with open(os.path.join(SKETCH, "index.html"), "w") as f:
    f.write(INDEX_HTML)
with open(os.path.join(SKETCH, "style.css"), "w") as f:
    f.write(STYLE_CSS)
with open(os.path.join(SKETCH, "sketch.js"), "w") as f:
    f.write(SKETCH_JS)
with open(os.path.join(SKETCH, "p5-fallback.js"), "w") as f:
    f.write(P5_FALLBACK)

size = os.path.getsize(os.path.join(SKETCH, "data.json"))
print("render_sketch: %s" % SKETCH)
print("  index.html, style.css, sketch.js, data.json (%.1f KB)" % (size / 1024.0))
print("  %d rooms, %d edges, %d levels, canvas %d x %d" % (len(data_rooms), len(data_edges), len(data_levels), data["w"], data["h"]))
