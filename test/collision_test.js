// collision_test.js -- regression test for the reported bug:
// the player's tile is the push-from tile for TWO pushes (the crate to the
// right -> push right; the crate below -> push down).  Old design fired one
// fixed exit per tile, so pushing RIGHT pushed the bottom crate DOWN.
// New design: in the STAND room each adjacent crate is a walkable tile with
// its own exit, so each direction pushes the correct crate.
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

console.log("-- push RIGHT: right crate must move right, bottom crate untouched --");
pressKey("right"); // blocked by crate sprite in FREE -> exit on push-from tile -> STAND room
eq(playerPos().join(","), pb.join(","), "still on push-from tile after first right (STAND room)");
pressKey("right"); // enter the right crate's tile -> push right
eq(playerPos().join(","), rightCrate.join(","), "player at right crate's old tile");
eq(cratesOf(state.room), withCrateMoved(crates0, rightCrate, [rightCrate[0] + 1, rightCrate[1]]),
   "right crate moved RIGHT, bottom crate untouched");

console.log("-- reload, push DOWN: bottom crate must move down, right crate untouched --");
freshGame(gameData);
step(); dismissDialogs();
pressKey("down");  // -> STAND room
pressKey("down");  // enter the bottom crate's tile -> push down
eq(playerPos().join(","), downCrate.join(","), "player at bottom crate's old tile");
eq(cratesOf(state.room), withCrateMoved(crates0, downCrate, [downCrate[0], downCrate[1] + 1]),
   "bottom crate moved DOWN, right crate untouched");

console.log("-- blocked move while on the push-from tile must NOT push (old bug) --");
freshGame(gameData);
step(); dismissDialogs();
// player starts ON the push-from tile (7,7); pressing into the crate below is
// a blocked move -> in the OLD design this fired the push exit on that tile
pressKey("down");
eq(cratesOf(state.room), crates0.map(c => c.join(",")).sort().join("|"), "no crate moved by blocked move on push-from tile");
eq(playerPos().join(","), pb.join(","), "player unmoved");
ok(state.room !== start, "blocked move routed to STAND room (standing), not a push: room " + state.room);
// walking away from the STAND room works and still doesn't push
pressKey("up");
eq(cratesOf(state.room), crates0.map(c => c.join(",")).sort().join("|"), "still no push after walking away");

console.log("");
console.log(checks + " checks, " + failures + " failures");
process.exit(failures === 0 ? 0 : 1);
