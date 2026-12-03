# Puzzle Script to Bitsy

How the generator works.

## Layout

| path | what it is |
|---|---|
| `tools/generate.py` | the generator: parses a PuzzleScript file (or the built-in tutorial model) into Bitsy game data |
| `tools/build_html.js` | wraps a build's game data into a standalone playable HTML (like Bitsy's "export game"); run once per output folder: `node tools/build_html.js output/<game>` |
| `tools/render_map.py` | draws a build's Bitsy room graph as one SVG per level: `output/<game>/map_level<N>.svg` — generative-art style: force-directed layout (positions from connectivity only), fixed-size dots, no room numbers, small level thumbnail in the header. Colors: green = can still reach a win room (drawn over the pale red dead rooms/edges), one straight-segment blue polyline = solution route (start room → win room), gold = win rooms, orange dot = start room. Flags: `--columns` (old BFS-depth layout), `--labels` (add room ids) |
| `tools/render_sketch.py` | generates only the **data** for the shared p5.js sketch: `output/<game>/sketch/data.json` + `data.js` (room graph with the same force-directed layout as the SVG maps, per-room tilemaps/bboxes/player-stay positions). The sketch code lives once in `sketch/` (`index.html`, `style.css`, `sketch.js`, `p5-fallback.js`) and loads any game via `sketch/index.html?game=<output folder name>` — click a room to select it (dot highlight + its cropped minimap in the level's corner), arrows/WASD walk along its outgoing edges |
| `games/` | example PuzzleScript inputs: `sokoban_basic.txt` (2-level sokoban by David Skinner), `my_game.txt` (PuzzleScript's default editor game), `script_o_flick_o_ban.txt` (by csongorb) |
| `output/` | one folder per generated game (`sokoban_basic/`, `my_game/`, …), each with `<game name>.bitsy` (the Bitsy game data — upload this to Bitsy), `index.html` (play directly, e.g. on GitHub Pages) and `summary.json` (the room/state graph + a solution) |
| `test/` | test suite: `harness.js` (runs the real Bitsy engine headless against a build), `collision_test.js` + `gen_collision.py` (push-collision regression, fixture in `test/fixtures/collision/`), `load_engine.js` (shared engine loader), `build_smoke.js` (real-browser smoke page) |
| `research/` | vendored Bitsy v8.15 engine, trimmed to the one file the tools load (`bitsy/editor/script/generated/resources.js`) plus the readable engine source |
| `journals/` | the design journals (one per author — see README "Documentation") |
| `tools/cats.txt` | the cat names: one per line, shuffled per game and assigned to the cat in each room (one cat per room, on a wall tile) |

## Usage

```sh
python3 tools/generate.py games/sokoban_basic.txt   # → output/sokoban_basic/ (<game name>.bitsy + summary.json)
python3 tools/generate.py                           # built-in PuzzleScript tutorial level → output/builtin/
node tools/build_html.js [output/<game>]            # → output/<game>/index.html (default: sokoban_basic)
node test/harness.js                                # verify a build (PWB_OUT=output/my_game for another one)
python3 test/gen_collision.py && node test/collision_test.js   # collision regression
node test/build_smoke.js                            # rebuild test/browser_smoke.html
```

To play a generated game: open its `output/<game>/index.html` in a browser (arrow keys / WASD, `Ctrl+R` to restart), or upload `output/<game>/<game name>.bitsy` at <https://bitsy.org> → editor → ☰ → "import game data" → Load → ▶. The game data is a few MB because every crate combination gets its own rooms — upload the `.bitsy` file rather than pasting if the dialog is slow.

`tools/generate.py` parses standard PuzzleScript: `title`/`author`/`homepage` metadata, `OBJECTS` (colors + 5×5 art; missing art = solid square of the first color, like the real engine), `LEGEND`, `COLLISIONLAYERS`, the push rule `[ > Player | Crate ] -> [ > Player | > Crate ]`, `WINCONDITIONS` (`all Target on Crate`) and `LEVELS` (ASCII grids: `#` wall, `.` floor, `P` player, `*` crate, `O` target, `@` crate on target — still movable). Levels must fit in 16×16, Bitsy's room size.

### Cats

Every generated room gets a **content** by a weighted pick from `tools/dialogue.txt` — blocks separated by blank lines, each with a `# weight N` header (relative frequency) and a `# item X` header: `cat` (default) puts a standard Bitsy cat sprite on a wall tile — a different random wall position per room, chosen adjacent to floor reachable from the start, so you can always bump it; bumping plays the standard Bitsy meow (its own `BLIP 2`, separate from the crate-push blip) and shows the block's text. `teapot` places the original Bitsy teapot as an item on a safe reachable floor tile (a tile with no exit/ending on it, so stepping there just picks it up and shows the block's text — in STAND and win rooms every reachable tile carries an exit, so teapots only appear in normal FREE rooms). `none` leaves the room empty. Placeholders in the text: `<name>` (the cat's name), `<other-cat>` (another cat that really exists in the game), `<title>`, `<author>`. Cat names come from `tools/cats.txt`, one per line, shuffled randomly per game but still all unique. Cats and teapots each get a **random color** from ~56 extra random palette entries, so they visibly flicker as you move between rooms.

### External texts

All in-game texts are external templates in `tools/`, so they can be edited without touching the generator:

| file | used for | placeholders |
|---|---|---|
| `tools/start.txt` | the start screen | `<title>`, `<author>`, `<rooms>`, `<cats>`, `<teapots>` |
| `tools/end.txt` | the win screen | `<title>`, `<author>`, `<rooms>`, `<cats>`, `<teapots>` |
| `tools/dialogue.txt` | per-room content + dialog (weighted blocks, `# item cat` / `teapot` / `none`) | `<name>`, `<other-cat>`, `<title>`, `<author>` |
| `tools/cats.txt` | cat names, one per line | — |

`<rooms>`, `<cats>`, `<teapots>` are the counts of rooms, cat-rooms and teapot-rooms in the generated game.

### Colors, figures, sound

- **Colors:** the PuzzleScript palette (mastersystem) maps 1:1 onto the Bitsy palette; palette[0] is the PS background color and the screen background. The margin around the level inside each 16×16 room is a solid black void tile, distinct from walls. Walls are exact two-tone PS art: Bitsy tiles render `1`-pixels in `COL` and `0`-pixels in `BGC`, so a 2-color PS object (brown/darkbrown wall) is reproduced precisely.
- **Figures:** PS 5×5 pixel art is scaled to 8×8 (nearest neighbor). Targets are rings with transparent background (`BGC *`), so no colored plate shows behind them. Crates are hollow (PS crate outline, `BGC *`); the floor is a flat background color, so a crate looks pixel-identical whether it is a sprite in a FREE room or a walkable tile in a STAND room (see below). A crate on a target is two-tone: crate-colored outline over a solid target-colored middle (`BGC`), the same COL/BGC trick as the wall.
- **Sound:** the PS `Crate move` sfx becomes a Bitsy `BLIP` on an invisible item placed on every walkable crate tile of every STAND room. Stepping onto the crate tile (the push) picks the item up — Bitsy plays the blip *and* still fires the exit, so the sound coincides exactly with the push. Bumping into a crate is silent. Caveat: a picked-up item stays gone for that room instance, so re-pushing from the same STAND room is silent a second time.

## How the push is faked — the core idea

Bitsy has no objects and no scripting. The only thing it can observe is **which tile a move ended on** — and even a *blocked* move (into a wall or a crate) ends on the tile you are standing on. So Bitsy can never ask "did the player press *toward* the crate?" It can only ask "did the move end on tile X?".

That is the whole insight the project is built on: **make "standing next to the crate" and "pushing the crate" end on two different tiles.** The generator does it with lookalike rooms.

Take one crate and no target — just a corridor:

```
#####
#...#
#P*.#
#...#
#####
```

A **state** `S` is simply where the crate is. For each state the generator emits:

- a **FREE(S)** room — the normal picture: the crate is a solid sprite, you can walk around it, bump into it, walk past it. Nothing ever moves.
- a **STAND(S,T)** room for each tile `T` next to the crate — the *identical picture*, except the crate's cell is now a walkable tile.

Now the push, keypress by keypress:

```
FREE(S):   [ T | C ]      C = crate sprite. You step onto T: harmless, you are
                          just "standing next to the crate" now
                          |
                          v   (rooms look identical, so you don't notice)
STAND(S,T): [ T | C ]     same picture, but C is a walkable tile.
                          You press toward C and step ONTO C's tile:
                          that IS the push
                          |
                          v
FREE(S'):  [ . | T ]      you land on C's old tile; in this room the crate
                          sprite is one tile further — the crate moved
```

Walking away instead? In STAND(S,T) any other direction just takes you back to FREE(S) — nothing moved. Pressing into a wall? A blocked move that ends on a tile with no special meaning — nothing happens. So all the normal sokoban behaviour — walk by a crate, stand next to it, leave again — is free, and only one specific keypress sequence moves the crate.

And when two crates touch the same tile `T` (the `xxpcx`/`xxcxx` case), each crate cell in STAND(S,T) is its own tile, so the direction you press picks which crate moves (regression-tested in `test/collision_test.js`).

Room count: per state, 1 FREE room + 1 STAND room per push-from tile. The generator enumerates every reachable crate position, so rooms add up fast — the 2-level example game has 5176 of them before pruning. Since crates are solid sprites in FREE rooms, they can wall off a floor tile, so an exit on that tile could never fire and whole pockets of rooms could be unreachable in Bitsy even though PuzzleScript can reach the state. After planning, the generator therefore runs an engine-accurate BFS over (room, tile) states and prunes everything unreachable — dead rooms AND dead exits — so the emitted graph (and the maps/sketch built from it) contains only what can actually be played; the example game ends up with 4902 rooms. `output/<game>/summary.json` lists them all. (Winning is a separate, tiny matter: a room where every crate is on its target just shows the win screen on the next keypress — see "Winning and level flow" below.)

### Why the floor is flat and crates are hollow

In FREE rooms a crate is a sprite drawn over the floor tile; in STAND rooms the pushable crate must be a walkable *tile*, and a tile replaces the floor cell (Bitsy rooms have a single tile layer). A hollow crate tile showed the flat room background through its middle while the sprite showed the floor tile — standing next to a crate made it visibly change sprite. The fix: flat floor + identical hollow art with transparent background (`BGC *`) on both the crate tile and the crate sprite, so both room kinds render the crate pixel-identically. The harness asserts art+col+bgc equality between crate tile and crate sprite.

### Winning and level flow

A win state's FREE room has no push behaviour left; on the last level the tiles you can arrive on (plus their neighbors) carry an ending (`END`), so the win screen appears on the next keypress — like `all Target on Crate`. On non-final levels the win room's floor tiles link to the next level's start room, so winning level N drops you into level N+1. Winning the last level shows the win screen and returns to the title.


## Adding another game

Drop any sokoban-style PuzzleScript file into `games/` and run `python3 tools/generate.py games/yourfile.txt` — any number of levels works (win rooms of level N link to level N+1's start room automatically; the last level gets the win ending). `output/yourfile/` then holds the playable results.

## Tests (all passing)

`node test/harness.js` loads a build into the actual Bitsy v8.15 engine (headless, DOM stubbed) and checks, for the sokoban build, 84 199 assertions with 0 failures: the parsed world matches the generator room-by-room (tilemaps, exits, endings, walls, palette, sprite positions, item counts); crate tiles render identically to crate sprites (art+col+bgc) and target/crate backgrounds are transparent; crate sprites carry no blip while the invisible push-sound item exists with `BLIP 1`; a scripted playthrough of all levels' solutions step by step (including level links and the final win ending); the win → restart → title cycle; 300 random keypresses with invariants; and a serialize→parse→reload round-trip solved again. `PWB_OUT=output/my_game node test/harness.js` does the same for the my_game build (59 687 checks; script_o_flick_o_ban: 2 141).

`test/collision_test.js` (16 checks, fixture regenerated by `python3 test/gen_collision.py` into `test/fixtures/collision/`) covers the case where two crates share one push-from tile: pushing right moves only the right crate, pushing down only the bottom one, and blocked moves never push.

A real-browser smoke test (`test/browser_smoke.html`, served over localhost) booted the exported game, dismissed the title, verified walk-by/stand-next-to-crate without pushing, and played the solutions to the win ending via synthetic key events — zero JS errors.
