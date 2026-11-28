// harness.js -- headless test of the generated Bitsy game using the REAL
// Bitsy engine (v8.15, vendored in research/bitsy).  Run:  node test/harness.js
//
// Verifies, against the actual engine:
//  A) the parsed world matches the generator room-by-room (tilemaps, exits,
//     endings, sprites, walls, palette)
//  B) the scripted solution plays through key-by-key (stand next to crate,
//     push, push, win), matching room/player/ending after every keypress
//  B2) "normal behaviour": step next to a crate and walk away again -> no push
//  C) 300 random keypresses, invariants hold (no crashes, player never inside
//     a wall/crate, valid rooms)
//  D) serializeWorld() -> parseWorld() -> reload round-trip, still solvable
//  E) game data is safe to embed in HTML (no "</script>")
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const ROOT = path.join(__dirname, "..");
const RES = path.join(ROOT, "research", "bitsy", "editor", "script", "generated", "resources.js");

// ---------------------------------------------------------------- stubs ---
function makeAudioNode() {
  return {
    connect() {}, disconnect() {}, start() {}, stop() {},
    gain: { value: 0, setValueAtTime() {}, linearRampToValueAtTime() {}, cancelScheduledValues() {} },
    frequency: { value: 0, setValueAtTime() {}, linearRampToValueAtTime() {} },
    detune: { value: 0 }, type: "", playbackRate: { value: 1 },
  };
}
global.AudioContext = class {
  constructor() {
    const self = this;
    this.destination = makeAudioNode();
    this.currentTime = 0; this.sampleRate = 44100; this.state = "running";
    return new Proxy(this, {
      get(t, p) {
        if (p in t) return t[p];
        if (p === "createBuffer") return (ch, len) => ({ getChannelData() { return new Float32Array(len); }, length: len, numberOfChannels: ch });
        if (p === "resume" || p === "suspend") return () => Promise.resolve();
        return (...a) => makeAudioNode();
      },
      set(t, p, v) { t[p] = v; return true; },
    });
  }
};

function makeCtx(canvas) {
  const target = { canvas: canvas || null };
  return new Proxy(target, {
    get(t, p) {
      if (p in t) return t[p];
      if (p === "createImageData" || p === "getImageData") {
        return (a, b) => {
          let w, h;
          if (typeof a === "number") { w = a; h = b; } else { w = a.width; h = a.height; }
          return { data: new Uint8ClampedArray(w * h * 4), width: w, height: h };
        };
      }
      if (p === "measureText") return () => ({ width: 8 });
      return () => {};
    },
    set(t, p, v) { t[p] = v; return true; },
  });
}

function makeCanvas() {
  const c = {
    width: 128, height: 128, style: {},
    getContext() { if (!c._ctx) c._ctx = makeCtx(c); return c._ctx; },
    addEventListener() {}, removeEventListener() {},
    getBoundingClientRect() { return { left: 0, top: 0, scrollLeft: 0, scrollTop: 0, width: 128, height: 128 }; },
    focus() {}, setAttribute() {},
  };
  return c;
}

global.window = global;
global.navigator = { userAgent: "node-harness" };
const docHandlers = {};
global.document = {
  createElement: () => makeCanvas(),
  addEventListener(type, fn) { docHandlers[type] = fn; },
  removeEventListener() {},
  getElementById: () => null,
  querySelector: () => null,
  body: { appendChild() {}, removeChild() {} }, documentElement: {},
};
global.location = { href: "http://localhost/", hash: "" };
global.Image = class {};

function dispatchKey(type, keyCode) {
  const h = docHandlers[type];
  if (!h) throw new Error("no " + type + " handler registered");
  h({ keyCode, preventDefault() {}, stopPropagation() {}, getModifierState() { return false; } });
}

// ------------------------------------------------- load engine + resources
vm.runInThisContext(fs.readFileSync(RES, "utf8"), { filename: "resources.js" });
const R = global.Resources;
const engineFiles = ["input.js", "soundchip.js", "graphics.js", "system.js",
  "world.js", "sound.js", "font.js", "transition.js", "script.js",
  "dialog.js", "renderer.js", "bitsy.js"];
for (const f of engineFiles) {
  if (!R[f]) throw new Error("missing resource " + f);
  vm.runInThisContext(R[f], { filename: f });
}

// ------------------------------------------------------------- game data ---
const gameData = fs.readFileSync(path.join(ROOT, "out", "puzzlebitsy.txt"), "utf8");
const summary = JSON.parse(fs.readFileSync(path.join(ROOT, "out", "summary.json"), "utf8"));
const fontData = R["ascii_small.bitsyfont"];

// ------------------------------------------------------------- helpers -----
let failures = 0;
let checks = 0;
function ok(cond, msg) {
  checks++;
  if (!cond) { failures++; console.log("FAIL: " + msg); }
}
function eq(a, b, msg) { ok(a === b, msg + " (got " + JSON.stringify(a) + ", want " + JSON.stringify(b) + ")"); }

function step() { prevTime = Date.now(); updateSystem(); }
const KEY = { up: 38, down: 40, left: 37, right: 39, ok: 32 };
function press(keyCode) {
  dispatchKey("keydown", keyCode); step();
  dispatchKey("keyup", keyCode); step();
}
function pressKey(name) { press(KEY[name] !== undefined ? KEY[name] : KEY.ok); }
function dismissDialogs(max) {
  for (let i = 0; i < (max || 12); i++) {
    if (!isNarrating && !isEnding && !(dialogBuffer && dialogBuffer.IsActive())) return true;
    press(KEY.ok);
  }
  return !isNarrating && !isEnding;
}
function playerPos() { return [player().x, player().y]; }
function freshGame(data) {
  const canvas = makeCanvas();
  loadGame(canvas, data, fontData);
  isGameLoaded = false;
  step(); step();
}

// =================================================================== tests ==
console.log("== E) embed safety ==");
ok(gameData.indexOf("</script") === -1, "game data must not contain </script>");

console.log("== load ==");
freshGame(gameData);
step();
ok(isGameLoaded === true, "game loaded");
ok(isNarrating === true, "title screen narrating at start");

console.log("== A) parsed world matches generator dump ==");
const roomIds = Object.keys(room);
eq(roomIds.length, summary.num_rooms, "room count");
let totalCrateSprites = 0;
for (const id in sprite) if (id !== "A") totalCrateSprites++;
let expectedSprites = 0;
for (const rid of Object.keys(summary.rooms)) expectedSprites += summary.rooms[rid].crates.length;
eq(totalCrateSprites, expectedSprites, "one crate sprite per room per crate");
for (const rid of roomIds) {
  const dump = summary.rooms[rid];
  ok(!!dump, "room " + rid + " known to generator");
  if (!dump) continue;
  const tm = room[rid].tilemap.map(r => r.join("")).join("|");
  eq(tm, dump.tm_rows.join("|"), "room " + rid + " tilemap");
  const extProps = dump.props.filter(p => p.indexOf("EXT ") === 0);
  const endProps = dump.props.filter(p => p.indexOf("END ") === 0);
  eq(room[rid].exits.length, extProps.length, "room " + rid + " exit count");
  eq(room[rid].endings.length, endProps.length, "room " + rid + " ending count");
  for (const p of extProps) {
    const m = p.match(/^EXT (\d+),(\d+) (\S+) (\d+),(\d+)$/);
    const e = room[rid].exits.find(e => e.x === +m[1] && e.y === +m[2]);
    ok(!!e, "room " + rid + " has exit at " + m[1] + "," + m[2]);
    if (e) {
      eq(e.dest.room, m[3], "room " + rid + " exit dest room");
      eq(e.dest.x + "," + e.dest.y, m[4] + "," + m[5], "room " + rid + " exit dest pos");
    }
  }
  // crate sprites in this room match the dump
  const sprPos = [];
  for (const id in sprite) {
    if (id === "A") continue;
    if (sprite[id].room === rid) sprPos.push(sprite[id].x + "," + sprite[id].y);
  }
  sprPos.sort();
  const want = dump.crates.map(c => c[0] + "," + c[1]).sort();
  eq(sprPos.join("|"), want.join("|"), "room " + rid + " crate sprite positions");
}
eq(tile["1"].isWall, true, "tile 1 is wall");
eq(tile["3"].isWall, true, "tile 3 (crate on target) is wall");
ok(!tile["2"].isWall, "tile 2 (target) walkable");
eq(palette["0"].colors.length, 7, "palette has 7 colors");
ok(sprite["A"] && sprite["A"].room === summary.levels[0].start_room, "avatar in start room");

console.log("== B) scripted solution playthrough ==");
ok(dismissDialogs(), "title dismissed");
const lvl = summary.levels[0];
eq(state.room, lvl.start_room, "start room");
eq(playerPos().join(","), lvl.player_b.join(","), "player start pos");
for (const t of lvl.trace) {
  pressKey(t.key);
  if (t.ending) {
    ok(isEnding === true, "after final key, ending triggered (isEnding)");
    eq(state.room, t.room, "still in win room after final key");
  } else {
    eq(state.room, t.room, "after key " + t.key + " room");
    eq(playerPos().join(","), t.player.join(","), "after key " + t.key + " player pos");
    ok(isEnding === false, "not ending yet after " + t.key);
  }
}
ok(lvl.win_rooms.indexOf(state.room) !== -1, "ended in a win room (" + state.room + ")");

console.log("== B2) normal behaviour: stand next to crate, walk away, no push ==");
freshGame(gameData);
step(); dismissDialogs();
const freeStart = summary.levels[0].start_room;
// step next to the crate on its left side (one step right from start)
pressKey("right");
ok(state.room !== freeStart, "stepping next to crate enters the STAND room (" + state.room + ")");
ok(lvl.win_rooms.indexOf(state.room) === -1, "not a win room");
// crate must NOT have moved: the STAND room's crates belong to the same state
ok(summary.rooms[state.room].crates.length === summary.rooms[freeStart].crates.length &&
   JSON.stringify(summary.rooms[state.room].crates) === JSON.stringify(summary.rooms[freeStart].crates),
   "crate unmoved after stepping next to it");
// walk away again (up) -> back in the free room, still same crate state
pressKey("up");
eq(state.room, freeStart, "walked away -> back in FREE room, crate still unmoved");
// walk BY the crate: step onto the tile next to it (STAND room), then past it
pressKey("down"); // onto the tile beside the crate
ok(state.room !== freeStart, "stepped next to crate -> STAND room (" + state.room + ")");
pressKey("down"); // continue past it
 eq(state.room, freeStart, "walked past the crate -> FREE room, no push");
// now actually push: step next to crate again, then press INTO it
pressKey("up"); // back onto the tile left of the crate
ok(state.room !== freeStart, "standing next to crate again (" + state.room + ")");
pressKey("right"); // press INTO the crate -> push!
ok(state.room !== freeStart && state.room !== undefined, "push changed room to " + state.room);
ok(summary.rooms[state.room].crates.join("|") !== summary.rooms[freeStart].crates.join("|"),
   "crate moved after pressing into it");

console.log("== B3) push direction: stand on the RIGHT of the crate, push LEFT ==");
freshGame(gameData);
step(); dismissDialogs();
// walk around to the right side of the crate without pushing:
// up, right, right (now below-left area), right, down -> standing right of crate
for (const k of ["up", "right", "right", "right", "down"]) pressKey(k);
ok(state.room !== freeStart, "standing right of crate (STAND room " + state.room + ")");
pressKey("left"); // press INTO the crate from the right -> crate must move LEFT
eq(playerPos().join(","), "7,7", "after left push player at crate's old tile (7,7)");
eq(JSON.stringify(summary.rooms[state.room].crates), JSON.stringify([[6, 7]]),
   "crate moved LEFT to level (3,3) = bitsy (6,7), room " + state.room);

console.log("== win -> restart cycle ==");
// finish the solution from the current position is complex; just reload and
// play the full solution again to reach the ending
freshGame(gameData);
step(); dismissDialogs();
for (const t of lvl.trace) pressKey(t.key);
ok(isEnding === true, "ending reached after full solution");
let reloaded = false;
for (let i = 0; i < 12; i++) {
  press(KEY.ok);
  if (isNarrating && !isEnding) { reloaded = true; break; }
}
ok(reloaded, "game reloaded to title after win (isGameOver/reset cycle works)");
ok(dismissDialogs(), "title dismissed again after restart");
eq(state.room, lvl.start_room, "back at start room after restart");
eq(playerPos().join(","), lvl.player_b.join(","), "player reset to start pos");

console.log("== C) random walk invariants (300 presses) ==");
freshGame(gameData);
step(); dismissDialogs();
let seed = 12345;
function rnd() { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed / 0x7fffffff; }
const dirs = ["up", "down", "left", "right"];
for (let i = 0; i < 300; i++) {
  if (isNarrating || isEnding || (dialogBuffer && dialogBuffer.IsActive())) { press(KEY.ok); continue; }
  pressKey(dirs[Math.floor(rnd() * 4)]);
  const rid = state.room;
  ok(!!room[rid], "room exists after random step " + i);
  const px = player().x, py = player().y;
  const t = room[rid].tilemap[py][px];
  ok(t !== "1" && t !== "3", "player not inside a wall (room " + rid + " at " + px + "," + py + ")");
  const spr = getSpriteAt(px, py, rid);
  ok(spr === "A" || spr === null, "player tile holds only the avatar (got " + spr + ")");
  for (const id in sprite) {
    if (id === "A") continue;
    const s = sprite[id];
    if (s.room !== rid) continue;
    const st = room[rid].tilemap[s.y][s.x];
    ok(st !== "1" && st !== "3", "crate sprite not inside wall (sprite " + id + ")");
  }
  if (failures > 5) break;
}
ok(failures <= 5, "random walk completed without invariant violations");

console.log("== D) serialize/parse round-trip ==");
freshGame(gameData);
step(); dismissDialogs();
const s2 = serializeWorld();
ok(typeof s2 === "string" && s2.length > 1000, "serializeWorld produced data (" + (s2 && s2.length) + " bytes)");
const w2 = parseWorld(s2);
eq(Object.keys(w2.room).length, Object.keys(room).length, "round-trip room count");
freshGame(s2);
step(); ok(dismissDialogs(), "round-tripped game title dismissed");
eq(state.room, lvl.start_room, "round-tripped start room");
eq(playerPos().join(","), lvl.player_b.join(","), "round-tripped player pos");
for (const t of lvl.trace) {
  pressKey(t.key);
  if (t.ending) { ok(isEnding === true, "round-trip: ending triggered"); }
  else { eq(state.room + "@" + playerPos(), t.room + "@" + t.player, "round-trip step " + t.key); }
}

console.log("");
console.log(checks + " checks, " + failures + " failures");
process.exit(failures === 0 ? 0 : 1);
