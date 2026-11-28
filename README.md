# puzzleBitsy — PuzzleScript Sokoban, recreated in Bitsy

A Bitsy game generated from a **normal PuzzleScript file** (`input.txt`, the
"Simple Block Pushing Game" sokoban example by David Skinner — title, author,
homepage, both levels, colors, sprites and win behaviour are all taken from the
file). The game starts with a small intro screen:

```
Because we can.
```

followed by the PuzzleScript-style title screen (title, `by author`,
"recreated in Bitsy." / "by a generator that was generated" / "by Mistral
Large 4 and csongorb.", "start game"). Winning the last level shows the same
credit block on the win screen and returns to the title screen, like the
original.

## Files

| file | what it is |
|---|---|
| `puzzlebitsy.txt` | **the Bitsy game data — upload this to Bitsy** (see below) |
| `puzzlebitsy.html` | standalone playable build — double-click to play in a browser |
| `input.txt` | the PuzzleScript source file the current build was generated from |
| `generate.py` | generator: parses a PuzzleScript file (or the built-in tutorial-1 model) → Bitsy game data |
| `build_html.js` | wraps the game data into the standalone HTML (like Bitsy's "export game") |
| `journal.md` | the story of the project: each challenge, what was tried, what broke, what fixed it |
| `test/harness.js` | headless test: runs the real Bitsy engine (vendored in `research/bitsy`) against the generated data — 250 702 checks |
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
  In the editor you can browse all 5176 rooms, edit art, etc. (The game data
  is ~5.5 MB because every crate combination gets its own rooms — upload the
  `.txt` file rather than pasting if the dialog is slow.)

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

- **Colors:** the PuzzleScript palette (mastersystem) is mapped 1:1 onto the
  Bitsy palette; palette[0] = the PS background color = the screen background.
  The margin around the (≤16×16) level inside each room is a solid **black
  void tile**, distinct from walls. Walls are exact **two-tone** PS art:
  Bitsy tiles render `1`-pixels in `COL` and `0`-pixels in `BGC`, so a
  2-color PS object (e.g. brown/darkbrown wall) is reproduced precisely.
- **Figures:** PS objects are 5×5 pixel art scaled to 8×8 (nearest neighbor).
  Targets are rings with transparent background (`BGC *`) — no colored plate
  behind them. **Crates are hollow** (PS crate outline, `BGC *`): the floor is
  flat background color, so a crate renders pixel-identically whether it's a
  sprite in a FREE room or a walkable tile in a STAND room (see the note
  below). A **crate on a target is two-colored**: hollow crate outline in the
  crate color over a solid target-colored middle (`BGC` fills the art's `0`
  pixels) — same trick as the two-tone wall.
- **Sound:** the PS `Crate move` sfx is a Bitsy `BLIP` on an **invisible item**
  placed on every walkable crate tile of every STAND room. Stepping onto the
  crate tile (i.e. performing the push) picks the item up — Bitsy plays the
  item's blip *and* still fires the tile's exit, so the sound coincides with
  the push. Bumping into a crate is silent (crate sprites carry no blip).
  Caveat: a picked-up item stays gone for that room instance, so re-pushing
  from the exact same STAND room is silent the second time.

## How the crate push is faked (no scripting in Bitsy)

Bitsy has no scripting, and its one movement primitive is the **exit**: when a
keypress moves you (or even *tries* to move you — a blocked move counts too)
and the move **ends** on a tile that has an exit, you are teleported to the
exit's destination room/tile. There is no notion of "push this object". So the
whole sokoban is faked by giving **every crate configuration its own set of
rooms**, chained together by exits. For the 2-level input file that's 5176
rooms; every room looks exactly like the level, so the teleports are invisible.

### The sokoban state graph

First the generator plays sokoban *in its head*: from the level grid it builds
the graph of all reachable **states** = the set of crate positions
(`frozenset`), with directed edges = pushes `(crate, direction, player-tile,
new-state)`, and marks the **win states** (`all Target on Crate`, i.e. every
target cell has a crate — note `@` counts as both). `out/summary.json` dumps
this graph plus a BFS solution per level.

### Two room kinds per state

For each state `S` and each **push-from tile** `T` (a floor tile adjacent to a
crate such that pushing from `T` is legal in `S`), the generator emits:

- **one FREE room** `FREE(S)` — you roam the level here; every crate is a
  solid sprite (sprites block movement);
- **one STAND room** `STAND(S, T)` per push-from tile `T`.

```
FREE(S)  -- walk onto tile T -->  STAND(S,T)      (rooms look identical)
```

### What happens when you press a direction

```
                        FREE(S)
   you are on tile T, crate C is next to T in direction d
        │
        │  press d  (move blocked by crate sprite, you stay on T,
        │           but T carries an exit because a push from T exists)
        ▼
   STAND(S,T)   -- looks the same as FREE(S)
        │
        │  in STAND(S,T) every crate adjacent to T with a legal push
        │  is a WALKABLE crate tile with its OWN exit:
        │
        │     press toward crate C  →  you step ONTO C's tile
        │        → C's tile exit fires  →  you land in the room of the
        │          NEW state S′ at C's old tile, and C has moved one
        │          tile further (it's a sprite in S′'s FREE room)
        │
        │     press any other way    →  normal exit back to FREE(S)
        │          (or to STAND(S,T′) if you walk onto another push-from tile)
        │
        │     press into a wall / unpushable crate  →  blocked move,
        │          no exit on T  →  nothing happens
        ▼
   FREE(S′) or STAND(S,T′)
```

In ASCII, one concrete situation (state with crates at `C1` right of you and
`C2` below you; you stand on `T`):

```
FREE(S):                     STAND(S,T):                  after pushing C1 right:
                             (identical look)              FREE(S′):
  ┌───┬───┬───┐               ┌───┬───┬───┐               ┌───┬───┬───┐
  │   │   │   │               │   │   │   │               │   │   │   │
  ├───┼───┼───┤               ├───┼───┼───┤               ├───┼───┼───┤
  │   │ T │ C1│── you press →   │   │ T │ C1│── onto C1 →   │   │ C1'│   │
  ├───┼───┼───┤   right         ├───┼───┼───┤               ├───┼───┼───┤
  │   │ C2│   │               │   │ C2│   │               │   │ C2│   │
  └───┴───┴───┘               └───┴───┴───┘               └───┴───┴───┘
   crates are sprites          C1,C2 are walkable tiles     C1 moved, sprite again
   (block you)                 (each with its own exit)
```

### Why the STAND rooms are needed (the two bugs they fix)

1. **"Walk past a crate" must not push it.** If the exit sat on the tile
   *behind* the crate, then merely *standing next to* the crate and pressing
   toward it would teleport you — a push. Worse, a blocked move also fires
   exits, so walking up to a crate from any side would already fire things.
   With the two-room trick, stepping onto `T` only means "I'm standing next
   to a crate"; nothing moves until you actually step *onto* the crate tile
   inside the STAND room.
2. **Several crates can share one push-from tile** (`xxpcx` / `xxcxx`). A
   single exit on `T` cannot know which crate you meant, and the old design
   pushed the wrong one (pressing right pushed the *bottom* crate down). In
   `STAND(S,T)` each adjacent crate is its own walkable tile with its own
   exit, so the direction you press selects the crate — regression-tested in
   `test/collision_test.js`.

### Winning and level flow

- A **win state** gets no exits; instead every floor tile of its FREE room
  carries an **ending** (`END`) on the last level, so the win screen appears
  on the next keypress — like PuzzleScript's `all Target on Crate`. On
  non-final levels the win room instead has exits on every floor tile
  linking to the **next level's start room**, so winning level N drops you
  into level N+1. Winning the last level shows the PS-style win dialog and
  returns to the title screen.

### Why the floor is flat and crates are hollow (the sprite bug, revisited)

In FREE rooms a crate is a **sprite** (it must block you), drawn over the
floor tile; in STAND rooms the pushable crates must be **walkable tiles** (so
the exit can fire when you step onto them). Bitsy rooms have a single tile
layer, so a tile *replaces* the floor cell: a hollow crate **tile** showed the
flat room background through its middle, while the hollow crate **sprite** in
a FREE room showed the (then speckled) floor tile — standing next to a crate
made it visibly change into "another sprite with a light-green middle".
The fix keeps crates hollow but makes the two room kinds pixel-identical:
the floor tile is **flat** background color and both the crate tile and the
crate sprite use the **same hollow art + color with transparent background
(`BGC *`)** — the middle shows the same flat color in both room kinds. The
harness asserts this: crate tile art+col+bgc must equal crate sprite
art+col+bgc (likewise for crate-on-target).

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
engine (headless, DOM stubbed) and checks (250 702 checks, 0 failures):

- the parsed world matches the generator room-by-room (tilemaps, exits,
  endings, walls, palette, sprite positions);
- **visual consistency:** the walkable crate tiles (used in STAND rooms)
  render identically to the crate sprites (used in FREE rooms) — same art,
  color and background, so crates don't change appearance when you stand next
  to them; target/crate tiles have transparent backgrounds (`BGC *`), the
  crate-on-target tile is two-tone (crate outline over target color);
- **sound placement:** crate sprites carry no blip (bumping is silent), the
  invisible push-sound item exists with `BLIP 1`, and every STAND room's item
  count matches the generator;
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
