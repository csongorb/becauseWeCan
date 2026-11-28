# puzzleBitsy — PuzzleScript Sokoban, recreated in Bitsy

A Bitsy game generated from a **normal PuzzleScript file** (`input.txt`, the
"Simple Block Pushing Game" sokoban example by David Skinner — title, author,
homepage, both levels, colors, sprites and win behaviour are all taken from the
file). The game starts with a small intro screen:

```
Because we can.

Puzzle Script Sokoban recreated in Bitsy.
```

followed by the PuzzleScript-style title screen (title, `by author`,
homepage, "start game"). Winning the last level shows the PuzzleScript win
text and returns to the title screen, like the original.

## Files

| file | what it is |
|---|---|
| `puzzlebitsy.txt` | **the Bitsy game data — upload this to Bitsy** (see below) |
| `puzzlebitsy.html` | standalone playable build — double-click to play in a browser |
| `input.txt` | the PuzzleScript source file the current build was generated from |
| `generate.py` | generator: parses a PuzzleScript file (or the built-in tutorial-1 model) → Bitsy game data |
| `build_html.js` | wraps the game data into the standalone HTML (like Bitsy's "export game") |
| `test/harness.js` | headless test: runs the real Bitsy engine (vendored in `research/bitsy`) against the generated data — 241 083 checks |
| `test/collision_test.js` | regression test for the multi-crate push-from-tile collision (run `python3 test/gen_collision.py` first) |
| `test/load_engine.js` | shared headless Bitsy-engine loader used by the tests |
| `test/build_smoke.js` | builds a browser smoke-test page (verified in a real browser) |
| `out/` | build artifacts (`puzzlebitsy.txt/.html`, `summary.json` with the room graph + solution) |
| `research/` | vendored Bitsy engine source (for tests) + PuzzleScript source (reference) |

## Play / import into Bitsy

- **Quick play:** open `puzzlebitsy.html` in a browser. Arrow keys / WASD to
  move, `Ctrl+R` (or `Cmd+R`) to restart.
- **Upload to Bitsy:** go to <https://bitsy.org> → open the editor → menu (☰)
  → **"import game data"** → either upload `puzzlebitsy.txt` or paste its
  whole contents into the text field → **Load**. Then press ▶ / "run" to play.
  (The game data is ~5.5 MB because every crate combination gets its own
  rooms — upload the `.txt` file rather than pasting if the dialog is slow.)

## Usage

```sh
python3 generate.py input.txt   # any PuzzleScript file → out/puzzlebitsy.txt + out/summary.json
python3 generate.py             # built-in: PuzzleScript's default tutorial level 1 ("My Game")
node build_html.js              # → out/puzzlebitsy.html
node test/harness.js            # full verification against the real Bitsy engine
python3 test/gen_collision.py && node test/collision_test.js   # collision regression
node test/build_smoke.js        # rebuild the browser smoke page
```

Copy `out/puzzlebitsy.txt` / `out/puzzlebitsy.html` to the repo root after a
build (as done here), or upload the `out/` files directly.

`generate.py` parses standard PuzzleScript: `title`/`author`/`homepage`
metadata, `OBJECTS` (colors + 5×5 art), `LEGEND`, `COLLISIONLAYERS`, the
sokoban `rules` (`[ > Player | Crate ] -> [ > Player | > Crate ]`) and
`WINCONDITIONS` (`all Target on Crate`), and `LEVELS` (ASCII grids, `#` wall,
`.` floor, `P` player, `*` crate, `O` target, `@` crate **on** a target —
still a movable crate). Levels must fit in 16×16 (Bitsy's room size).

### Colors, figures, sound

- **Colors:** the PuzzleScript palette (mastersystem) is mapped onto the
  Bitsy palette; walls/floor/targets use solid tiles with the PS colors,
  the player and crates use sprites drawn from the PS 5×5 object art
  (scaled to 8×8), crate-on-target gets a blend of both. Background = PS
  background color.
- **Sound:** the PS `sfx` crate-move blip is recreated as a Bitsy `BLIP`
  attached to crate sprites — it plays when you bump into a crate you can't
  push (Bitsy has no sound hook on exits, so the push itself is silent;
  that's a Bitsy limitation).

## How the crate push is faked (no scripting in Bitsy)

Bitsy exits fire whenever a move *ends* on the exit tile, so a naive "exit on
the tile behind the crate" would push the crate even when you merely walk past
it. Instead, **each crate combination (sokoban state) gets several rooms**
(5176 rooms for the 2-level input file), so crates can be accessed from all
sides with normal sokoban behaviour:

- a **FREE room** per crate state: you roam it freely; walking past or
  standing next to a crate does nothing. Each tile next to a crate from
  which a push is possible carries an exit to a STAND room.
- a **STAND room** per (state, push-from tile): stepping onto that tile just
  means "standing next to the crate" (the rooms look identical, so it's
  seamless). In the STAND room, every crate adjacent to that tile whose push
  is valid becomes a **walkable crate tile carrying its own push exit**:
  pressing toward that crate moves you onto the crate tile and the exit
  fires → you land in the new state's room at the crate's old tile while the
  crate has moved one tile further. Because each crate tile has its own
  exit, several crates around the same tile can each be pushed in their own
  direction (no collisions). Pressing into a wall or an unpushable crate is a
  blocked move with no exit → nothing happens. Walking away exits back to
  the FREE room.

So: walk by a crate ✓, step next to it and go away again ✓, push only when
walking into it, from the correct side ✓ (push direction matters, even when
two crates share the same push-from tile — regression-tested in
`test/collision_test.js`). Non-final win states link (exits on every floor
tile) to the next level's start room; the last level's win states have an
**ending** on every floor tile, so the game ends on the next keypress, like
PuzzleScript's `all Target on Crate`.

## Add more levels

Just point the generator at another PuzzleScript file:
`python3 generate.py mygame.txt`. Any number of levels works — win rooms of
level N link to level N+1's start room automatically, room ids are unique
across levels, and the last level gets the win ending. (The built-in no-arg
mode is the classic single tutorial level:

```
#########
#.......#
#.....@.#
#.P.*.O.#
#.......#
#.......#
#########
```

)

## Tests (all passing)

`node test/harness.js` loads the generated game into the actual Bitsy v8.15
engine (headless, DOM stubbed) and checks (241 083 checks, 0 failures):

- the parsed world matches the generator room-by-room (tilemaps, exits,
  endings, walls, palette, sprites);
- a scripted playthrough of **all levels'** solutions, step by step —
  room/player/ending after every keypress, including the level-to-level
  links (winning level N lands you in level N+1's start room) and the final
  win ending;
- the win → restart → title cycle;
- 300 random keypresses with invariants (never inside walls/crates, valid
  rooms, no crashes);
- a `serializeWorld() → parseWorld() → reload` round-trip, solved again.

`test/collision_test.js` (16 checks) covers the reported corner case where
two crates share one push-from tile (`xxpcx` / `xxcxx`): pushing right moves
only the right crate, pushing down only the bottom one, and blocked moves
never push.

A real-browser smoke test (`test/browser_smoke.html`, served over localhost)
booted the exported game in an actual browser, dismissed the title, verified
walk-by/stand-next-to-crate without pushing, played both levels' solutions
to the win ending (room 0 → 181 → ending) via synthetic key events — zero
JS errors.
