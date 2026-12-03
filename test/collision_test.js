// collision_test.js -- regression test for the reported bug:
// the player's tile is the push-from tile for TWO pushes (the crate to the
// right -> push right; the crate below -> push down).  Old design fired one
// fixed exit per tile, so pushing RIGHT pushed the bottom crate DOWN.
// New design: in the STAND room each adjacent crate is a walkable tile with
// its own exit, so each direction pushes the correct crate.
//
// Since the "first push must register" fix, the player STARTS in the STAND
// room when their tile is a push-from tile (like "#P*O#"), so the very first
// keypress toward a crate already pushes it -- exactly like PuzzleScript.
// Run:  python3 test/gen_collision.py && node test/collision_test.js
const fs = require("fs");
const path = require("path");
const ROOT = path.join(__dirname, "..");

require("./load_engine")(ROOT);

const gameData = fs.readFileSync(path.join(ROOT, "test", "fixtures", "collision", "collision.bitsy"), "utf8");
const summary = JSON.parse(fs.readFileSync(path.join(ROOT, "test", "fixtures", "collision", "summary.json"), "utf8"));

let failures = 0, checks = 0;
function ok(cond, msg) { checks++; if (!cond) { failures++; console.log("FAIL: " + msg); } }
function eq(a, b, msg) { ok(a === b, msg + " (got " + JSON.stringify(a) + ", want " + JSON.stringify(b) + ")"); }

function cratesOf(rid) { return summary.rooms[rid].crates.map(c => c.join(",")).sort().join("|"); }
function withCrateMoved(crates, from, to) {
  return crates.map(c => (c[0] === from[0] && c[1] === from[1]) ? to : c)
    .map(c => c.join(",")).sort().join("|");
}

freshGame(gameData);
step();
ok(isGameLoaded === true, "loaded");
ok(dismissDialogs(), "title dismissed");
const start = summary.levels[0].start_room;
const pb = summary.levels[0].player_b;           // player bitsy pos
const crates0 = summary.rooms[start].crates;    // initial crate bitsy positions
eq(state.room, start, "start room");
eq(playerPos().join(","), pb.join(","), "player at start");
eq(cratesOf(state.room), crates0.map(c => c.join(",")).sort().join("|"), "initial crates");
const rightCrate = [pb[0] + 1, pb[1]];  // crate to the right of the player
const downCrate = [pb[0], pb[1] + 1];   // crate below the player
ok(crates0.some(c => c[0] === rightCrate[0] && c[1] === rightCrate[1]), "there is a crate right of the player");
ok(crates0.some(c => c[0] === downCrate[0] && c[1] === downCrate[1]), "there is a crate below the player");

console.log("-- push RIGHT: the very first right already pushes; right crate must move right, bottom crate untouched --");
pressKey("right"); // player starts ON the push-from tile (STAND room) -> push fires immediately
eq(playerPos().join(","), rightCrate.join(","), "player at right crate's old tile after ONE right");
eq(cratesOf(state.room), withCrateMoved(crates0, rightCrate, [rightCrate[0] + 1, rightCrate[1]]),
   "right crate moved RIGHT, bottom crate untouched");

console.log("-- reload, push DOWN: bottom crate must move down, right crate untouched --");
freshGame(gameData);
step(); dismissDialogs();
pressKey("down");  // enter the bottom crate's tile -> push down
eq(playerPos().join(","), downCrate.join(","), "player at bottom crate's old tile after ONE down");
eq(cratesOf(state.room), withCrateMoved(crates0, downCrate, [downCrate[0], downCrate[1] + 1]),
   "bottom crate moved DOWN, right crate untouched");

console.log("-- walking away from the crates must NOT push (normal behaviour) --");
freshGame(gameData);
step(); dismissDialogs();
// from the STAND room, up is a plain floor neighbor -> exit back to the FREE room, no push
pressKey("up");
eq(cratesOf(state.room), crates0.map(c => c.join(",")).sort().join("|"), "no crate moved by walking away");
eq(playerPos().join(","), [pb[0], pb[1] - 1].join(","), "player walked up");
// step back onto the push-from tile -> STAND room again, still no push
pressKey("down");
eq(cratesOf(state.room), crates0.map(c => c.join(",")).sort().join("|"), "no push when stepping next to a crate");
eq(playerPos().join(","), pb.join(","), "player back on the push-from tile (STAND room)");

console.log("");
console.log(checks + " checks, " + failures + " failures");
process.exit(failures === 0 ? 0 : 1);
