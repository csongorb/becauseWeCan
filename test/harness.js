// harness.js -- headless test of the generated Bitsy game using the REAL
// Bitsy engine (v8.15, vendored in research/bitsy).  Run:  node test/harness.js
//
// Verifies, against the actual engine:
//  A) the parsed world matches the generator room-by-room (tilemaps, exits,
//     endings, sprites, walls, palette)
//  B) the scripted solution plays through key-by-key, matching
//     room/player/ending after every keypress
//  B2) "normal behaviour": step next to a crate and walk away / past it -> no push
//  B3) push direction: standing on the right of a crate + pressing left moves it left
//  B4) the '@' crate is movable too (push it down off its target)
//  C) 300 random keypresses, invariants hold
//  D) serializeWorld() -> parseWorld() -> reload round-trip, still solvable
//  E) game data is safe to embed in HTML (no "</script>")
const fs = require("fs");
const path = require("path");

const ROOT = path.join(__dirname, "..");
// which game build to test: env PWB_OUT or the default sokoban build
const OUT = process.env.PWB_OUT || path.join(ROOT, "output", "sokoban_basic");
require("./load_engine")(ROOT);   // sets up stubs + engine globals + step/pressKey/...

// ------------------------------------------------------------- game data ---
const bitsyFile = fs.readdirSync(OUT).find(f => f.endsWith(".bitsy"));
if (!bitsyFile) throw new Error("no .bitsy file in " + OUT);
const gameData = fs.readFileSync(path.join(OUT, bitsyFile), "utf8");
const summary = JSON.parse(fs.readFileSync(path.join(OUT, "summary.json"), "utf8"));

// ------------------------------------------------------------- helpers -----
let failures = 0;
let checks = 0;
function ok(cond, msg) {
  checks++;
  if (!cond) { failures++; console.log("FAIL: " + msg); }
}
function eq(a, b, msg) { ok(a === b, msg + " (got " + JSON.stringify(a) + ", want " + JSON.stringify(b) + ")"); }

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
let totalSprites = 0;
for (const id in sprite) if (id !== "A") totalSprites++;
let expectedSprites = 0;
for (const rid of Object.keys(summary.rooms)) expectedSprites += summary.rooms[rid].sprites.length;
eq(totalSprites, expectedSprites, "sprite count = sum of per-room sprites");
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
  const sprPos = [];
  for (const id in sprite) {
    if (id === "A") continue;
    if (sprite[id].room === rid) sprPos.push(sprite[id].x + "," + sprite[id].y);
  }
  sprPos.sort();
  const want = dump.sprites.map(c => c[0] + "," + c[1]).sort();
  eq(sprPos.join("|"), want.join("|"), "room " + rid + " sprite positions");
  const itmProps = dump.props.filter(p => p.indexOf("ITM ") === 0);
  eq(room[rid].items.length, itmProps.length, "room " + rid + " item count");
  for (const p of itmProps) {
    const m = p.match(/^ITM (\S+) (\d+),(\d+)$/);
    const it = room[rid].items.find(i => i.x === +m[2] && i.y === +m[3]);
    ok(!!it && it.id === m[1], "room " + rid + " has item " + m[1] + " at " + m[2] + "," + m[3]);
  }
}
const meta = summary.meta;
const wallTile = meta.wall_tile;
eq(tile[wallTile].isWall, true, "wall tile is wall");
eq(tile[meta.void_tile].isWall, true, "void (margin) tile is wall");
ok(!tile[meta.target_tile].isWall, "target tile walkable");
ok(!tile["d"].isWall && !tile["e"].isWall, "crate tiles d/e walkable");
eq(tile[meta.target_tile].bgc, -16, "target tile background transparent (no green plate behind ring)");
eq(tile["d"].bgc, -16, "crate tile background transparent (hollow middle shows floor/bg)");
// crate-on-target is two-color: hollow crate in crate color over target-colored middle
ok(tile["e"].bgc >= 0 && tile["e"].bgc !== -16, "crate-on-target tile middle uses the target color (two-tone)");
eq(tile["e"].col, tile["d"].col, "crate-on-target outline uses the crate color");
if (meta.push_sound) {
  ok(item["P"] && item["P"].blip === "1", "push-sound item exists with BLIP 1");
  let crateSpritesWithBlip = 0;
  for (const id in sprite)
    if (id !== "A" && (sprite[id].name === "crate" || sprite[id].name === "crate on target") && sprite[id].blip != null)
      crateSpritesWithBlip++;
  eq(crateSpritesWithBlip, 0, "crate sprites have NO blip (bump is silent, only the push sounds)");
  // cats: one per room, each with the meow blip and its own "I'm <name>" dialog
  let catCount = 0, catsWithMeow = 0, catsWithDlg = 0;
  for (const id in sprite) {
    if (id === "A") continue;
    if (sprite[id].dlg != null && String(sprite[id].dlg).indexOf("cat") === 0) {
      catCount++;
      if (sprite[id].blip === "2") catsWithMeow++;
      catsWithDlg++;
    }
  }
  eq(catCount, roomIds.length, "one cat sprite per room");
  eq(catsWithMeow, catCount, "every cat has the meow BLIP 2");
  eq(catsWithDlg, catCount, "every cat has its own dialog");
  const catCols = new Set(), catNames = new Set();
  for (const id in sprite) {
    if (id === "A") continue;
    if (sprite[id].dlg != null && String(sprite[id].dlg).indexOf("cat") === 0) {
      catCols.add(sprite[id].col);
      catNames.add(sprite[id].name);
    }
  }
  ok(catCols.size > 10, "cats flicker in many different colors (" + catCols.size + " distinct)");
  eq(catNames.size, catCount, "every cat has a different (randomly shuffled) name");
  // cats jump around: many distinct wall positions within one level
  const lvl0 = summary.levels[0];
  const posSet = new Set();
  for (const id in sprite)
    if (sprite[id].dlg != null && String(sprite[id].dlg).indexOf("cat") === 0 && summary.rooms[sprite[id].room] && summary.rooms[sprite[id].room].level === 0)
      posSet.add(sprite[id].x + "," + sprite[id].y);
  ok(posSet.size > 1, "cats sit at different wall positions within a level (" + posSet.size + " distinct in level 1)");
  // dialog variants: standard "Hallo! / I'm X." and every 5th asks about another cat
  let standard = 0, asker = 0;
  for (let i = 0; i < catCount; i++) {
    const d = dialog["cat" + i];
    if (!d) continue;
    const txt = (d.src || "").replace(/"""/g, "").trim();
    if (txt.indexOf("Have you seen") >= 0) asker++;
    else if (txt.indexOf("Hallo!") === 0) standard++;
  }
  ok(standard + asker === catCount, "every cat dialog matches a template (" + (standard + asker) + "/" + catCount + ")");
  ok(asker > 0, "some cats ask about another cat (" + asker + " of " + catCount + ", weighted by tools/cat_dialogs.txt)");
}
// visual consistency: the walkable crate TILES used in STAND rooms must render
// exactly like the crate SPRITES used in FREE rooms (same art + color), so a
// crate never changes appearance when you stand next to it
{
  const lines = gameData.split("\n");
  function blockArt(type, id) {
    const i = lines.findIndex(l => l === type + " " + id);
    if (i < 0) return null;
    const art = lines.slice(i + 1, i + 9).join("|");
    const rest = lines.slice(i + 9, i + 20);
    const colLine = rest.find(l => l.indexOf("COL ") === 0);
    const bgcLine = rest.find(l => l.indexOf("BGC ") === 0);
    return art + "#" + (colLine ? colLine.slice(4) : "?") + "#" + (bgcLine ? bgcLine.slice(4) : "?");
  }
  function firstSpriteArt(name) {
    for (let i = 0; i < lines.length; i++) {
      if (lines[i].indexOf("SPR ") === 0) {
        const art = lines.slice(i + 1, i + 9).join("|");
        const rest = lines.slice(i + 9, i + 20);
        const colLine = rest.find(l => l.indexOf("COL ") === 0);
        const bgcLine = rest.find(l => l.indexOf("BGC ") === 0);
        const nameLine = rest.find(l => l.indexOf("NAME ") === 0);
        if (nameLine === "NAME " + name) return art + "#" + (colLine ? colLine.slice(4) : "?") + "#" + (bgcLine ? bgcLine.slice(4) : "?");
      }
    }
    return null;
  }
  const tileD = blockArt("TIL", "d"), tileE = blockArt("TIL", "e");
  const sprCrate = firstSpriteArt("crate"), sprOT = firstSpriteArt("crate on target");
  ok(!!tileD && !!sprCrate, "found crate tile + sprite definitions");
  ok(!!tileE && !!sprOT, "found crate-on-target tile + sprite definitions");
  if (tileD && sprCrate) eq(tileD, sprCrate, "crate tile renders identically to crate sprite (art+col+bgc)");
  if (tileE && sprOT) eq(tileE, sprOT, "crate-on-target tile renders identically to its sprite (art+col+bgc)");
}
if (meta.builtin)
  ok(room[summary.levels[0].start_room].tilemap[6][9] === meta.target_tile, "'@' cell (6,2)->bitsy(9,6) is a walkable target tile");
eq(palette["0"].colors.length, meta.palette_size, "palette size");
ok(sprite["A"] && sprite["A"].room === summary.levels[0].start_room, "avatar in start room");

console.log("== B) scripted solution playthrough (all levels) ==");
ok(dismissDialogs(), "title dismissed");
const numLevels = summary.levels.length;
for (let li = 0; li < numLevels; li++) {
  const lvl = summary.levels[li];
  eq(state.room, lvl.start_room, "level " + li + " start room");
  eq(playerPos().join(","), lvl.player_b.join(","), "level " + li + " player start pos");
  for (const t of lvl.trace) {
    pressKey(t.key);
    if (t.ending) {
      if (li === numLevels - 1) {
        ok(isEnding === true, "after final key of last level, ending triggered (isEnding)");
        eq(state.room, t.room, "still in win room after final key");
      } else {
        // level-win link: exit to next level's start room
        ok(isEnding === false, "link is an exit, not an ending");
        eq(state.room, summary.levels[li + 1].start_room, "after winning level " + li + ", in level " + (li + 1) + " start room");
        eq(playerPos().join(","), summary.levels[li + 1].player_b.join(","), "player at next level start pos");
      }
    } else {
      eq(state.room, t.room, "L" + li + " after key " + t.key + " room");
      eq(playerPos().join(","), t.player.join(","), "L" + li + " after key " + t.key + " player pos");
      ok(isEnding === false, "not ending yet after " + t.key);
    }
  }
}
const lastLvl = summary.levels[numLevels - 1];
ok(lastLvl.win_rooms.indexOf(state.room) !== -1, "ended in a win room (" + state.room + ")");

if (meta.builtin) {
console.log("== B2) normal behaviour: stand next to crate, walk away / past, no push ==");
freshGame(gameData);
step(); dismissDialogs();
const freeStart = summary.levels[0].start_room;
pressKey("right"); // step next to the crate on its left side
ok(state.room !== freeStart, "stepping next to crate enters STAND room (" + state.room + ")");
ok(JSON.stringify(summary.rooms[state.room].crates) === JSON.stringify(summary.rooms[freeStart].crates),
   "crate unmoved after stepping next to it");
pressKey("up");    // walk away
eq(state.room, freeStart, "walked away -> back in FREE room");
pressKey("down");  // back onto the tile beside the crate
ok(state.room !== freeStart, "stepped next to crate again (" + state.room + ")");
pressKey("down");  // walk past it
eq(state.room, freeStart, "walked past the crate -> FREE room, no push");
pressKey("up");    // back next to the crate
ok(state.room !== freeStart, "standing next to crate again (" + state.room + ")");
pressKey("right"); // press INTO the crate -> push!
ok(JSON.stringify(summary.rooms[state.room].crates) !== JSON.stringify(summary.rooms[freeStart].crates),
   "crate moved after pressing into it (room " + state.room + ")");

console.log("== B3) push direction: stand RIGHT of the crate, push LEFT ==");
freshGame(gameData);
step(); dismissDialogs();
for (const k of ["up", "right", "right", "right", "down"]) pressKey(k);
ok(state.room !== freeStart, "standing right of crate (room " + state.room + ")");
pressKey("left"); // press INTO the crate from the right -> crate must move LEFT
eq(playerPos().join(","), "7,7", "after left push player at crate's old tile (7,7)");
const cratesAfter = summary.rooms[state.room].crates.map(c => c.join(",")).sort();
eq(JSON.stringify(cratesAfter), JSON.stringify(["6,7", "9,6"]),
   "crate moved LEFT to level (3,3)=bitsy(6,7); '@' crate still at (6,2)=bitsy(9,6); room " + state.room);

console.log("== B4) the '@' crate is movable too (push it DOWN off its target) ==");
freshGame(gameData);
step(); dismissDialogs();
for (const k of ["up", "up", "right", "right", "right", "right"]) pressKey(k);
pressKey("down"); // press INTO the '@' crate -> push it down onto the O target
eq(playerPos().join(","), "9,6", "after pushing '@' down, player at its old tile (9,6)");
const cratesAfter2 = summary.rooms[state.room].crates.map(c => c.join(",")).sort();
eq(JSON.stringify(cratesAfter2), JSON.stringify(["7,7", "9,7"]),
   "'@' crate moved DOWN from (6,2) to (6,3)=bitsy(9,7); room " + state.room);
ok(lastLvl.win_rooms.indexOf(state.room) === -1, "not a win room: target (6,2) is now uncovered");
}

function playAllLevels() {
  for (let li = 0; li < summary.levels.length; li++)
    for (const t of summary.levels[li].trace) pressKey(t.key);
}

console.log("== win -> restart cycle ==");
freshGame(gameData);
step(); dismissDialogs();
playAllLevels();
ok(isEnding === true, "ending reached after full solution (all levels)");
let reloaded = false;
for (let i = 0; i < 60; i++) {
  press(KEY.ok);
  if (isNarrating && !isEnding) { reloaded = true; break; }
}
ok(reloaded, "game reloaded to title after win");
ok(dismissDialogs(), "title dismissed again after restart");
eq(state.room, summary.levels[0].start_room, "back at start room after restart");
eq(playerPos().join(","), summary.levels[0].player_b.join(","), "player reset to start pos");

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
  ok(t !== wallTile, "player not inside a wall (room " + rid + " at " + px + "," + py + ")");
  const spr = getSpriteAt(px, py, rid);
  ok(spr === "A" || spr === null, "player tile holds only the avatar (got " + spr + ")");
  for (const id in sprite) {
    if (id === "A") continue;
    const s = sprite[id];
    if (s.room !== rid) continue;
    if (s.dlg != null && String(s.dlg).indexOf("cat") === 0) continue; // cats live ON walls by design
    const st = room[rid].tilemap[s.y][s.x];
    ok(st !== wallTile, "crate sprite not inside wall (sprite " + id + ")");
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
eq(state.room, summary.levels[0].start_room, "round-tripped start room");
eq(playerPos().join(","), summary.levels[0].player_b.join(","), "round-tripped player pos");
for (let li = 0; li < summary.levels.length; li++) {
  const lvl = summary.levels[li];
  for (const t of lvl.trace) {
    pressKey(t.key);
    if (t.ending && li === summary.levels.length - 1) { ok(isEnding === true, "round-trip: ending triggered"); }
    else { eq(state.room + "@" + playerPos(), t.room + "@" + t.player, "round-trip L" + li + " step " + t.key); }
  }
}

console.log("");
console.log(checks + " checks, " + failures + " failures");
process.exit(failures === 0 ? 0 : 1);
