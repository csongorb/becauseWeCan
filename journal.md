# journal.md — the story of puzzleBitsy

A retelling of how this project evolved, iteration by iteration: what the
challenge was, what I built, what broke, and what I learned. Written after the
fact, from the commit history of our conversation.

---

## Iteration 1 — "recreate PuzzleScript's first tutorial level in Bitsy"

**The challenge.** Take the level that the PuzzleScript editor greets every
new user with (the default "My Game" sokoban: one player, one crate, one
target, plus a crate already sitting on a target) and make it playable in
Bitsy — as an uploadable Bitsy game-data script, tested, and ready for more
levels later. The hint was explicit: *fake the crate push with interconnected
Bitsy rooms*.

**What I did first.** Before writing any generator I read the actual Bitsy
engine source (vendored in `research/bitsy`) instead of guessing. That paid
off immediately: I learned the exact text format (`ROOM`/`TIL`/`SPR`/`DLG`/
`PAL` blocks, `! ROOM_FORMAT 1` comma-separated tilemaps), and — crucially —
the exact semantics of **exits**: an exit fires when a keypress *ends* on the
exit tile, and a **blocked** move (walking into a wall or a sprite) still
"ends" on your current tile, so it fires that tile's exit too. That one fact
is the engine quirk the whole fake is built on.

**First design.** One room per crate-position *combination*, with an exit on
the tile behind each crate. Almost worked — and that was the problem the next
iteration was about.

**Lesson learned.** Bitsy's model is "rooms + teleports", not "objects".
Anything that looks like object interaction has to be re-expressed as "which
room am I in, and where does this tile teleport me".

---

## Iteration 2 — "the main pushing does not work… several rooms per crate position"

**The challenge.** The naive version pushed crates when you merely *walked
past* them or stood next to them and looked away. The requirement: walk by a
crate ✓, step next to a crate ✓, walk away again ✓ — push **only** when
walking into the crate, from the correct side.

**What broke and why.** With an exit on the tile *behind* the crate, pressing
toward the crate is a blocked move that ends on *your* tile — and if your
tile or the crate's tile carries an exit, you get teleported anyway. So
"standing next to a crate" and "pushing it" were indistinguishable.

**The fix — the FREE/STAND two-room trick.** Split every sokoban state `S`
(the exact set of crate positions) into:

- `FREE(S)` — one room where you roam freely; crates are solid sprites. Every
  tile `T` from which a push is possible carries an exit → `STAND(S,T)`.
- `STAND(S,T)` — one room per push-from tile `T`. The rooms look identical,
  so stepping onto `T` is seamless: it only means "I'm now standing next to a
  crate". Inside the STAND room, each adjacent pushable crate is a
  **walkable crate tile with its own exit**: stepping onto it is the push.

Now "standing next to a crate" (you're in the STAND room, nothing moved) and
"pushing" (you step onto the crate tile, its exit fires, you land in the new
state's room at the crate's old tile while the crate advanced one tile) are
physically different keypresses. Walking away just exits back to `FREE(S)`.

**Lesson learned.** Bitsy exits fire on the tile where the move *ends*, even
when blocked. That's both the bug source and the solution: you can't detect
"pressed toward a crate", but you *can* detect "ended up on tile X", so make
the push a two-step: first step onto the push-from tile, then step onto the
crate tile.

---

## Iteration 3 — "@ is a crate ON a target, not a block"

**The challenge.** I had treated `@` (crate on target) as a static block. It
isn't — it's a movable crate that happens to start on a target, and pushing it
*off* the target must un-win the level until it's pushed back. That explodes
the number of position combinations (every target-covered crate can be on or
off).

**What I did.** Reworked the generator around the real sokoban **state
graph**: states = frozensets of crate positions, edges = legal pushes, win
states = all targets covered. `@` just contributes a crate + a target at the
same cell. The room planner then emits FREE/STAND rooms per reachable state —
595 states for the tutorial level, 3453 rooms. Also made the generator
level-list-driven so more levels slot in (win rooms link to the next level's
start room; the last level gets the win ending).

**Lesson learned.** Don't model *symbols*, model *states*. Once the generator
thinks in crate-position sets, `@` costs nothing extra — it's just a state
that happens to be a win state until the crate moves.

---

## Iteration 4 — the `xxpcx` / `xxcxx` collision

**The challenge.** A tiny but nasty bug: with

```
xxxxx
xxpcx
xxcxx
xxxxx
```

pushing **right** also pushed the *bottom* crate further down (and similar
positions). "At least it also happens on several positions."

**Why it happened.** One exit per tile cannot encode direction. When two
crates share the same push-from tile `T`, pressing right and pressing down are
both blocked moves ending on `T` — the same exit fires, and it can only lead
to one destination, so one of the two presses pushes the wrong crate.

**The fix.** This is exactly what the STAND rooms are for: in `STAND(S,T)`,
each adjacent crate becomes its own walkable tile with its own exit. Pressing
right steps onto the *right* crate's tile → its exit; pressing down steps
onto the *bottom* crate's tile → its exit. Direction selects the crate.
I added `test/gen_collision.py` + `test/collision_test.js` to lock this in
(16 checks: push right moves only the right crate, push down only the bottom
one, blocked moves never push).

**Lesson learned.** When several interactions share one tile, give each
interaction its own *tile* (not its own exit on a shared tile). Tile-space is
the only "register" Bitsy gives you.

---

## Iteration 5 — "work with a normal PuzzleScript file"

**The challenge.** Stop hand-writing levels: parse a real `.txt` PuzzleScript
game (`input.txt` = sokoban_basic, "Simple Block Pushing Game" by David
Skinner, 2 levels) and recreate it as close as possible — title, author, **all
levels**, the PS start and win screens — but starting with our own intro
text: *"Because we can. / Puzzle Script Sokoban recreated in Bitsy."* Plus:
colors, figures, sound if possible.

**What I did.**

- Wrote a real PS parser: metadata, `OBJECTS` (colors + 5×5 art), `LEGEND`,
  `COLLISIONLAYERS`, `RULES` (extracting the push rule to learn which object
  is the player and which the crate), `WINCONDITIONS` (`all Target on Crate`),
  `LEVELS` (split on blank lines; must fit 16×16).
- Recreated the presentation: multi-line Bitsy title = intro text + PS title
  screen (title / "by author" / homepage / "start game"); last level's win
  shows a PS-style win dialog and returns to the title.
- **Colors:** PS mastersystem palette → Bitsy `PAL`; palette[0] = PS
  background color = screen background.
- **Figures:** PS 5×5 art → 8×8 by nearest-neighbor scaling; each drawing is
  single-color in Bitsy, so each object uses its majority color. Walls, floor,
  targets become tiles; player and crates become sprites.
- **Sound:** the PS `Crate move` sfx became a Bitsy `BLIP` on crate sprites.
  Limitation: Bitsy plays a sprite's blip when you *bump* it, and exits have
  no sound hook, so the blip sounds on unpushable bumps and the push itself is
  silent. Documented rather than faked.

**Scale consequence.** The state graph of 2 real levels → 5176 rooms, ~5.5 MB
of game data. Totally fine for Bitsy's import (upload the file, don't paste).

**Testing at this scale.** I built a headless harness (`test/load_engine.js`)
that loads the *actual vendored Bitsy v8.15 engine* in Node (DOM/Audio stubbed)
and drives it with synthetic key events: world-vs-generator diff, full
scripted playthrough of every level's solution step by step, win→restart
cycle, 300-key random walk with invariants, and a serialize→parse→reload
round-trip — 241 087 checks. Plus a real-browser smoke page that boots the
exported HTML and plays the solution with dispatched key events (room 0 → 181
→ win ending, zero JS errors).

**A bug in my own test rig.** The round-trip test failed with 52 phantom
failures — but only after the random-walk test. Turned out my stub
AudioContext had no running clock, so once any blip played,
`isBlipPlaying()` stayed true forever, and the engine ignores all dialog input
while a blip "plays" — the title screen could never be dismissed. Fixed by
forcing the flag off in the harness's `step()`. The game was fine; the
simulator was lying.

**Lesson learned.** When a test fails only in combination, suspect shared
mutable state in the *harness*, not the artifact. And: Bitsy's dialog input
is gated on `isBlipPlaying()` — trivia that only matters if you simulate
without a real audio clock.

---

## Iteration 6 — "crates look wrong when I stand next to them (light green middle)"

**The challenge.** When standing beside a crate (left/right) or above/below
it, the crate was displayed with a *different* sprite — one with a light green
middle.

**Why it happened.** In FREE rooms a crate is a **sprite** drawn over the
floor tile, so its hollow middle showed the (speckled) floor. In STAND rooms
the pushable crates must be **walkable tiles** (so their exits can fire), and
a tile *replaces* the floor cell — its transparent middle showed the flat
room background (light green). Same crate, two room kinds, two different
pixels. Bitsy rooms have a single tile layer and every drawing is one color,
so "outline crate over floor" is not expressible as a tile.

**The fix.** Make crates **solid blocks**: the crate tile and the crate
sprite now share the exact same solid 8×8 art and color (and crate-on-target
likewise, in a crate+target blend). Both room kinds are now pixel-identical.
The harness permanently asserts this (crate tile art+col == crate sprite
art+col), so it can't regress silently.

**Lesson learned.** In Bitsy, anything that must work as a *tile* (walkable,
exit-bearing) and also appear as a *sprite* must use art that looks the same
on a flat background and on top of another tile. Solid fills are the safe
choice; hollow art is a trap.

---

## Where it stands

- `python3 generate.py <any sokoban-ish PS file>` → a Bitsy game that plays
  it: title/author/intro/win screens from the file, all levels, PS colors and
  figures, bump sound, `@` crates fully movable, correct directional pushes
  even when crates share a tile, walk-past/stand-next-to crates without
  pushing.
- Verified: 241 087 headless engine checks + 16 collision checks + a real
  browser smoke run, all green.
- Known Bitsy limitations (documented, not hidden): push sound can't play on
  the teleport itself; multi-color PS art is flattened to one color per
  drawing; levels must fit 16×16.

## If I were to continue

- More PS features: multiple crates/players are already generic in the
  parser; other win conditions and rules would need a small rule interpreter
  instead of the sokoban-specific state graph.
- Room-count reduction: merge STAND rooms that have identical exits, or
  drop unreachable states per level (already done — only reachable states
  get rooms).
- A tiny in-game legend/help room, since Bitsy games usually have one.
