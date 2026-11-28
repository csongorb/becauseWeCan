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
already on a target. Rule (PuzzleScript): `[ > Player | Crate ] -> [ > Player |
> Crate ]`, win condition `all Target on Crate` — push the orange crate two
tiles right onto the blue target dot.

## Files

| file | what it is |
|---|---|
| `puzzlebitsy.txt` | **the Bitsy game data — upload this to Bitsy** (see below) |
| `puzzlebitsy.html` | standalone playable build — double-click to play in a browser |
| `generate.py` | generator: PuzzleScript-style level ASCII → Bitsy game data |
| `build_html.js` | wraps the game data into the standalone HTML (like Bitsy's "export game") |
| `test/harness.js` | headless test: runs the real Bitsy engine (vendored in `research/bitsy`) against the generated data — 10 000+ checks |
| `test/build_smoke.js` | builds a browser smoke-test page (already verified in a real browser) |
| `out/` | build artifacts (`puzzlebitsy.txt/.html`, `summary.json` with the room graph + solution) |
| `research/` | vendored Bitsy engine source (for tests) + PuzzleScript reference material |

## Play / import into Bitsy

- **Quick play:** open `puzzlebitsy.html` in a browser. Arrow keys / WASD to
  move, `Ctrl+R` (or `Cmd+R`) to restart.
- **Upload to Bitsy:** go to <https://bitsy.org> → open the editor → menu (☰)
  → **"import game data"** → either upload `puzzlebitsy.txt` or paste its
  whole contents into the text field → **Load**. Then press ▶ / "run" to play.
  In the editor you can also browse all 116 rooms, edit art, etc., and
  re-export.

## How the crate push is faked (no scripting in Bitsy)

Bitsy exits fire whenever a move *ends* on the exit tile, so a naive "exit on
the tile behind the crate" would push the crate even when you merely walk past
it. Instead, **each crate position gets several rooms** (116 rooms for this
level), so the crate can be accessed from all sides with normal sokoban
behaviour:

- a **FREE room** per sokoban state (crate positions): you roam it freely;
  walking past or standing next to a crate does nothing. Each tile next to a
  crate from which a push is possible carries an exit to a STAND room.
- a **STAND room** per (state, side): stepping onto that tile just means
  "standing next to the crate" (the rooms look identical, so it's seamless).
  In the STAND room that tile itself carries the push exit: pressing **into**
  the crate is a blocked move, you stay on the tile, the exit fires → you land
  in the new state's room at the crate's old tile while the crate sprite there
  has moved one tile further. Walking away exits back to the FREE room.

So: walk by a crate ✓, step next to it and go away again ✓, push only when
walking into it, from the correct side ✓ (push direction matters). Win states
(all targets covered) have an **ending** on every floor tile, so the level ends
on the next keypress, like PuzzleScript's `all Target on Crate`.

## Add more levels later

Edit the `LEVELS` list at the top of `generate.py` — each entry is a
PuzzleScript-style ASCII grid (same legend as above). Win rooms of level N
automatically link to the start room of level N+1 (the last level gets the
win ending). Then re-run:

```sh
python3 generate.py        # writes out/puzzlebitsy.txt + out/summary.json
node build_html.js         # writes out/puzzlebitsy.html
node test/harness.js       # verifies everything against the real engine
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
- the win → restart → title cycle;
- 300 random keypresses with invariants (never inside walls/crates, valid
  rooms, no crashes);
- a `serializeWorld() → parseWorld() → reload` round-trip, solved again.

A real-browser smoke test (`test/browser_smoke.html`, served over localhost)
also loaded the game, verified walk-by/stand behaviour, played the full
solution to the win ending via synthetic key events — zero JS errors.
