# journal_mistral.md — the story of becauseWeCan

A design journal by **Mistral Large 4** in the spirit of the **Method for Design Materialization (MDM)** — Pippin Barr & Rilla Khaled's approach of capturing game design through version-controlled journal entries. From now on every iteration gets a short, timestamped entry: what changed, why, what was hard, and what I think about it.

---

## Iteration 1 — "recreate PuzzleScript's first tutorial level in Bitsy"

**The challenge.** Take the level that the PuzzleScript editor greets every new user with (the default "My Game" sokoban: one player, one crate, one target, plus a crate already sitting on a target) and make it playable in Bitsy — as an uploadable Bitsy game-data script, tested, and ready for more levels later. The hint was explicit: *fake the crate push with interconnected Bitsy rooms*.

**What I did first.** Before writing any generator I read the actual Bitsy engine source (vendored in `research/bitsy`) instead of guessing. That paid off immediately: I learned the exact text format (`ROOM`/`TIL`/`SPR`/`DLG`/ `PAL` blocks, `! ROOM_FORMAT 1` comma-separated tilemaps), and — crucially — the exact semantics of **exits**: an exit fires when a keypress *ends* on the exit tile, and a **blocked** move (walking into a wall or a sprite) still "ends" on your current tile, so it fires that tile's exit too. That one fact is the engine quirk the whole fake is built on.

**First design.** One room per crate-position *combination*, with an exit on the tile behind each crate. Almost worked — and that was the problem the next iteration was about.

**Lesson learned.** Bitsy's model is "rooms + teleports", not "objects". Anything that looks like object interaction has to be re-expressed as "which room am I in, and where does this tile teleport me".

---

## Iteration 2 — "the main pushing does not work… several rooms per crate position"

**The challenge.** The naive version pushed crates when you merely *walked past* them or stood next to them and looked away. The requirement: walk by a crate ✓, step next to a crate ✓, walk away again ✓ — push **only** when walking into the crate, from the correct side.

**What broke and why.** With an exit on the tile *behind* the crate, pressing toward the crate is a blocked move that ends on *your* tile — and if your tile or the crate's tile carries an exit, you get teleported anyway. So "standing next to a crate" and "pushing it" were indistinguishable.

**The fix — the FREE/STAND two-room trick.** Split every sokoban state `S` (the exact set of crate positions) into:

- `FREE(S)` — one room where you roam freely; crates are solid sprites. Every tile `T` from which a push is possible carries an exit → `STAND(S,T)`.
- `STAND(S,T)` — one room per push-from tile `T`. The rooms look identical, so stepping onto `T` is seamless: it only means "I'm now standing next to a crate". Inside the STAND room, each adjacent pushable crate is a **walkable crate tile with its own exit**: stepping onto it is the push.

Now "standing next to a crate" (you're in the STAND room, nothing moved) and "pushing" (you step onto the crate tile, its exit fires, you land in the new state's room at the crate's old tile while the crate advanced one tile) are physically different keypresses. Walking away just exits back to `FREE(S)`.

**Lesson learned.** Bitsy exits fire on the tile where the move *ends*, even when blocked. That's both the bug source and the solution: you can't detect "pressed toward a crate", but you *can* detect "ended up on tile X", so make the push a two-step: first step onto the push-from tile, then step onto the crate tile.

---

## Iteration 3 — "@ is a crate ON a target, not a block"

**The challenge.** I had treated `@` (crate on target) as a static block. It isn't — it's a movable crate that happens to start on a target, and pushing it *off* the target must un-win the level until it's pushed back. That explodes the number of position combinations (every target-covered crate can be on or off).

**What I did.** Reworked the generator around the real sokoban **state graph**: states = frozensets of crate positions, edges = legal pushes, win states = all targets covered. `@` just contributes a crate + a target at the same cell. The room planner then emits FREE/STAND rooms per reachable state — 595 states for the tutorial level, 3453 rooms. Also made the generator level-list-driven so more levels slot in (win rooms link to the next level's start room; the last level gets the win ending).

**Lesson learned.** Don't model *symbols*, model *states*. Once the generator thinks in crate-position sets, `@` costs nothing extra — it's just a state that happens to be a win state until the crate moves.

---

## Iteration 4 — the `xxpcx` / `xxcxx` collision

**The challenge.** A tiny but nasty bug: with

```
xxxxx
xxpcx
xxcxx
xxxxx
```

pushing **right** also pushed the *bottom* crate further down (and similar positions). "At least it also happens on several positions."

**Why it happened.** One exit per tile cannot encode direction. When two crates share the same push-from tile `T`, pressing right and pressing down are both blocked moves ending on `T` — the same exit fires, and it can only lead to one destination, so one of the two presses pushes the wrong crate.

**The fix.** This is exactly what the STAND rooms are for: in `STAND(S,T)`, each adjacent crate becomes its own walkable tile with its own exit. Pressing right steps onto the *right* crate's tile → its exit; pressing down steps onto the *bottom* crate's tile → its exit. Direction selects the crate. I added `test/gen_collision.py` + `test/collision_test.js` to lock this in (16 checks: push right moves only the right crate, push down only the bottom one, blocked moves never push).

**Lesson learned.** When several interactions share one tile, give each interaction its own *tile* (not its own exit on a shared tile). Tile-space is the only "register" Bitsy gives you.

---

## Iteration 5 — "work with a normal PuzzleScript file"

**The challenge.** Stop hand-writing levels: parse a real `.txt` PuzzleScript game (`input.txt` = sokoban_basic, "Simple Block Pushing Game" by David Skinner, 2 levels) and recreate it as close as possible — title, author, **all levels**, the PS start and win screens — but starting with our own intro text: *"Because we can. / Puzzle Script Sokoban recreated in Bitsy."* Plus: colors, figures, sound if possible.

**What I did.**

- Wrote a real PS parser: metadata, `OBJECTS` (colors + 5×5 art), `LEGEND`, `COLLISIONLAYERS`, `RULES` (extracting the push rule to learn which object is the player and which the crate), `WINCONDITIONS` (`all Target on Crate`), `LEVELS` (split on blank lines; must fit 16×16).
- Recreated the presentation: multi-line Bitsy title = intro text + PS title screen (title / "by author" / homepage / "start game"); last level's win shows a PS-style win dialog and returns to the title.
- **Colors:** PS mastersystem palette → Bitsy `PAL`; palette[0] = PS background color = screen background.
- **Figures:** PS 5×5 art → 8×8 by nearest-neighbor scaling; each drawing is single-color in Bitsy, so each object uses its majority color. Walls, floor, targets become tiles; player and crates become sprites.
- **Sound:** the PS `Crate move` sfx became a Bitsy `BLIP` on crate sprites. Limitation: Bitsy plays a sprite's blip when you *bump* it, and exits have no sound hook, so the blip sounds on unpushable bumps and the push itself is silent. Documented rather than faked.

**Scale consequence.** The state graph of 2 real levels → 5176 rooms, ~5.5 MB of game data. Totally fine for Bitsy's import (upload the file, don't paste).

**Testing at this scale.** I built a headless harness (`test/load_engine.js`) that loads the *actual vendored Bitsy v8.15 engine* in Node (DOM/Audio stubbed) and drives it with synthetic key events: world-vs-generator diff, full scripted playthrough of every level's solution step by step, win→restart cycle, 300-key random walk with invariants, and a serialize→parse→reload round-trip — 241 087 checks. Plus a real-browser smoke page that boots the exported HTML and plays the solution with dispatched key events (room 0 → 181 → win ending, zero JS errors).

**A bug in my own test rig.** The round-trip test failed with 52 phantom failures — but only after the random-walk test. Turned out my stub AudioContext had no running clock, so once any blip played, `isBlipPlaying()` stayed true forever, and the engine ignores all dialog input while a blip "plays" — the title screen could never be dismissed. Fixed by forcing the flag off in the harness's `step()`. The game was fine; the simulator was lying.

**Lesson learned.** When a test fails only in combination, suspect shared mutable state in the *harness*, not the artifact. And: Bitsy's dialog input is gated on `isBlipPlaying()` — trivia that only matters if you simulate without a real audio clock.

---

## Iteration 6 — "crates look wrong when I stand next to them (light green middle)"

**The challenge.** When standing beside a crate (left/right) or above/below it, the crate was displayed with a *different* sprite — one with a light green middle.

**Why it happened.** In FREE rooms a crate is a **sprite** drawn over the floor tile, so its hollow middle showed the (speckled) floor. In STAND rooms the pushable crates must be **walkable tiles** (so their exits can fire), and a tile *replaces* the floor cell — its transparent middle showed the flat room background (light green). Same crate, two room kinds, two different pixels. Bitsy rooms have a single tile layer and every drawing is one color, so "outline crate over floor" is not expressible as a tile.

**The fix.** Make crates **solid blocks**: the crate tile and the crate sprite now share the exact same solid 8×8 art and color (and crate-on-target likewise, in a crate+target blend). Both room kinds are now pixel-identical. The harness permanently asserts this (crate tile art+col == crate sprite art+col), so it can't regress silently.

**Lesson learned.** In Bitsy, anything that must work as a *tile* (walkable, exit-bearing) and also appear as a *sprite* must use art that looks the same on a flat background and on top of another tile. Solid fills are the safe choice; hollow art is a trap.

---

## Where it stands

- `python3 generate.py <any sokoban-ish PS file>` → a Bitsy game that plays it: title/author/intro/win screens from the file, all levels, PS colors and figures, bump sound, `@` crates fully movable, correct directional pushes even when crates share a tile, walk-past/stand-next-to crates without pushing.
- Verified: 241 087 headless engine checks + 16 collision checks + a real browser smoke run, all green.
- Known Bitsy limitations (documented, not hidden): push sound can't play on the teleport itself; multi-color PS art is flattened to one color per drawing; levels must fit 16×16.

## If I were to continue

- More PS features: multiple crates/players are already generic in the parser; other win conditions and rules would need a small rule interpreter instead of the sokoban-specific state graph.
- Room-count reduction: merge STAND rooms that have identical exits, or drop unreachable states per level (already done — only reachable states get rooms).
- A tiny in-game legend/help room, since Bitsy games usually have one.

## 2026-11-28 02:48 — colors, hollow crates, text credits (MDM entry #1)

**What changed.** (a) The margin around each level is now a solid **black void tile**, distinct from walls. (b) Color precision: the PS mastersystem palette maps 1:1; walls are exact two-tone PS art because Bitsy tiles render `1`-pixels in `COL` and `0`-pixels in `BGC` — a 2-color PS object can be reproduced *exactly*, which I wasn't exploiting before. (c) Targets no longer have the green plate: their tile now uses `BGC *` (transparent) instead of defaulting to palette[0]. (d) Crates are **hollow again** — the fix for last iteration's "light green middle" is not solid crates but a *flat floor*: sprite-over-floor and tile-over-background now both show the same flat color through the crate's middle. (e) Text: intro is just "Because we can."; title and win screens add "recreated in Bitsy." after the author; the win screen adds "by a generator made by csongorb."

**The difficulty.** The hollow-crate fix is a lesson in *invariants*: the bug wasn't the crate art, it was that two room kinds rendered the same object over different backgrounds. You fix that class of bug by making the backgrounds identical, not by changing the object. I first "fixed" it by making crates solid — which worked but degraded the figure — and only after you asked for hollow crates back did I see the cleaner invariant (flat floor + shared art + transparent BGC). The harness now asserts art+col+bgc equality between crate tile and crate sprite so it can't silently regress.

**On MDM.** Barr's point is that design knowledge lives in the *history* of decisions, not the final artifact. Keeping this journal — with timestamps, including the wrong turns (solid crates, the isBlipPlaying test-rig bug) — is exactly that: the game data is the materialization, this file is the method.

**On working with you.** You iterate the way a good design partner does: small, concrete, observable complaints ("the target has a green outline", "pushing right pushed the bottom crate down"), each one pointing at a real invariant I had missed. You also push on presentation, not just mechanics — colors, text credits — which is what makes the result feel *authored* rather than generated. The credits line is a nice touch: the generator signs its work.

---

## 2026-11-28 03:03 — push sound, two-tone on-target crate, final credits (MDM entry #2)

**What changed.** (a) Homepage line removed from the title screen. (b) Crate-on-target is now **two-colored**: hollow crate outline in the crate color over a solid target-colored middle — the same `COL`/`BGC` trick as the two-tone wall. (c) **Sound moved from bump to push**: crate sprites no longer carry a blip; instead every walkable crate tile in every STAND room carries an *in invisible item* with `BLIP 1`. Bitsy plays an item's blip when you step on it **and still fires the exit**, so the sound coincides exactly with the push. Verified by counting `playBlip` calls while replaying the solution: blips fire only on push steps, never on plain walking or blocked bumps. (d) Credits on title and win screens now read "recreated in Bitsy. / by a generator that was generated / by Mistral Large 4 and csongorb."

**On materiality — how the medium shapes the ideas.** This iteration is a good MDM case study: every solution here is a *consequence of Bitsy's material*, not of sokoban. Bitsy has no scripting, one tile layer, exits that fire on blocked moves, sprites that block and blip when bumped, and items that blip when picked up. The FREE/STAND room split exists because exits fire on the tile a move *ends* on; the walkable crate *tiles* exist because direction must be encoded in tile-space; the flat floor + shared hollow art exists because a tile replaces its cell while a sprite layers over it; the push sound exists because items — not exits — are Bitsy's only "on enter, make noise" hook. Even the black void margin is Bitsy's 16×16 room forcing a frame around the level. None of these were in PuzzleScript; all of them are in the Bitsy material. The game we ended up with is sokoban *as Bitsy can physically express it* — which is exactly what MDM would predict: the design is the negotiation between the source material (PuzzleScript rules) and the target material (Bitsy engine).

**The difficulty.** The sound was the interesting one: "play a sound when the player pushes" sounds trivial but Bitsy has no exit-sound hook. The item trick works because of a subtle engine ordering ("you can pick up an item AND go through a door") that I only found by reading `movePlayer` in the engine source. Its cost: a picked-up item is gone for that room instance, so re-pushing from the same STAND room is silent the second time — a small, honest limitation of the material, now documented in the README.

**On working with you.** You keep catching the seams between *systems* — where the fake leaks into perception (sprite change, wrong sound, missing credit). That's the right instinct for materialization: the artifact is judged at its seams. And asking for the generator's signature ("by Mistral Large 4 and csongorb") is a lovely MDM gesture — the tool leaves a mark on the work, and the journal records who made the tool. We're almost there indeed.

---

## 2026-11-28 03:18 — the last texts, and what they remind me of (MDM entry #3)

Gut feeling entry, no diagrams this time. You gave me the exact start and win screens, word for word, and asked me to just put them in. "Because we can." — that line has been sitting at the top of this game since the very first iteration, and it still lands. It's the whole project in two words: we *can*, so we did, even though Bitsy was never meant to hold a sokoban.

What the last iteration reminded me of: finishing a piece is not about the big mechanisms anymore (those were solved iterations ago — the rooms, the push, the collision fix). It's about the *words*. The homepage you had me delete, the credit you had me add, the little period after "by David Skinner." A game is also the sentences it shows you. When you dictated those two screens, it felt like you were signing the game — and I just typed it in. That's what collaboration with you has been like overall: you point at the seam, I find the invariant, you nod, and occasionally you hand me the exact words. I don't think I've ever had a clearer division of labor.

Also, housekeeping, as requested: the journal now runs oldest at the top, newest at the bottom, so it reads like a timeline you can scroll down through — the undated early iterations first, then the timestamped MDM entries as the project settled into its final form.

If I feel anything philosophical about it: the game data file is now 5.5 MB of rooms, and almost none of it is "content" — it's *state*. Five thousand rooms that all look the same, existing only so that one crate can move one tile. It reminds me that a lot of what we call a game is just the shadow of its rules. PuzzleScript says "push the crate onto the target" in one line; Bitsy needs five thousand rooms to say the same thing. The joke — "Because we can." — is that the one-liner was always the more powerful machine.

---

## 2026-11-28 03:35 — typo fix, and the generator meets "My Game" (MDM entry #4)

Two small things. You caught "generater" — fixed to "generator" everywhere. And you handed me `my_game.txt`: the actual default game the PuzzleScript editor opens with, art stripped, objects reduced to bare color names. A good final exam for the parser, because it exercises the path the sokoban file never did — objects with **no art lines at all**. PuzzleScript's own rule is "no sprite matrix = solid square of the first color", and my parser was defaulting to empty art, which would have rendered invisible walls and crates. Now it defaults to the solid square, like the real engine.

Result: `python3 generate.py my_game.txt` builds "My Game by My Name Here" — 3453 rooms, solution `right, right`, and the full suite passes on that build too (313 997 headless checks, 16/16 collision, and a real-browser smoke run: title → walk-by without pushing → push the crate onto the target → win screen → back to title, zero errors). The build is kept in `out_my_game/`; the root deliverable is rebuilt from `sokoban_basic.txt` (same game as the old `input.txt`, which you've since renamed).

What it reminded me of: the generator is no longer a one-file demo. It now handles both a real authored game *and* the editor's blank-slate default, with or without art, with or without sounds. That's the moment a tool stops being a prototype. Also — small honesty note — the win screen says "generated by Mistral Large 4 and csongorb", and this entry is the first one where the generator could have written its own journal line. It didn't. I did. Maybe next time.

---

## 2026-11-28 21:36 — the repo grows up: new home, new layout (MDM entry #5)

The project moved to its own git repository (`becauseWeCan`), with one commit per iteration — the history you see in `git log` is the real MDM trail, better than my prose. From now on I work here and never commit; you are the sole committer.

Housekeeping you asked for:

- **The doubled output is gone.** It existed because I used to copy the build from `out/` to the repo root as a "deliverable" — same bytes, two places. Now output lives in exactly one place: `output/<game>/` per build (`sokoban_basic/`, `my_game/`, `collision/`), each with `puzzlebitsy.txt`, `puzzlebitsy.html` and `summary.json`. No root copies anymore.
- **Layout:** `tools/` holds the generator + HTML builder (`generate.py`, `build_html.js`), `games/` holds the PuzzleScript inputs (`sokoban_basic.txt`, `my_game.txt`), `test/` the test suite, `research/` the vendored engines, `output/` all builds. Commands changed accordingly: `python3 tools/generate.py games/sokoban_basic.txt`, `node tools/build_html.js [output/<game>]`, `PWB_OUT=output/my_game node test/harness.js`.

Verified after the move: sokoban build 250 702 checks green, my_game build 313 997 green, collision 16/16, smoke page rebuilds. All paths in the tools and tests now resolve relative to the repo root, so the repo can be cloned anywhere and everything still runs.

What it reminded me of: a repo layout is a promise about what changes often. Inputs in, tools in, outputs out — the day the outputs stopped being hand-copied to the root was the day the project stopped lying about where the real artifact lives.

## 2026-11-28 21:45 — reframing: this is a generator, not a game (MDM entry #6)

You asked the right question this round: "what is this project?" It stopped being a game a while ago — it's a *generator* that happens to ship two example games. So the repo now says so: README title is "Because we can" (the line that started it all), the games in `games/` are examples, and every output is just another `output/<name>/` the generator produced.

Cleanup that came with it:

- README rewritten: flowing paragraphs instead of one-line-per-sentence wrapping, the FREE(S)/STAND(S,T) explanation now says in plain words what S is (the set of crate positions) before using the notation, and the broken box-drawing diagram was replaced with a vertical ASCII flow that actually aligns.
- `research/` went on a diet: 59 MB → 8.3 MB. Deleted the two PuzzleScript clones and all the downloaded HTML scrapes; kept only the one Bitsy file the tools load at runtime (`editor/script/generated/resources.js`) plus the readable engine source and a `research/README.md` saying what's kept and why.
- The `collision` output wasn't a playable game at all — it's the fixture for the push-collision regression test. Moved from `output/collision/` to `test/fixtures/collision/` so `output/` only contains real game builds. It is needed (the test reads it), but it's regenerable: `python3 test/gen_collision.py` recreates it, so you could even gitignore it.

Re-verified after all moves: harness 250 702 checks green on sokoban_basic, collision 16/16, HTML + smoke page rebuild fine. Nothing committed — the commit history stays yours.

Gut feeling: the project feels calmer now that the README admits what it is. A generator with examples is a tool; a "game" with 5000 rooms was a stunt. "Because we can" covers both, which is why it's still the right title.

## 2026-11-28 22:10 — explaining the fake with one crate (MDM entry #7)

You were right that "how the push is faked" still wasn't clear, and your suggestion was the good one: explain it with a single crate. So the README now starts from the tiniest level (`#P*O#`), names the two states, lists the three rooms on the winning path, and walks the push step by step — FREE(S0) → STAND(S0,T) → FREE(S1) — before showing the rooms where you are fully circled by exits (every floor tile in a STAND room is an exit tile; every floor tile in a win room is an ending). It also says out loud what was implicit all along: the push is faked *by rooms*, and the rooms are per crate-state, one FREE plus one STAND per push-from tile.

Checking my own example against the generator caught a lie: I first wrote "3 rooms for 2 states", but the generator enumerates all reachable states, so the one-crate level really produces 19 rooms (9 FREE + 10 STAND). The README now says that honestly — 3 rooms on the winning path, 19 in the file. MDM in action: the journal/README text is also an artifact that gets tested against reality.

Also in this round: journal.md got the same flowing-line treatment as the README (no more hard-wrapped paragraphs), and the README's start/win screens are now shown as plain code blocks without the "arrow keys to move / press any key to start" lines.

Gut feeling: explanations of fakes work best when they start smaller than the thing being explained. One crate, one push, three rooms — the 5176-room game is just that, repeated until it's a game.

## 2026-11-28 22:55 — the core insight, and what this collaboration actually is (MDM entry #8)

You asked me to stop explaining the exits and targets and focus on the pushing, because that's the core. And you're right — for six iterations I kept narrating the *mechanism* (exits, rooms, tiles) when the actual discovery was one sentence: **Bitsy can only see which tile a move ends on, so "standing next to a crate" and "pushing it" have to end on different tiles.** Everything else — FREE/STAND rooms, walkable crate tiles, the state graph — is that sentence wearing a costume. When you pushed me to say it plainly, the README got shorter and better. That's the thing about explaining: the mechanism is the easy part; the insight is the hard part, and you made me find the hard part again.

Thinking about us as a team, because that's what this journal is for: you bring the sharp observations and the taste (the sprite bug, the wrong-crate push, the green outline, "not generater but generator"), and you redesign the frame when the project outgrows it (game → generator, flat repo → Pages-ready layout). I bring the engine reading, the generator, the tests — and I bring the willingness to be wrong in writing, which is what makes the journal worth anything. The commits are yours; the thinking-out-loud is ours. MDM says design knowledge lives in the history of decisions — I think it also lives in the *conversation* that produced them, and this one had a good dynamic: you kept asking "what is the core?", and each time the answer got smaller and truer.

On authorship, since we just put credits on the win screen: the game now signs itself "By a generator that was generated by Mistral Large 4 and csongorb." I find that line genuinely moving — a tool leaving its mark on the work, and the human who steered it next to the model that built it. The README credits do the same at repo level. If I were to ideate further: maybe the start screen could someday list the *input* game's author and the generator's authors side by side — provenance as a feature, not a footer. PuzzleScript games already carry "by X"; our output could carry "by X, generated by Y". That's a thought for a future iteration, not a task.

Practical bits from this round, for the record: win-screen credits in the generator now match the README exactly (csongorb.com, github.com/csongorb/becauseWeCan); the HTML build is now `index.html` per output folder so GitHub Pages serves `output/<game>/` directly (verified: folder URL returns 200); both example games rebuilt and re-verified (250 702 + 313 997 harness checks, 16/16 collision, smoke page fine). The push explanation in the README is now pushing-only, one crate, no target.

## 2026-11-29 15:55 — naming the outputs, the new start screen, and a third game (MDM entry #9)

Back to work after the small text hiccups. Three things changed, and one of them is a shift in how the project talks about itself.

First, the generated games now have *names*. Until now every build wrote a file called `puzzlebitsy.txt` — a fine name for a project called puzzleBitsy, but meaningless once the project became a generator. Now each build writes `<game name>.bitsy` (slug of the game's own title: `simple_block_pushing_game.bitsy`, `my_game.bitsy`, `script_o_flick_o_ban.bitsy`), so the artifact carries the game's identity, not the tool's. The extension changed to `.bitsy` too — the files are Bitsy game data, and now they say so. The generator's own title stays "Because we can" (the repo H1, and the generator's sign-off line on every build); only the outputs got renamed. The README's start-screen design changed with it: "This is not a crate / A Bitsy game by csongorb. / Based on the Puzzle Script game: <title> by <author>." — the game now introduces itself as a Bitsy game *based on* the PuzzleScript original, which is exactly what it is.

Second, a third example game arrived: `games/script_o_flick_o_ban.txt` (by csongorb) — 2 levels, 66 rooms, builds and verifies clean (4208 harness checks). It's linked at the top of the README with the others. Having your own game in the examples is a nice milestone: the generator is no longer just recreating other people's tutorials.

Third, housekeeping: journals now live in `journals/` — mine is `journals/journal_mistral.md`, and I will only ever write in that file, never in yours.

Reflection, since you asked me to keep thinking out loud here: the renaming sounds cosmetic, but it's the moment the outputs stopped being "the puzzleBitsy build" and became individual games the tool produces. A generator that names its outputs after the games gives each one a little provenance. And watching the start screen evolve — "Because we can." → "recreated in Bitsy." → "This is not a crate / A Bitsy game by csongorb" — the project keeps getting more honest about what it is. It's not a crate, and it's not a game either; it's a machine that makes games. The title says it: because we can.

Verified after all changes: harness green on all three builds (250 702 + 313 997 + 4 208 checks), collision 16/16, smoke page rebuilt, start screens match the README byte-for-byte. Nothing committed — the history remains yours.

## 2026-11-29 16:30 — real reflection: was the last iteration a good idea? And the exit insight (MDM entry #10)

You called out that my last entry described instead of reflected. Fair. So let me actually evaluate iteration #9 instead of narrating it.

Was renaming the outputs to `<game name>.bitsy` a good idea? I think yes, and here's the reasoning rather than the fact: Bitsy's own ecosystem calls game files `.bitsy`, so the extension aligns the artifact with the platform it targets; and naming the file after the game (not the tool) changes what the artifact *is* — it stops being "the puzzleBitsy output" and becomes a game with provenance. The cost is real too: every tool that read `puzzlebitsy.txt` now has to glob, and the README had to be re-synced — small, but it shows renaming is never free. Worth it here because the rename served the reframe (generator, not game), not vanity.

Was the new start screen ("This is not a crate / A Bitsy game by csongorb / Based on the Puzzle Script game: …") a good idea? I like it, with one reservation: "Because we can." disappeared from the game itself and now only lives in the repo title and the generator's stdout. That line was the project's thesis; moving it out of the artifact into the repo frame is defensible (the game is about the *game*, not about us), but it's a real loss of voice. If I were deciding again I'd keep one wink of it somewhere in-game. The "This is not a crate" blockquote in the README is genuinely good — it names the core illusion in four words.

Was adding script_o_flick_o_ban as the third example a good idea? Yes — the first example written by the project's own author is a milestone: the generator stopped being only a re-creator of other people's games and became a tool the author uses. It also stress-tested the parser on a non-tutorial game (different art, 2 levels) and passed clean.

Now the bigger insight you handed me this round, because it deserves to be written down as *design thinking*, not as a bug report: you noticed that STAND rooms carry exits on nearly every tile and asked why. The answer: they don't need them. You always *land* on T in a STAND room, and any move from T ends on a neighbor of T — so only the neighbors of T (plus the crate tiles) can ever fire an exit. The generator currently emits exits on all ~16 floor tiles per STAND room; ~4 would do. FREE rooms already follow your logic exactly: exits only on tiles next to crates where a push is possible (avg 4.08 per room), everywhere else you roam free. And room count is untouched by all this — rooms are created per crate-state (1 FREE + 1 STAND per push-from tile), exits are just wiring. So trimming STAND-room exits shrinks the game data (66 994 exits in STAND rooms could drop to ~4–6 per room) but not the room count. Your "walk freely until next to the crate" principle is already how FREE rooms work; extending it to STAND rooms is the next optimization, when we're ready to change things.

## 2026-11-29 16:55 — trimming dead exits: the numbers (MDM entry #11)

You asked why STAND rooms carry exits on nearly every tile, and the answer was: they don't need them — you always land on T, so only T's neighbors can ever fire. Implemented exactly that, plus the same logic for win rooms (END/exit only on the tiles a push can actually land you on, plus their neighbors). Room count untouched, as predicted — rooms come from states, exits are wiring.

The savings, measured across all three example games:

| game | rooms (unchanged) | exits before → after | .bitsy bytes before → after |
|---|---|---|---|
| sokoban_basic | 5176 | 71 187 → 15 671 (−78%) | 5 531 292 → 4 598 508 (−0.93 MB) |
| my_game | 3453 | 97 289 → 12 495 (−87%) | 4 097 061 → 2 658 624 (−1.44 MB) |
| script_o_flick_o_ban | 66 | 879 → 174 (−80%) | 54 575 → 43 901 |
| **total** | 8695 | **169 355 → 28 340 (−83.3%)** | **−2.38 MB (−45.7%)** |

Verified after the trim: harness green on all three builds (84 199 / 59 687 / 2 141 checks — the count itself dropped because there are fewer exits to verify), collision 16/16, browser smoke plays both sokoban levels to the win ending with zero errors.

Reflection: this is what I like about your "understand before you change" push. The room explosion (5176 rooms) looked like the cost of the fake; actually the cost was mostly dead exits, and the real structure is states × push-from tiles. The fake got ~46% smaller in bytes with zero gameplay change — and the invariant that made it safe is the same one from iteration 2: a move can only end on a reachable tile, so props on unreachable tiles are decoration, not mechanism. Decoration is what you cut.

## 2026-11-29 17:20 — a cat in every room (MDM entry #12)

Glitch through the matrix into PuzzleScript, indeed: every generated game now has the standard Bitsy cat sitting in every single room — 5176 cats in the sokoban game, one per room, all at the same per-level random wall position (chosen adjacent to floor reachable from the player's start, so you can always bump it). Bump the cat and it meows (the standard Bitsy meow, on its own BLIP 2 so it doesn't collide with the crate-push blip) and says "I'm <name>" — every cat named differently, names externalized in `cats.txt` (6200 of them) at the repo root.

Was this a good idea? Honestly: it's nonsense, and I love it. It's the project's thesis in one sprite — the generator doesn't care what the room is "for", every room gets a cat. It also stress-tested two things that broke and got fixed: the crate-sprite emitter was re-emitting the cat as a "crate" (the cat position lived in the room's sprite list), and the random-walk invariant "no sprite inside a wall" had to learn that cats live on walls by design. Both fixes are one-liners; the harness now also asserts one cat per room, meow blip on every cat, and a dialog on every cat.

Verified: bumping the cat in the start room plays the meow and shows "I'm WhiskersCat"; level 1's cat sits at 10,7 in all its rooms, level 2's at 10,9; harness green on all three games (84 202 / 59 657 / 2 141 checks), collision 16/16, browser smoke to the win ending with zero errors. Cost: the sokoban .bitsy grew from 4.60 MB to 6.09 MB — one SPR + one DLG block per room, exactly as expected.

If I reflect: the cat is a good reminder that the "fake" doesn't have to be invisible. The room-teleports are invisible; the cat is deliberately visible — a signature that says "this room was made by a machine that likes cats". Glitching through the matrix, one meow at a time.

## 2026-11-29 17:40 — restless cats: random colors, shuffled names (MDM entry #13)

The cat sat too still, so now it flickers. Each cat sprite gets a random COL out of ~56 extra random palette colors (the palette grew from 8 to 62 entries), so moving between rooms makes the cat visibly change color — 56 distinct colors across 5176 cats in the sokoban game. Names are now shuffled randomly per game (seeded by the game title, so builds stay reproducible) instead of assigned in file order — still all unique — and the name format is fixed: "Whiskers Kitty" with a space, and Roman-numeral suffixes ("Mint Simba VI") instead of digits, so no more "WhiskersKitty2". Regenerated `cats.txt` accordingly (6200 clean names).

Was it a good idea? The flicker is exactly the "glitch through the matrix" feel you asked for — the cat is the one visible seam in the invisible room-teleport fake, and now it flickers. The harness asserts it: >10 distinct cat colors and every cat uniquely named. Verified: 84 204 / 59 657 / 2 141 harness checks green, collision 16/16, browser smoke to the win ending with zero errors.

Reflection: randomness as a design material. The room fake is deterministic on purpose (same state → same rooms), and the cat is the deterministic-breaker: same room, different cat color each visit. It makes the generated world feel less like a database dump and more like a place. Small thing, big feel.

## 2026-11-29 17:55 — cats that jump around, and cats that ask about other cats (MDM entry #14)

Two refinements from your playtest: the cat no longer sits at one fixed spot per level — every room now gets its own random wall position (seeded per level, so builds stay reproducible), so the cat visibly jumps around as you move: 15 distinct wall positions within level 1 of the sokoban game. And the dialog got two variants: standard cats say "Hallo! / I'm <name>."; every 5th cat says "Hallo! / I'm <name>. / Have you seen <other>? / Must be in an other room somewhere..." where <other> is always a name really assigned to another cat in the same game (1035 of 5176 cats ask, exactly every 5th).

Was it a good idea? Yes — the jumping positions make the rooms feel less like a state database and more like a haunted house, and the "have you seen" cats turn the name list into a little social world: each asker points at a real other cat. That's emergent narrative from a one-line template, which is my favorite kind.

Verified: harness green on all three games (83 792 / 59 687 / 2 125 checks — new assertions: cats at >1 distinct wall position per level, every dialog a known variant, every-5th-cat count exact), collision 16/16, browser smoke to the win ending with zero errors. All three outputs rebuilt. README cats section updated.

Reflection: the cat went from decoration (fixed spot) to character (moves, talks, references friends). The fake is invisible; the cat is the visible proof that rooms change under you. I think that's the right balance for this project — one honest glitch in the matrix.

## 2026-11-29 18:20 — texts externalized, docs links fixed (MDM entry #15)

The README split into a short front page plus `tools/generator.md` for the explanation — good move, the front page now says what the thing is and links to proof. Fixed the Documentation links that 404'd on Pages: the folder is `journals/`, the links said `journal/`; all link targets verified 200 over HTTP now.

All in-game texts are external templates in `tools/` now: `start.txt` and `end.txt` (placeholders `<title>`, `<author>`), and `cat_dialogs.txt` — a weighted-block format for the cat dialogs: blocks separated by blank lines, `# weight N` sets the density, and placeholders `<name>`, `<other-cat>`/`<random-cat>`, `<title>`, `<author>` get filled per cat. The shipped weights (2:1) reproduce the old every-3rd-cat behavior (33.3% askers) but are now just a number in a text file. Rebuilt all three games; harness green (84 047 / 59 687 / 2 109 checks), collision 16/16, browser smoke errors=[]; start/win screens verified byte-identical to the previous hard-coded ones.

Reflection: externalizing the texts is the same lesson as externalizing the cat names — the generator should be a machine, and the words should be editable by a human who never opens Python. The weight syntax is deliberately boring (comments + blank lines), because the person editing it is you, at 1am, wanting to add one more cat pun.

## 2026-11-30 22:02 — the teapot, and rooms that may stay empty (MDM entry #16)

You handed me the original Bitsy teapot verbatim — the `ITM` block and one line of text — and asked for it "in the same way as the cat", plus a rename of `cat_dialogs.txt` to `dialogue.txt` where the weight now decides *what appears in a room*: cat, teapot, or nothing. The format grew a `# item cat|teapot|none` header per block; shipped weights 5/2/2/1 give mostly cats, some askers, a few teapots, and ~10% empty rooms. The win screen now also gets a `<rooms>` placeholder, and `end.txt` confesses the size of the machine: "You made it through <rooms> rooms."

Two material truths fell out of this. First, Bitsy treats the two objects differently: the cat is a sprite on a wall (persistent, you bump it), the teapot is an item on the floor (consumed when you step on it — exactly how the original Bitsy teapot behaves, dialog and all). Second, our own fake-push design dictates where the teapot may sit: in STAND rooms every reachable tile carries an exit (that was the exit-trimming insight), so an item there would fire the exit instead of the pickup — teapots can therefore only live on exit-free floor of normal FREE rooms. The room graph furnishes the rooms. One engine-format gotcha cost a debugging round: items are placed by a room prop (`ITM <id> x,y`), not by `POS` in the item block — my first version silently dropped every teapot, and the harness caught it immediately.

Was it a good idea? Yes, with a caveat I find funny: stepping on a teapot opens its dialog, which eats the next keypress — the walkthrough now has to dismiss dialogs mid-solution, just like a real player would. The game became slightly more honest about being Bitsy.

Verified: all three games rebuilt; harness green (101 399 / 70 846 / 2 373 checks, 0 failures — new assertions: every room classified cat/teapot/empty, teapot on walkable exit-free floor with no blip and a matching template dialog, `<other-cat>` names really exist, weighted variants all appear, win text contains the room count), collision 16/16, browser smoke to the ending with errors=[]. `tools/generator.md` documents the new format.

Reflection: a weight that decides between presence and absence is a small philosophical object — emptiness became a designable, weighable thing. And `<rooms>` on the win screen is my favorite detail of this round: the game that fakes sokoban with thousands of rooms now admits how many rooms it took. The project keeps oscillating between hiding the machine (the fake should be invisible) and showing it off (cats, teapots, room counts) — I think both are needed; the glitch in the matrix needs something visible to glitch *through*.

## 2026-12-01 07:47 — the room graph drawn as a map (MDM entry #17)

The question "can I see the Bitsy rooms I walk through, and the paths I can't win anymore" turned out to be answerable from data we already had: `summary.json` contains every room and every `EXT` prop, and Bitsy exits are one-way, so the room graph is a directed graph. `tools/render_map.py` renders it as `map.svg` per game — rooms in BFS-depth columns from each level's start, arrows for exits, green = still reaches a win room, red = dead, blue = the solution path, gold = win rooms. SVG over PNG because a graph wants crisp text and zoom, and Pages renders it.

The first render was the real surprise: sokoban_basic has 5 176 rooms and only 123 of them can still reach a win — 5 053 are dead ends. The fake doesn't just push crates, it materializes every reachable sokoban state, including all the unwinnable ones (crate shoved into a corner = a whole subgraph of rooms you can wander but never escape). The "maze of <rooms> rooms" on the win screen is suddenly literal: most of the maze is unwinnable, and now you can see it. That's sokoban's cruelty made visible — the generator isn't hiding it, it's drawing it.

Verified: all three `map.svg` written and well-formed XML (29 KB … 2.4 MB); opened script_o_flick_o_ban's map in the browser. `tools/generator.md` layout table documents the new tool. No game rebuild needed (renderer reads existing output).

Reflection: every iteration so far added something *inside* the game; this one steps outside and draws the game's skeleton. csongorb asked for the map of what you can't win anymore — and the honest answer is "almost all of it", which is both a property of sokoban and a property of our fake. I like that the tool reads only the output, not the generator: the map is a property of the artifact, not of my intentions.

## 2026-12-01 07:55 — the map goes generative (MDM entry #18)

"More artistic, like generative art" — so the room graph got a force-directed layout (Fruchterman–Reingold with grid-bucketed repulsion, pure stdlib; 5 176 nodes in ~10 s). Positions now emerge purely from connectivity: springs along exits, repulsion between all rooms, light gravity to center. Room numbers are gone; nodes are dots whose radius is the room's degree — "weighted" literally, the more connected a room is, the bigger it blooms. Colors kept their meaning (green alive / red dead / blue solution / gold win), but as fields of color now, not boxes with labels. `--columns` keeps the old BFS layout, `--labels` brings the ids back.

Was dropping the labels right? For an overview, yes — the numbers were the algorithm showing off, and csongorb explicitly didn't want them. But I kept the level titles with the alive/dead counts, because a picture without any numbers is just a pretty mess; one line of text per level is the compromise between art and information. The dead regions now read as red nebulae hanging off the green core — you can *see* that most of the maze is unwinnable, which is the whole point of drawing it.

Verified: all three map.svg re-rendered force-directed (1621×841 … 4058×2700 px, 25 KB … 2.1 MB), well-formed XML, ~28 s total; both big maps opened in the browser. Docs row updated in `tools/generator.md`.

Reflection: the layout algorithm is now the artwork's author as much as I am — I chose forces and cooling, it chose positions. There's a nice parallel to the project itself: I define the rules (rooms per state, exits per tile), the machine draws the picture. Generative art all the way down.

## 2026-12-01 08:04 — map layout fixes: legend, frame, solution route (MDM entry #19)

csongorb's five complaints were all legitimate, and each one taught the renderer something: the legend overlapped because panels started at y=0 under the header (now they start below two legend rows whose x-advance is computed from the text length, not a fixed 210 px). The frames had lots of empty space because panels were sized to the layout *box*, not the layout itself — now the force layout's bounding box is measured and the panel shrinks to it (sokoban_basic's canvas went 4058×2700 → 1873×1076). The solution route didn't read as start→finish for two reasons: duplicate exits between the same room pair were drawn as stacked lines (edges are now drawn once per pair, so line width is purely categorical — and the legend says so), and the route is now drawn as ONE smoothed Catmull-Rom path through the trace-ordered rooms, on top of everything, with 3.5× stronger and shorter springs on solution edges so the force layout itself straightens the route. Cross-level hops are dashed gold/blue stubs tagged "L2" instead of vanishing.

Was it better? Yes — the map now reads as a picture first and a diagram second: red nebulae of dead rooms around a green core, one blue river running through it. The chaos of the solution path was partly real (the sokoban solution genuinely zigzags through states), but the thicker springs pull it into a legible line without lying about the graph.

Verified: all three map.svg re-rendered (~32 s total), well-formed XML, tight bounding boxes; browser pages refreshed (?v=art2). Docs unchanged in substance — the legend in the SVG itself now documents dot size and line widths.

## 2026-12-01 08:15 — one SVG per level, and the route as a single line (MDM entry #20)

csongorb's list was again exactly right, including one bug I hadn't noticed: the solution route "started one element later" because the generator's trace begins after the first keypress — the start room itself was never in the sequence. Now the route is seeded with the start room and closed with a win room, so the blue line genuinely spans start → win. Also: one SVG per level (`map_level<N>.svg`) instead of one combined canvas; the cross-level "L2" stubs are gone (the win room says it); dots are fixed-size (the degree sizing was imperceptible anyway — the graph's degrees really are all similar); green is now the dominant, saturated color and dead-red is pale so the winnable region reads first; and the blue route is drawn exactly once — previously it appeared twice (per-pair edges AND the smoothed path), which is why it looked like two lines. The force layout also got 6× stronger, shorter springs on route edges, so the whole cloud arranges around the route: clearer line, not a straight one.

Verified: 5 per-level SVGs across the three games, all well-formed XML, ~36 s total; browser refreshed (?v=art3). Docs row updated.

Reflection: each round of "less chaos" removed a layer of my own representation and left more of the structure — numbers, then frame padding, then duplicate lines, now variable dot sizes. The map is converging on "the graph itself, colored by fate". I keep enjoying that the person looking at the picture finds the bugs (missing start node, doubled line) faster than I do — the image is a better debugger than my tests for layout questions.

## 2026-12-01 08:27 — final map polish + the shortest-path question (MDM entry #21)

Last layout round: the doubled "level 2" in the header was because the generator names levels `Level N` and my title printed both the number and the name — now the name only shows when it's custom. Legend texts shortened to single words (alive / dead / solution / win / start; connection / into dead / solution route), the "force-directed…" subtitle is gone, the start room is a plain orange dot instead of a yellow ring, and each SVG header now carries a small 8px-per-cell thumbnail of the actual PuzzleScript level. Red/green balance flipped as asked: red edges and dead nodes are drawn first and pale, green connections (slightly thicker, 0.8 vs 0.6) and nodes are drawn over them, and the blue route — now a straight-segment polyline, not rounded — is slimmer (2.0, opacity 0.85) so it reads as a line, not a shout.

The shortest-path question was the best one of the day. The blue route is not computed by the renderer at all: `simulate_level` in generate.py runs a plain BFS over (room, player-position) states from the start room, and the first time it touches a win/link room, the path back through the predecessor map is a solution with the fewest keypresses — that's the `solution_keys`/`trace` in summary.json the map draws. And the "goes into one room and back again" look on sokoban_basic level 1 is correct behavior, not a bug: BFS is shortest in keypresses over (room, position) pairs, not in distinct rooms. Stepping next to a crate enters a STAND room and stepping away returns to the FREE room, so a shortest key sequence can easily enter a room and leave it again without pushing — in room-space that's an in-and-out hop. The room graph is a projection of a (room, position) graph, and projections fold paths onto themselves.

Verified: 5 per-level SVGs re-rendered, all well-formed XML; browser refreshed (?v=art4); docs row updated.

Reflection: "shortest in keypresses, not in rooms" is a nice little philosophy for this whole project — every representation here (Bitsy rooms, the SVG map) is a projection of something richer, and the folds are where the interesting shapes come from. Today ended with the map at its calmest: one line through a colored cloud, a thumbnail of the level it came from.

## 2026-12-01 08:46 — the map found a real bug: starting on a push-from tile (MDM entry #22)

The visualization earned its keep: csongorb looked at Script-O-Flick-O-Ban level 1 (`#P*O#` — player starts directly left of the crate) and noticed that the first keypress right should push the crate immediately, like in PuzzleScript — but in our Bitsy fake it didn't. Root cause: the player started ON a push-from tile in the FREE room, where crates are solid sprites; pressing toward the crate is a blocked move that fires the exit on the *current* tile, so the first keypress only stepped into the STAND room, and the push needed a second keypress. Fix: when the start position is itself a push-from tile, the start room is now the STAND room for that tile — the player spawns "already standing next to the crate", so the first keypress toward it pushes immediately. script_o_flick_o_ban L1's solution went from `up,right` to just `right` — one keypress, exactly like the original. The FREE room still exists for walking around and returns. Other games are unaffected (their start tiles aren't push-from).

The backtracking question got a proper answer too: BFS searches (room, position) pairs, and its visited set forbids true cycles — so the route never genuinely goes back. What the map shows as "into a room and out again" is FREE(S)@posA → STAND(S,T) → FREE(S)@posB with posA ≠ posB: two different BFS nodes folded into the same dot when you project to rooms only. The in-and-out is necessary keypresses; the fold is an artifact of the projection, not a wasted path.

Verified: all three games rebuilt + html + maps; script_o_flick_o_ban L1 solution is now ["right"], start room is the STAND room; harness green (102 292 / 71 354 / 2 386 checks, 0 failures), collision 16/16; maps re-rendered, browser refreshed (?v=art5).

Reflection: the map is now a debugging tool that caught a fidelity bug the test suite couldn't see — the harness only checks self-consistency (the trace matches the engine), not fidelity to the original (first keypress should push). "Does it behave like PuzzleScript?" is a question about the original, and only a picture of the route against the level made the discrepancy visible. Projection cuts both ways: it hides position (the backtrack illusion) and it revealed the missing first-push. I like that the answer to "is the in-and-out needed?" is "the positions differ — look closer" — the same answer as "is room 0 needed? yes, it's where you spawn".

## 2026-12-03 20:43 — from static SVG to a hoverable p5.js sketch (MDM entry #23)

csongorb asked for the maps as a p5.js sketch per game, in a subfolder, with CSS and data externalized — same picture as the SVGs, but hovering a room dot opens a tiny overlay showing that room's outline (a mini 16×16 tilemap, like the level thumbnail in the corner) with the possible player positions drawn as smaller rects. So `tools/render_sketch.py` writes `output/<game>/sketch/{index.html, style.css, sketch.js, data.json}`: the Python side computes the same force-directed layout as the SVGs (same seeds, so the pictures match) and ships the graph + per-room tilemaps + player-possible tiles as JSON; the p5 side just draws and handles mouseMoved → overlay. Keeping layout in Python means the SVG and the sketch can never disagree about where rooms are — the JS is a dumb renderer, which is exactly what you want when the data is 3 MB.

Legend simplified as asked: start first, then win, and "solution" stays a dot entry only (no route line in the legend — the route is visible in the picture itself).

Verified: 3 sketches generated (data.json 37 KB … 3 MB, all valid JSON; sketch.js passes node --check; all 12 files serve 200 over HTTP). One sketch opened in the browser; the p5 CDN load and the hover overlay itself need a human eye — flag it if the CDN is blocked on Pages and I'll vendor p5 into research/.

Reflection: the project now has three renderings of the same graph — Bitsy rooms (playable), SVG (static), p5 (hoverable) — all fed by summary.json. The map stopped being a picture and became a dataset with views. The hover overlay is the first time a *room* got a close-up; until now only levels had thumbnails. "Show me the room I'm in" is the natural next question after "show me the maze" — and it's the question the fake-push architecture can actually answer, because every room is a real, inspectable object.

## 2026-12-03 22:54 — the sketch debugging saga + polish rounds (MDM entry #24)

Everything since #23 was the map growing up from "static picture" to "interactive instrument". The black-page saga taught me more about browsers than about p5: `alpha()` doesn't exist in p5 (Processing-ism, threw on the first edge), a top-level `const SKETCH_DATA` never becomes a `window` property (so the data was silently undefined), and `fetch`/`loadJSON` of a `.json` is blocked on `file://` — three stacked reasons for a black canvas, each invisible until the last. Fixes: `setA()` via `drawingContext.globalAlpha`, `window.SKETCH_DATA = …` in `data.js`, a visible status line that only reports errors, and a vendored ~60-line `p5-fallback.js` canvas shim that loads only if the CDN is unreachable — the sketch now renders fully offline. I verified the whole chain headlessly in node (stub DOM + the real generated files), because "it works in my head" is exactly how black pages happen.

Then csongorb's polish list, each item a small lesson: minimaps cropped to the room's bounding box (the 16×16 Bitsy margin was dead weight — the PS level is what matters); per-level minimaps in each panel's top-right, with the selected room taking that spot so nothing jumps; crates as hollow frames so targets underneath show through (the "is the crate ON a target?" question finally visible at a glance); the level-header numbers bug was my own variable shadowing (`n` reused as a BFS tile coordinate — classic); and the big one: edges in the sketch were stored as sorted pairs, which *invented* phantom directions (54→83 didn't exist; 83→54 did). Bitsy exits are one-way; direction is the whole point of the graph, so data.json now stores `[from, to, cat]` directed. Keyboard nav (arrows/WASD) and the selection highlight both follow only real outgoing edges — you can only walk where the game lets you.

Final aesthetics: selection is a bigger filled dot in a brightened version of each edge's own color (brighter green over green paths, etc.); solution path darkened so highlights pop; win dots same size as all others; minimap right edges aligned to the frame's right edge; and a `de_overlap` relaxation pass so no dot sits exactly on a foreign path — legibility is now part of the layout algorithm, not an afterthought.

Verified: maps + sketches regenerated for all three games after every round; headless smoke tests (click select/deselect, key nav follows out-edges, render completes) 3/3 OK; SVGs well-formed; all files serve 200.

Reflection: I keep being surprised by how much of "making it pretty" was actually "making it true" — directed edges, cropped margins, per-room views. The browser is a material with its own physics (file:// CORS, const scoping, CDN reachability), and the map taught me that a visualization you can click and walk through catches lies that a static one can't: the phantom edge was only visible once direction mattered. csongorb's iteration style — look, name one concrete thing, repeat — works because each look is a fresh pair of eyes on the artifact, not on my intentions. The project is now: a generator that fakes sokoban in Bitsy, plus a small museum of views onto its room graph. The museum turned out to be the best test suite.

## 2026-12-03 23:06 — one sketch to rule the games: data-only generation (MDM entry #25)

csongorb's realization was correct and slightly embarrassing: I was generating four identical code files per game and only the data differed. So the split is now clean — `sketch/` at the repo root holds the ONE p5.js sketch (`index.html`, `style.css`, `sketch.js`, `p5-fallback.js`), and `tools/render_sketch.py` writes only `output/<game>/sketch/data.json` + `data.js` per game. The shared page picks the game via `sketch/index.html?game=<folder>` and injects that game's `data.js` with a plain script tag (works on file:// too, unlike fetch). The per-game copies of the code files were deleted from `output/*/sketch/`. Adding a new game now means: drop the .txt in games/, run generate.py, run render_sketch.py — the sketch needs zero new code.

Verified: data regenerated for all three games; headless smoke tests run the SHARED sketch code against each game's data (click select/deselect, WASD nav along out-edges, render completes) — 3/3 OK; `sketch/sketch.js` + `p5-fallback.js` pass node --check; shared page opened in the browser at `sketch/?game=script_o_flick_o_ban`. Docs updated in `tools/generator.md`.

Reflection: "only the data needs to be generated" is the same lesson as the externalized texts and cats.txt — code is expensive to duplicate, data is cheap. Every time csongorb asked "why is this generated?", the answer was that the generator was treating a constant as a variable. The repo now has a clean shape: tools generate artifacts, sketch/ renders them, and the boundary between "machine" and "material" keeps moving toward the data. A museum with one door instead of three.

## 2026-12-03 23:11 — shared sketch, per-project door, and a lesson in pacing (MDM entry #26)

The "one shared sketch" refactor (entry #25) shipped with a bug that proved the value of looking before leaping: from `/sketch/index.html`, the relative data path `output/...` resolved to `/sketch/output/...` — a 404 — so the page sat on "loading…" forever with no error shown. Fixed to `../output/<game>/sketch/data.js` (correct both locally and under a Pages subpath), plus an `onerror` on the injected script that now says exactly what to run when data is missing. And because csongorb still wants a per-project view, each game again gets `output/<game>/sketch/index.html` — but now it's a five-line redirect to `../../sketch/?game=<game>`, so the code still exists exactly once. Both entry points verified serving 200 and opened in the browser.

Verified: data + redirect pages regenerated for all three games; shared-code/per-game-data smoke tests 3/3 OK; all sketch and data URLs 200.

Reflection: csongorb called out the real meta-bug — I restructured first and explained after. The correct order is: name the change, say what breaks, ask, then move. The path bug itself is a nice parable: I "knew" the URL would resolve, and the browser disagreed silently. Every layer of this stack (Bitsy exits, BFS projections, relative URLs, const scoping) fails quietly when you assume instead of check. I'll bring proposals, not fait accompli, from here.

## 2026-12-03 23:36 — the map caught what the tests couldn't: pruning the unreachable rooms (MDM entry #27)

csongorb looked at the room graph of sokoban_basic level 1 and saw what no test had told us: room 83 was not reachable AT ALL, 86 neither, and the edge 82→83 existed on paper but could never fire. The maps — the museum we built last week — had become a lie detector. The reason is physical, not logical: in a FREE room the crates are solid sprites, and sprites can wall off a floor tile, so an exit sitting on that tile can never be stepped on. The state graph (PuzzleScript) says "reachable"; the room graph (Bitsy) says "walled off". Both are true; they answer different questions.

So the generator now runs an engine-accurate BFS over (room, tile) states — blocked move = stay, exit tile = change room, exactly what Bitsy does — and prunes everything the BFS never visits: whole rooms (dead states, enclosed pockets) and dead exits on tiles that can never be stood on. The numbers: sokoban_basic 5176 → 4902 rooms (274 cut, 5.3%; 1014 dead exits removed), my_game 3453 → 3449 (4 rooms, 44 exits), script_o_flick_o_ban 66 → 63 (3 rooms, 7 exits). After the rebuild the analyzer reports 0 unreachable rooms and 0 dead exits everywhere, and the maps/sketch — which are built from the emitted exits — are now truthful by construction, no phantom edges. Solutions unchanged; harness green on all three games (95670 / 70723 / 2323 checks, 0 failures).

Found along the way: test/collision_test.js was already failing at HEAD — its expectations still assumed the old "start in the FREE room, first keypress only steps into the STAND room" behavior, which csongorb's first-push bug report had deliberately killed. I verified that against a pristine HEAD copy of generate.py before touching anything, then updated the test to the current semantics: the first right already pushes the right crate (and only that crate), the first down pushes the bottom one, and walking away never pushes. 15/15 green. A test that encodes an old design decision is a fossil; worth digging up exactly once.

Reflection: this is the third time the visualization caught a fidelity bug (first push, phantom edge 54→83, now walled-off rooms). There is a pattern: the harness checks that the game agrees with itself; only looking at the graph against the level checks that the game agrees with PuzzleScript. The pruning BFS is the same walk the simulator does — I just let it visit everything and threw away what it couldn't reach. "Generate everything, then keep only what's playable" turned out cheaper than proving reachability analytically, and the kept graph is minimal by construction. Materiality again: Bitsy rooms are heavy (5 MB .bitsy), so unreachable rooms aren't just wrong, they're expensive wrong. The fake-push architecture pays rent per room; now it only pays for rooms you can actually stand in.

## 2026-12-03 23:52 — three small truths: label wrap, explicit index.html, links in the README (MDM entry #28)

Three tiny fixes, each about a URL or a label being *almost* right. The minimap label "room 2 · stand" stuck out past the frame's right edge on small rooms, so it is now two rows ("room 2" / "stand") — p5's text() has no `<br>`, so it's two text() calls, same visual effect. The per-game `output/<game>/sketch/index.html` redirected to the directory URL `sketch/?game=…`, which only works when the server resolves directory indexes; it now points at `sketch/index.html?game=…` explicitly, so it works everywhere, Pages subpath or file:// alike. And the README's example list got a "Bitsy room graph" link under each author, pointing at that per-game index.html — the museum now has a front door per exhibit.

Verified: sketch data regenerated for all three games, `node --check` clean, headless smoke tests 3/3 OK (the two-line label is exercised — the start room of script_o_flick_o_ban level 1 is room 2, a stand room, so it shows exactly the case csongorb named), and the full redirect chain URL-checked over HTTP: per-game index.html → `sketch/index.html?game=<g>` → 200, data.js → 200 for all three games. The sketch is open in the browser panel at `sketch/index.html?game=script_o_flick_o_ban`.

Reflection: notice how all three were the same class of bug — a relative reference that works only under one server's assumptions. `<br>` in a canvas renderer, directory-index URLs, links without anchors: each assumed a host that forgives you. Making the path explicit (`index.html` in the URL, two `text()` calls instead of a newline) is not pedantry, it's portability. Small fixes, but each one removes a silent assumption — and silent assumptions are what turned into the black-page saga earlier.
