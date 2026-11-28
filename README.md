# puzzleBitsy — PuzzleScript tutorial level 1, recreated in Bitsy

A Bitsy game that recreates the first standard PuzzleScript tutorial level —
the default "My Game" level that the PuzzleScript editor (puzzlescript.net)
loads for every new user:

```
#########
#.......#
#.....@.#
#.P.*.O.#
#.......#
#.......#
#########
```

Legend: `#` wall, `.` floor, `P` player, `*` crate, `O` target, `@` crate
**on** a target (still a movable crate!). Rule (PuzzleScript):
`[ > Player | Crate ] -> [ > Player | > Crate ]`, win condition
`all Target on Crate` — push the orange crate two tiles right onto the blue
target dot (the red `@` crate at (6,2) already covers its target and can be
pushed off and back on, like in real PuzzleScript).

## Files

| file | what it is |
|---|---|
| `puzzlebitsy.txt` | **the Bitsy game data — upload this to Bitsy** (see below) |
| `puzzlebitsy.html` | standalone playable build — double-click to play in a browser |
| `generate.py` | generator: PuzzleScript-style level ASCII → Bitsy game data |
| `build_html.js` | wraps the game data into the standalone HTML (like Bitsy's "export game") |
| `test/harness.js` | headless test: runs the real Bitsy engine (vendored in `research/bitsy`) against the generated data — 310 000+ checks |
| `test/collision_test.js` | regression test for the multi-crate push-from-tile collision (run `python3 test/gen_collision.py` first) |
| `test/load_engine.js` | shared headless Bitsy-engine loader used by the tests |
| `test/build_smoke.js` | builds a browser smoke-test page (already verified in a real browser) |
| `out/` | build artifacts (`puzzlebitsy.txt/.html`, `summary.json` with the room graph + solution) |
| `research/` | vendored Bitsy engine source (for tests) + PuzzleScript reference material |

## Play / import into Bitsy

- **Quick play:** open `puzzlebitsy.html` in a browser. Arrow keys / WASD to
  move, `Ctrl+R` (or `Cmd+R`) to restart.
- **Upload to Bitsy:** go to <https://bitsy.org> → open the editor → menu (☰)
  → **"import game data"** → either upload `puzzlebitsy.txt` or paste its
  whole contents into the text field → **Load**. Then press ▶ / "run" to play.
  In the editor you can also browse all 3453 rooms, edit art, etc., and
  re-export. (The game data is ~4.4 MB because every crate combination gets
  its own rooms — upload the `.txt` file rather than pasting if the dialog is
  slow.)

## How the crate push is faked (no scripting in Bitsy)

Bitsy exits fire whenever a move *ends* on the exit tile, so a naive "exit on
the tile behind the crate" would push the crate even when you merely walk past
it. Instead, **each crate combination gets several rooms** (3453 rooms for this
level, since `@` is a movable crate too, giving 595 reachable crate
combinations), so crates can be accessed from all sides with normal sokoban
behaviour:

- a **FREE room** per sokoban state (crate positions): you roam it freely;
  walking past or standing next to a crate does nothing. Each tile next to a
  crate from which a push is possible carries an exit to a STAND room.
- a **STAND room** per (state, push-from tile): stepping onto that tile just
  means "standing next to the crate" (the rooms look identical, so it's
  seamless).  In the STAND room, every crate adjacent to that tile whose push
  is valid becomes a **walkable crate tile carrying its own push exit**:
  pressing toward that crate moves you onto the crate tile and the exit fires
  → you land in the new state's room at the crate's old tile while the crate
  has moved one tile further.  Because each crate tile has its own exit,
  several crates around the same tile can each be pushed in their own
  direction (no collisions).  Pressing into a wall or an unpushable crate is a
  blocked move with no exit → nothing happens.  Walking away exits back to
  the FREE room.

So: walk by a crate ✓, step next to it and go away again ✓, push only when
walking into it, from the correct side ✓ (push direction matters, even when
two crates share the same push-from tile — regression-tested in
`test/collision_test.js`). Win states (all targets covered) have an
**ending** on every floor tile, so the level ends on the next keypress, like
PuzzleScript's `all Target on Crate`.

## Add more levels later

Edit the `LEVELS` list at the top of `generate.py` — each entry is a
PuzzleScript-style ASCII grid (same legend as above; `@` = crate on target,
movable). Win rooms of level N automatically link (via exits on every floor
tile) to the start room of level N+1; the last level gets the win ending.
Room ids are unique across levels. Verified with a 2-level build (Tutorial 1 +
the "Basic" sokoban level). Then re-run:

```sh
python3 generate.py            # writes out/puzzlebitsy.txt + out/summary.json
node build_html.js             # writes out/puzzlebitsy.html
node test/harness.js           # verifies everything against the real engine
python3 test/gen_collision.py && node test/collision_test.js   # collision regression
```

Copy the new `out/puzzlebitsy.txt` to the repo root (or upload `out/` files
directly) and import into Bitsy as above.

## Tests (all passing)

`node test/harness.js` loads the generated game into the actual Bitsy v8.15
engine (headless, DOM stubbed) and checks:

- the parsed world matches the generator room-by-room (tilemaps, exits,
  endings, walls, palette, sprites);
- a scripted playthrough of the solution (`right, right, right`, then any
  arrow) step by step — room/player/ending after every keypress;
- normal behaviour: step next to a crate and walk away / walk past it → no
  push (back in the FREE room); only pressing into the crate pushes it;
- push direction: standing on the right of the crate and pressing left moves
  the crate left;
- the `@` crate is movable too: pushing it down off its target works, and the
  level is then (correctly) not won until its target is covered again;
- the win → restart → title cycle;
- 300 random keypresses with invariants (never inside walls/crates, valid
  rooms, no crashes);
- a `serializeWorld() → parseWorld() → reload` round-trip, solved again.

A real-browser smoke test (`test/browser_smoke.html`, served over localhost)
also loaded the game, verified walk-by/stand behaviour, played the full
solution to the win ending via synthetic key events — zero JS errors.
