// sketch.js — p5.js renderer for the Bitsy room graph of a generated game.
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
  // label in two rows ("room N" / kind), so it stays narrow and does not stick
  // out past the frame's right edge on small rooms
  text("room " + r.id, px, py - 18);
  text(r.kind, px, py - 6);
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

