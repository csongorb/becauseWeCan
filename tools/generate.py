#!/usr/bin/env python3
"""
generate.py -- Recreate a PuzzleScript game (sokoban-style) as a Bitsy game.

Usage:
    python3 generate.py              # built-in default: PuzzleScript "My Game" level 1
    python3 generate.py input.txt    # a normal PuzzleScript source file

What is recreated from the PuzzleScript file:
  * title + author (+homepage) on the Bitsy start screen, preceded by the
    intro text "Because we can. / Puzzle Script Sokoban recreated in Bitsy."
  * ALL levels (win rooms of level N link to level N+1, last level ends with
    a "You win!" screen, then back to the start screen like PuzzleScript)
  * colors: PuzzleScript named colors (mastersystem palette) become the Bitsy
    palette; 2-color tiles (background/wall) use COL+BGC, figures keep their
    dominant color
  * figures: PuzzleScript 5x5 object art is scaled to Bitsy 8x8 tiles/sprites
  * sound: the PuzzleScript "Crate move" sound becomes a Bitsy BLIP on crates
    (plays when you bump a crate you can't push; the exit-based push itself
    is silent - Bitsy exits have no sound hook)
  * rules: the sokoban push rule [ > Player | Crate ] -> [ > Player | > Crate ]
    and win condition "all Target on Crate" are what the room-graph fake
    implements; any other rules/winconditions are reported as unsupported.

How crate-pushing is faked in Bitsy (which has no scripting), using several
rooms per crate combination so crates can be accessed from all sides:

For every reachable sokoban STATE S (set of crate positions) there is a
FREE room: the player roams it freely; crates are solid sprites, so walking
past or standing next to a crate does nothing.  Each floor tile T next to a
crate from which a push is possible carries an exit to a STAND room (S,T) --
stepping onto T just means "standing next to the crate" (rooms look
identical).  In the STAND room, every crate adjacent to T whose push is valid
is a WALKABLE crate tile carrying its own push exit: pressing toward that
crate moves the player onto the crate tile and the exit fires -> the player
lands in the new state S' at the crate's old tile while the crate has moved
one tile further.  Each crate tile has its own exit, so several crates around
the same tile T can each be pushed in their own direction (no collisions).
Pressing into a wall or an unpushable crate is a blocked move with no exit,
so nothing happens -- exactly like sokoban.  Win states (all targets
covered) get an ending on every floor tile, so the level ends on the next
keypress, like PuzzleScript's "all Target on Crate".

Internal level legend (after conversion from the PS legend):
  # wall   . floor   P player   * crate   O target   @ crate on target
"""

import json
import os
import random
import re
import sys
from collections import deque

HERE = os.path.dirname(os.path.abspath(__file__))   # tools/
ROOT = os.path.dirname(HERE)                        # repo root
OUT_DIR = os.path.join(ROOT, "output", "builtin")   # overridden in main()

MAP_SIZE = 16          # Bitsy rooms are fixed 16x16
DIRS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}

# Bitsy tile ids used in room tilemaps
T_FLOOR = "a"
T_WALL = "b"
T_TARGET = "c"
T_CRATE = "d"            # walkable crate tile (used in STAND rooms)
T_CRATE_OT = "e"         # walkable crate-on-target tile
T_VOID = "f"             # solid black margin around the level inside a 16x16 room

INTRO_TEXT = "Because we can."

# each room's content (cat / teapot / empty) is a weighted pick from
# dialogue.txt; cat names come from cats.txt
CATS_FILE = os.path.join(HERE, "cats.txt")  # tools/cats.txt
CAT_ART = [
    "00000000",
    "00000000",
    "01010001",
    "01110001",
    "01110010",
    "01111100",
    "00111100",
    "00100100",
]
# the original teapot from Bitsy (an item: the player steps on it to pick it up)
TEA_ART = [
    "00000000",
    "00000000",
    "00000000",
    "00111100",
    "01100100",
    "00100100",
    "00011000",
    "00000000",
]
MEOW_BLIP = 2  # BLIP 1 is the crate-push sound; the meow gets its own blip


def roman(n):
    vals = [(10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = ""
    for v, s in vals:
        while n >= v:
            out += s
            n -= v
    return out


def load_template(name):
    """Load an external text template from tools/ (e.g. start.txt)."""
    with open(os.path.join(HERE, name)) as f:
        return f.read().strip("\n")


def render_template(text, mapping):
    """Replace <placeholders> in a template. Unknown placeholders stay as-is."""
    for key, val in mapping.items():
        text = text.replace("<" + key + ">", str(val))
    return text


def load_dialogue_templates():
    """Parse tools/dialogue.txt: blocks separated by blank lines. Header lines:
    '# weight N' (default 1, relative) and '# item X' where X is 'cat'
    (default), 'teapot' or 'none' (leave the room empty). Returns
    [(weight, item, text), ...]."""
    raw = load_template("dialogue.txt")
    blocks = []
    for block in raw.split("\n\n"):
        weight = 1
        item = "cat"
        body = []
        for l in block.split("\n"):
            if l.startswith("# weight"):
                try:
                    weight = int(l.split()[2])
                except (ValueError, IndexError):
                    weight = 1
            elif l.startswith("# item"):
                parts = l.split()
                if len(parts) >= 3:
                    item = parts[2].strip().lower()
            elif l.startswith("#"):
                continue
            else:
                body.append(l)
        text = "\n".join(body).strip("\n")
        if item == "none":
            blocks.append((weight, "none", ""))
        elif text:
            blocks.append((weight, item, text))
    return blocks


def load_cat_names():
    with open(CATS_FILE) as f:
        names = [l.strip() for l in f if l.strip()]
    if not names:
        names = ["Cat"]
    return names


def pick_cat_candidates(lv):
    """All wall tiles of the level adjacent to a floor tile reachable from the
    player's start position -- candidate cat spots (the player can bump them)."""
    start = lv.start_state
    seen = {lv.player}
    q = deque([lv.player])
    while q:
        x, y = q.popleft()
        for dx, dy in DIRS.values():
            n = (x + dx, y + dy)
            if n in seen or not lv.in_bounds(n) or n in lv.walls or n in start:
                continue
            seen.add(n)
            q.append(n)
    cands = []
    for w in lv.walls:
        for dx, dy in DIRS.values():
            if (w[0] + dx, w[1] + dy) in seen:
                cands.append(w)
                break
    if not cands:
        cands = list(lv.walls)
    return cands

# PuzzleScript default palette (mastersystem) from PuzzleScript's colors.js
PS_COLORS = {
    "black": "#000000", "white": "#FFFFFF", "grey": "#555555", "gray": "#555555",
    "darkgrey": "#555500", "darkgray": "#555500", "lightgrey": "#AAAAAA", "lightgray": "#AAAAAA",
    "red": "#FF0000", "darkred": "#AA0000", "lightred": "#FF5555",
    "brown": "#AA5500", "darkbrown": "#550000", "lightbrown": "#FFAA00",
    "orange": "#FF5500", "yellow": "#FFFF55",
    "green": "#55AA00", "darkgreen": "#005500", "lightgreen": "#AAFF00",
    "blue": "#5555AA", "lightblue": "#AAFFFF", "darkblue": "#000055",
    "purple": "#550055", "pink": "#FFAAFF",
}


def ps_color_rgb(c):
    c = c.strip().lower()
    if c.startswith("#") and len(c) == 7:
        return (int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16))
    if c in PS_COLORS:
        return ps_color_rgb(PS_COLORS[c])
    raise ValueError("unknown PuzzleScript color %r" % c)


# --------------------------------------------------------------------------
# PuzzleScript file parsing (sokoban subset)
# --------------------------------------------------------------------------
class PSObject:
    def __init__(self, name, colors, art):
        self.name = name
        self.colors = colors          # list of color-name strings
        self.art = art                # 5 rows of 5 chars ('0'-'9' or '.')


def _is_eq(line):
    s = line.strip()
    return len(s) > 0 and set(s) == {"="}


def parse_ps_file(path):
    text = open(path).read().replace("\r\n", "\n")
    lines = text.split("\n")
    eq = [i for i, l in enumerate(lines) if _is_eq(l)]
    meta = {}
    if eq:
        for l in lines[:eq[0]]:
            l = l.strip()
            if not l:
                continue
            m = re.match(r"(\w+)\s+(.*)", l)
            if m:
                meta[m.group(1).lower()] = m.group(2).strip()
        sections = {}
        k = 0
        while k + 1 < len(eq) + 1 and k < len(eq):
            p0 = eq[k]
            name = lines[p0 + 1].strip().upper() if p0 + 1 < len(lines) else ""
            p1 = eq[k + 1] if k + 1 < len(eq) else len(lines)
            end = eq[k + 2] if k + 2 < len(eq) else len(lines)
            sections[name] = lines[p1 + 1:end]
            k += 2
    else:
        sections = {}

    objects = {}
    for block in re.split(r"\n\s*\n", "\n".join(sections.get("OBJECTS", []))):
        bl = [l for l in block.split("\n") if l.strip() != ""]
        if len(bl) < 2:
            continue
        name = bl[0].strip()
        colors = bl[1].split()
        # PuzzleScript default: an object without art is a solid square of
        # its first color ("00000" x5)
        art = [bl[2 + i].rstrip() if 2 + i < len(bl) else "00000" for i in range(5)]
        art = [a.ljust(5, ".")[:5] for a in art]
        objects[name] = PSObject(name, colors, art)

    legend = {}
    for l in sections.get("LEGEND", []):
        if "=" not in l:
            continue
        left, right = l.split("=", 1)
        ch = left.strip()
        if not ch:
            continue
        names = [n.strip() for n in right.split(" and ") if n.strip()]
        legend[ch[0]] = names

    layers = []
    for l in sections.get("COLLISIONLAYERS", []):
        if l.strip():
            layers.append([n.strip() for n in l.split(",") if n.strip()])

    sounds = []
    for l in sections.get("SOUNDS", []):
        if not l.strip():
            continue
        toks = l.split()
        nums = 0
        while len(toks) > nums + 1 and toks[-1 - nums].isdigit():
            nums += 1
        if nums:
            verb = toks[-1 - nums]
            name = " ".join(toks[:-1 - nums])
            sounds.append((name, verb, " ".join(toks[-nums:])))

    rules = [l.strip() for l in sections.get("RULES", []) if l.strip()]
    winconds = [l.strip() for l in sections.get("WINCONDITIONS", []) if l.strip()]

    level_grids = []
    cur = []
    for l in sections.get("LEVELS", []):
        if l.strip() == "":
            if cur:
                level_grids.append(cur)
                cur = []
        else:
            cur.append(l.rstrip("\n"))
    if cur:
        level_grids.append(cur)

    return {
        "meta": meta, "objects": objects, "legend": legend, "layers": layers,
        "sounds": sounds, "rules": rules, "winconds": winconds,
        "level_grids": level_grids,
    }


def model_from_ps(ps):
    """Turn a parsed PS file into our internal model: resolves object roles
    (background/wall/target/player/crate) and converts level grids to the
    internal legend (# . P * O @)."""
    objects = ps["objects"]
    legend = ps["legend"]
    layers = ps["layers"]

    # player + crate from the push rule:  [ > Player | Crate ] -> [ > Player | > Crate ]
    player_name = crate_name = None
    push_rule = re.compile(r"\[\s*>\s*(\S+)\s*\|\s*(\S+)\s*\]\s*->\s*\[\s*>\s*\1\s*\|\s*>\s*\2\s*\]")
    other_rules = []
    for r in ps["rules"]:
        m = push_rule.search(r)
        if m and player_name is None:
            player_name, crate_name = m.group(1), m.group(2)
        else:
            other_rules.append(r)
    target_name = None
    for w in ps["winconds"]:
        m = re.match(r"all\s+(\S+)\s+on\s+(\S+)", w)
        if m:
            target_name = m.group(1)
    # fallbacks
    if player_name is None:
        player_name = "Player" if "Player" in objects else None
    if crate_name is None:
        crate_name = "Crate" if "Crate" in objects else None
    if target_name is None:
        target_name = "Target" if "Target" in objects else None
    bg_names = layers[0] if layers else (["Background"] if "Background" in objects else [])
    solid_names = [n for layer in layers[2:] for n in layer] if len(layers) > 2 else \
        [n for n in objects if n not in bg_names and n not in (target_name,)]
    wall_names = [n for n in solid_names if n not in (player_name, crate_name)]
    if not wall_names and "Wall" in objects:
        wall_names = ["Wall"]
    if not bg_names and "Background" in objects:
        bg_names = ["Background"]

    for r in other_rules:
        print("warning: unsupported rule not recreated: %s" % r, file=sys.stderr)
    if any(not re.match(r"all\s+\S+\s+on\s+\S+", w) for w in ps["winconds"]):
        print("warning: non-standard winconditions may not be recreated", file=sys.stderr)

    def convert(ch):
        names = legend.get(ch, [])
        if any(n in bg_names for n in names):
            return "."
        if target_name in names and crate_name in names:
            return "@"
        if crate_name in names:
            return "*"
        if player_name in names:
            return "P"
        if target_name in names:
            return "O"
        if any(n in wall_names or n in solid_names for n in names):
            return "#"
        return "."

    levels = []
    for g in ps["level_grids"]:
        w = max(len(r) for r in g)
        if w > MAP_SIZE or len(g) > MAP_SIZE:
            raise ValueError("level bigger than 16x16 not supported (%dx%d)" % (w, len(g)))
        levels.append(["".join(convert(ch) for ch in row.ljust(w, ".")) for row in g])

    crate_move = any(name == crate_name and verb == "move" for (name, verb, _) in ps["sounds"])
    return {
        "title": ps["meta"].get("title", "PuzzleScript Game"),
        "author": ps["meta"].get("author", ""),
        "homepage": ps["meta"].get("homepage", ""),
        "objects": objects,
        "levels": levels,
        "bg_name": bg_names[0] if bg_names else None,
        "wall_name": wall_names[0] if wall_names else None,
        "target_name": target_name,
        "player_name": player_name,
        "crate_name": crate_name,
        "crate_move_sound": crate_move,
    }


def builtin_model():
    """The built-in default game: PuzzleScript's default editor level
    ("My Game"), expressed with simple PS-style objects."""
    ring = [".....", ".000.", ".0.0.", ".000.", "....."]
    blob = ["..0..", ".000.", "00000", ".000.", ".0.0."]
    box = ["00000", "0...0", "0.0.0", "0...0", "00000"]
    full = ["11111"] * 5
    objects = {
        "Background": PSObject("Background", ["green"], full),
        "Wall": PSObject("Wall", ["brown"], full),
        "Target": PSObject("Target", ["darkblue"], ring),
        "Player": PSObject("Player", ["blue"], blob),
        "Crate": PSObject("Crate", ["orange"], box),
    }
    return {
        "title": "My Game",
        "author": "PuzzleScript default",
        "homepage": "www.puzzlescript.net",
        "objects": objects,
        "levels": [[
            "#########",
            "#.......#",
            "#.....@.#",
            "#.P.*.O.#",
            "#.......#",
            "#.......#",
            "#########",
        ]],
        "bg_name": "Background", "wall_name": "Wall", "target_name": "Target",
        "player_name": "Player", "crate_name": "Crate",
        "crate_move_sound": False,
    }


# --------------------------------------------------------------------------
# art + palette conversion (PS 5x5 objects -> Bitsy 8x8, PS colors -> palette)
# --------------------------------------------------------------------------
def scale_art_5x5_to_8x8(art, zero_digit_to_bgc=False):
    """nearest-neighbor scale 5x5 -> 8x8.  '.' -> '0' (transparent/BGC pixel),
    other digits -> '1' (COL pixel); with zero_digit_to_bgc=True a literal '0'
    digit also maps to '0' so a 2-color PS object keeps its base color in BGC."""
    out = []
    for y in range(8):
        row = ""
        for x in range(8):
            ch = art[min(4, y * 5 // 8)][min(4, x * 5 // 8)]
            if ch == "." or (zero_digit_to_bgc and ch == "0"):
                row += "0"
            else:
                row += "1"
        out.append(row)
    return out


def majority_color(obj):
    counts = {}
    for row in obj.art:
        for ch in row:
            if ch != ".":
                d = int(ch) if ch.isdigit() else 0
                d = min(d, len(obj.colors) - 1)
                counts[d] = counts.get(d, 0) + 1
    if not counts:
        return obj.colors[0]
    return obj.colors[max(counts, key=counts.get)]


def build_assets(model):
    """Build the Bitsy palette + tile/sprite definitions from the PS model."""
    objects = model["objects"]
    palette = []
    col_index = {}

    def idx(rgb):
        if rgb not in col_index:
            col_index[rgb] = len(palette)
            palette.append(rgb)
        return col_index[rgb]

    def obj(name):
        return objects.get(name)

    bg = obj(model["bg_name"]) or PSObject("Background", ["black"], ["11111"] * 5)
    bg_colors = [ps_color_rgb(c) for c in bg.colors]
    idx(bg_colors[0])  # palette[0] = background color = screen bg

    wall = obj(model["wall_name"])
    target = obj(model["target_name"])
    player = obj(model["player_name"])
    crate = obj(model["crate_name"])

    def tile_col(o):
        cs = [ps_color_rgb(c) for c in o.colors]
        return idx(cs[1]) if len(cs) > 1 else idx(cs[0])

    tiles = {}
    # floor: flat in the background base color.  It must be FLAT (not the PS
    # speckle) so that a hollow crate looks the same in both room kinds:
    # in FREE rooms the crate sprite (BGC *) shows the floor tile through its
    # middle, in STAND rooms the crate tile (BGC *) shows the room background
    # (palette[0] = same base color) through its middle.
    tiles[T_FLOOR] = {"art": ["11111111"] * 8, "col": idx(bg_colors[0]), "wall": False}
    # wall: exact two-tone PS art -- Bitsy tiles render '1' pixels in COL and
    # '0' pixels in BGC, so a 2-color PS object can be reproduced exactly
    if wall:
        wcs = [ps_color_rgb(c) for c in wall.colors]
        tiles[T_WALL] = {"art": scale_art_5x5_to_8x8(wall.art, zero_digit_to_bgc=True),
                         "col": idx(wcs[1]) if len(wcs) > 1 else idx(wcs[0]),
                         "bgc": idx(wcs[0]), "wall": True}
    else:
        tiles[T_WALL] = {"art": ["11111111"] * 8, "col": idx((0, 0, 0)), "wall": True}
    # margin around the level: solid black, walled off
    tiles[T_VOID] = {"art": ["11111111"] * 8, "col": idx((0, 0, 0)), "wall": True}
    # target: ring in the target color, transparent background (BGC *) --
    # without it the '0' pixels would render in palette[0] and the ring
    # would sit on a green square
    if target:
        tiles[T_TARGET] = {"art": scale_art_5x5_to_8x8(target.art), "col": idx(ps_color_rgb(majority_color(target))), "bgc": "*", "wall": False}
    else:
        tiles[T_TARGET] = {"art": scale_art_5x5_to_8x8(ring := [".....", ".000.", ".0.0.", ".000.", "....."]), "col": idx((0, 0, 160)), "bgc": "*", "wall": False}
    crate_col = idx(ps_color_rgb(majority_color(crate))) if crate else idx((255, 140, 0))
    # crates are HOLLOW again (PS crate art): the crate tile (STAND rooms) and
    # the crate sprite (FREE rooms) use the SAME hollow art + color with
    # transparent background, and the floor is flat, so both room kinds render
    # the crate pixel-identically (hollow middle = flat background color).
    crate_art = scale_art_5x5_to_8x8(crate.art) if crate else scale_art_5x5_to_8x8(["00000", "0...0", "0...0", "0...0", "00000"])
    tiles[T_CRATE] = {"art": crate_art, "col": crate_col, "bgc": "*", "wall": False}
    # crate-on-target in TWO colors: hollow crate outline in the crate color
    # over a solid target-colored middle (BGC fills the art's '0' pixels).
    # Tile and sprite use identical art+col+bgc -> no visual jump between
    # FREE and STAND rooms.
    if target:
        target_col = idx(ps_color_rgb(majority_color(target)))
    else:
        target_col = idx((255, 60, 60))
    tiles[T_CRATE_OT] = {"art": crate_art, "col": crate_col, "bgc": target_col, "wall": False}

    sprites = {
        "player": {"art": scale_art_5x5_to_8x8(player.art) if player else scale_art_5x5_to_8x8(["..0..", ".000.", "00000", ".000.", ".0.0."]), "col": idx(ps_color_rgb(majority_color(player))) if player else idx((48, 48, 255)), "bgc": "*"},
        "crate": {"art": crate_art, "col": crate_col, "bgc": "*"},
        "crate_on_target": {"art": crate_art, "col": crate_col, "bgc": target_col},
    }

    cat_col = idx((255, 255, 255))
    # many random extra colors so every cat can flicker in its own color
    rng = random.Random("catpalette:%s" % (model.get("title", "")))
    cat_colors = [cat_col]
    while len(cat_colors) < 56:
        c = idx((rng.randrange(256), rng.randrange(256), rng.randrange(256)))
        if c not in cat_colors:
            cat_colors.append(c)

    return {
        "palette": palette,
        "cat_col": cat_col,
        "cat_colors": cat_colors,
        "tiles": tiles,
        "sprites": sprites,
        "blip": model.get("crate_move_sound", False),
    }


# --------------------------------------------------------------------------
# level parsing + sokoban state graph (internal legend: # . P * O @)
# --------------------------------------------------------------------------
class Level:
    def __init__(self, name, grid):
        self.name = name
        self.grid = grid
        self.h = len(grid)
        self.w = max(len(r) for r in grid)
        for r in grid:
            if len(r) != self.w:
                raise ValueError("ragged level grid in %s" % name)
        self.walls = set()
        self.targets = set()
        self.crates = []
        self.player = None
        for y, row in enumerate(grid):
            for x, ch in enumerate(row):
                if ch == "#":
                    self.walls.add((x, y))
                elif ch == ".":
                    pass
                elif ch == "P":
                    if self.player:
                        raise ValueError("multiple players in %s" % name)
                    self.player = (x, y)
                elif ch == "*":
                    self.crates.append((x, y))
                elif ch == "O":
                    self.targets.add((x, y))
                elif ch == "@":
                    self.targets.add((x, y))
                    self.crates.append((x, y))
                else:
                    raise ValueError("bad char %r in %s" % (ch, name))
        if not self.player:
            raise ValueError("no player in %s" % name)
        self.start_state = frozenset(self.crates)

    def in_bounds(self, p):
        return 0 <= p[0] < self.w and 0 <= p[1] < self.h

    def blocked(self, p, state):
        return (not self.in_bounds(p)) or p in self.walls or p in state

    def pushes(self, state):
        out = []
        for c in state:
            for dname, (dx, dy) in DIRS.items():
                p = (c[0] - dx, c[1] - dy)
                c2 = (c[0] + dx, c[1] + dy)
                if self.blocked(p, state):
                    continue
                if self.blocked(c2, state):
                    continue
                out.append((c, dname, p, frozenset((state - {c}) | {c2})))
        return out

    def is_win(self, state):
        return self.targets <= set(state)

    def build_graph(self):
        start = self.start_state
        order = [start]
        index = {start: 0}
        transitions = {}
        queue = deque([start])
        while queue:
            s = queue.popleft()
            ts = self.pushes(s)
            transitions[s] = ts
            for (_, _, _, ns) in ts:
                if ns not in index:
                    index[ns] = len(order)
                    order.append(ns)
                    queue.append(ns)
        wins = [s for s in order if self.is_win(s)]
        solution = None
        prev = {start: None}
        q = deque([start])
        while q:
            s = q.popleft()
            if self.is_win(s):
                path = []
                while prev[s] is not None:
                    s, d = prev[s]
                    path.append(d)
                solution = path[::-1]
                break
            for (_, d, _, ns) in transitions[s]:
                if ns not in prev:
                    prev[ns] = (s, d)
                    q.append(ns)
        return order, transitions, wins, solution


# --------------------------------------------------------------------------
# room planning: FREE room per state + STAND room per push-from tile
# --------------------------------------------------------------------------
def letters(n):
    out = ""
    n += 1
    while n > 0:
        n, r = divmod(n - 1, 26)
        out = chr(ord("a") + r) + out
    return out


def plan_level(lv, li, num_levels, counter):
    states, transitions, wins, solution = lv.build_graph()
    win_set = set(wins)
    ox = (MAP_SIZE - lv.w) // 2
    oy = (MAP_SIZE - lv.h) // 2

    def B(p):
        return (ox + p[0], oy + p[1])

    pushfrom = {}
    for S in states:
        m = {}
        if S not in win_set:
            for (c, dname, p, ns) in transitions[S]:
                m.setdefault(p, []).append((c, dname, ns))
        pushfrom[S] = m

    room_of = {}

    def nid():
        r = str(counter[0])
        counter[0] += 1
        return r

    for S in states:
        room_of[("free", S)] = nid()
        for T in pushfrom[S]:
            room_of[("stand", S, T)] = nid()

    base_tm = [[T_VOID] * MAP_SIZE for _ in range(MAP_SIZE)]
    for y in range(lv.h):
        for x in range(lv.w):
            ch = lv.grid[y][x]
            bx, by = B((x, y))
            if ch == "#":
                base_tm[by][bx] = T_WALL
            elif ch in "O@":
                base_tm[by][bx] = T_TARGET
            else:
                base_tm[by][bx] = T_FLOOR

    # landing tiles of each win state: the crate's old tile of every incoming
    # push -- the only tiles the player can ever arrive on in a win room
    win_landings = {}
    for S in states:
        if S in win_set:
            land = set()
            for S2 in states:
                for (c, dname, p, ns) in transitions[S2]:
                    if ns == S:
                        land.add(B(c))
            win_landings[S] = land

    rooms = {}

    def base_room(rid, kind, S, T):
        return {"id": rid, "kind": kind, "S": S, "T": T, "tm": [row[:] for row in base_tm],
                "exits": {}, "sprites": [], "items": [], "ending": False, "link": None, "landing": set(), "cat": None,
                "crates": [B(c) for c in S]}

    for S in states:
        rid = room_of[("free", S)]
        room = base_room(rid, "free", S, None)
        room["sprites"] = [B(c) for c in S]
        if S in win_set:
            room["landing"] = win_landings[S]
            room["ending"] = (li == num_levels - 1)
            if li < num_levels - 1:
                room["link"] = "NEXT"
        else:
            for T in pushfrom[S]:
                room["exits"][B(T)] = (room_of[("stand", S, T)], B(T))
        rooms[rid] = room

        for T, plist in pushfrom[S].items():
            rid = room_of[("stand", S, T)]
            room = base_room(rid, "stand", S, T)
            Tb = B(T)
            crate_tiles = {}
            for (c, dname, ns) in plist:
                cb = B(c)
                room["tm"][cb[1]][cb[0]] = T_CRATE_OT if c in lv.targets else T_CRATE
                crate_tiles[cb] = (c, dname, ns)
                dest_room = room_of[("stand", ns, c)] if c in pushfrom.get(ns, {}) else room_of[("free", ns)]
                room["exits"][cb] = (dest_room, cb)
                # invisible item with the push blip: stepping onto the crate
                # tile picks it up (plays the sound) AND fires the exit
                room["items"].append(cb)
            for c in S:
                cb = B(c)
                if cb not in crate_tiles:
                    room["sprites"].append(cb)
            # Exits only on the neighbors of T: you always LAND on T in a STAND
            # room, and any move from T ends on a neighbor of T, so only those
            # tiles can ever fire an exit. (Tiles further away are unreachable.)
            for (dx, dy) in DIRS.values():
                U = (Tb[0] + dx, Tb[1] + dy)
                if not (0 <= U[0] < MAP_SIZE and 0 <= U[1] < MAP_SIZE):
                    continue
                if U in crate_tiles or U in room["sprites"]:
                    continue
                if room["tm"][U[1]][U[0]] in (T_WALL, T_VOID):
                    continue
                lu = (U[0] - ox, U[1] - oy)
                if lu in pushfrom[S]:
                    room["exits"][U] = (room_of[("stand", S, lu)], U)
                else:
                    room["exits"][U] = (room_of[("free", S)], U)
            rooms[rid] = room

    cat_cands = pick_cat_candidates(lv)
    cat_rng = random.Random("catpos:%s" % lv.name)
    for room in rooms.values():
        pos = cat_rng.choice(cat_cands) if cat_cands else None
        room["cat"] = B(pos) if pos else None
        if room["cat"]:
            room["sprites"].append(room["cat"])

    # Candidate floor tiles for a teapot. An ITM must sit on walkable floor the
    # player can actually step on, and NOT on a tile with an exit/ending or the
    # push item (stepping there would fire the exit instead). In STAND rooms
    # every reachable tile carries an exit (by construction), and in win rooms
    # all reachable tiles are landing tiles/neighbors with END/EXT props -- so
    # teapots can only live in non-win FREE rooms.
    incoming = {}
    for r in rooms.values():
        for (drid, dpos) in r["exits"].values():
            incoming.setdefault(drid, set()).add(dpos)
    start_rid = room_of[("free", lv.start_state)]
    for rid, room in rooms.items():
        if room["kind"] == "stand" or room["landing"]:
            room["tea_cands"] = []
            continue
        entries = list(incoming.get(rid, [])) or [B(lv.player)]
        forbidden = set(room["sprites"]) | set(room["items"]) | set(room["exits"].keys())
        if rid == start_rid:
            forbidden.add(B(lv.player))
        seen = set()
        q = deque(entries)
        cands = []
        while q:
            p = q.popleft()
            if p in seen:
                continue
            seen.add(p)
            if not (0 <= p[0] < MAP_SIZE and 0 <= p[1] < MAP_SIZE):
                continue
            if room["tm"][p[1]][p[0]] in (T_WALL, T_VOID) or p in room["sprites"]:
                continue
            if p not in forbidden:
                cands.append(p)
            for dx, dy in DIRS.values():
                q.append((p[0] + dx, p[1] + dy))
        room["tea_cands"] = cands

    # If the player starts ON a push-from tile (e.g. "#P*O#"), start directly in
    # the STAND room for that tile: the very first keypress toward the crate then
    # already pushes it (exactly like in PuzzleScript), instead of a blocked move
    # that merely steps into the STAND room first.
    start_S = lv.start_state
    if start_S not in win_set and lv.player in pushfrom[start_S]:
        start_room = room_of[("stand", start_S, lv.player)]
    else:
        start_room = room_of[("free", start_S)]

    return {
        "lv": lv, "li": li, "states": states, "transitions": transitions,
        "wins": wins, "solution": solution, "pushfrom": pushfrom,
        "room_of": room_of, "rooms": rooms, "ox": ox, "oy": oy, "B": B,
        "player_b": B(lv.player),
        "start_room": start_room,
        "win_rooms": [room_of[("free", S)] for S in wins],
    }


def simulate_level(plan, max_keys=400):
    lv = plan["lv"]
    rooms = plan["rooms"]

    def press(rid, pos, dname):
        dx, dy = DIRS[dname]
        room = rooms[rid]
        t = (pos[0] + dx, pos[1] + dy)
        blocked = room["tm"][t[1]][t[0]] in (T_WALL, T_VOID) or t in room["sprites"]
        newpos = pos if blocked else t
        if room["ending"]:
            return (rid, newpos, True)
        ext = room["exits"].get(newpos)
        if ext is not None:
            # crossing a level-win link counts as "level done"
            return (ext[0], ext[1], room["link"] is not None)
        return (rid, newpos, False)

    start = (plan["start_room"], plan["player_b"])
    prev = {start: None}
    q = deque([start])
    goal = None
    while q:
        cur = q.popleft()
        rid, pos = cur
        if rooms[rid]["ending"] or rooms[rid]["link"]:
            goal = cur
            break
        for dname in DIRS:
            nrid, npos, ended = press(rid, pos, dname)
            nxt = (nrid, npos)
            if nxt not in prev:
                prev[nxt] = (cur, dname)
                q.append(nxt)
    if goal is None:
        return None, None
    keys = []
    cur = goal
    while prev[cur] is not None:
        cur, k = prev[cur]
        keys.append(k)
    keys = keys[::-1]
    if len(keys) > max_keys:
        return None, None
    trace = []
    rid, pos = start
    for k in keys:
        rid, pos, ended = press(rid, pos, k)
        trace.append({"key": k, "room": rid, "player": [pos[0], pos[1]], "ending": ended})
    rid, pos, ended = press(rid, pos, "up")
    trace.append({"key": "up", "room": rid, "player": [pos[0], pos[1]], "ending": ended})
    return keys, trace


# --------------------------------------------------------------------------
# emission
# --------------------------------------------------------------------------
def start_screen_text(model, stats=None):
    # start screen text lives in tools/start.txt
    # placeholders: <title>, <author>, <rooms>, <cats>, <teapots>
    m = {"title": model["title"], "author": model.get("author", "")}
    m.update(stats or {})
    return render_template(load_template("start.txt"), m)


def win_screen_text(model, stats=None):
    # win screen text lives in tools/end.txt
    # placeholders: <title>, <author>, <rooms>, <cats>, <teapots>
    m = {"title": model["title"], "author": model.get("author", "")}
    m.update(stats or {})
    return render_template(load_template("end.txt"), m)


def win_prop_tiles(room):
    """Tiles that need an END/exit in a win room: the landing tiles (where a
    push can drop you) plus their non-wall neighbors (any move from a landing
    tile ends there; blocked moves end on the landing tile itself)."""
    tiles = set(room.get("landing") or set())
    for (x, y) in list(tiles):
        for dx, dy in DIRS.values():
            U = (x + dx, y + dy)
            if 0 <= U[0] < MAP_SIZE and 0 <= U[1] < MAP_SIZE and room["tm"][U[1]][U[0]] not in (T_WALL, T_VOID):
                tiles.add(U)
    if not tiles:  # fallback: win-at-start edge case -> whole floor
        for y in range(MAP_SIZE):
            for x in range(MAP_SIZE):
                if room["tm"][y][x] not in (T_WALL, T_VOID):
                    tiles.add((x, y))
    return tiles


def prune_unreachable(plans):
    """Cut rooms (and exits) that can never be reached in the actual game.

    A room exit only fires if the player can actually STAND on its tile, and
    in a FREE room the crates are solid sprites that can wall off parts of the
    room -- so a state may be reachable in PuzzleScript but its room not in
    Bitsy.  We therefore BFS over (room, tile) states exactly like the Bitsy
    engine does (blocked move = stay put, exit tile = change room), then:
      * drop every room the BFS never visits (dead states / enclosed areas),
      * drop every exit on a tile the BFS never stands on (it could never
        fire; it only showed up as a phantom edge in the room-graph maps).
    Runs after win-room links are resolved, so cross-level edges count too.
    """
    all_rooms = {}
    for plan in plans:
        for rid, room in plan["rooms"].items():
            all_rooms[rid] = room
    start = (plans[0]["start_room"], plans[0]["player_b"])
    seen = {start}
    seen_rooms = {start[0]}
    fired = {}  # rid -> set of exit tiles that actually fired during the BFS
    q = deque([start])
    while q:
        rid, pos = q.popleft()
        room = all_rooms[rid]
        for dname, (dx, dy) in DIRS.items():
            t = (pos[0] + dx, pos[1] + dy)
            if not (0 <= t[0] < MAP_SIZE and 0 <= t[1] < MAP_SIZE):
                continue
            blocked = room["tm"][t[1]][t[0]] in (T_WALL, T_VOID) or t in room["sprites"]
            newpos = pos if blocked else t
            ext = None if room["ending"] else room["exits"].get(newpos)
            if ext is not None:
                fired.setdefault(rid, set()).add(newpos)
                nxt = (ext[0], ext[1])
            else:
                nxt = (rid, newpos)
            if nxt not in seen:
                seen.add(nxt)
                seen_rooms.add(nxt[0])
                q.append(nxt)

    stats = []
    for plan in plans:
        ex_before = sum(len(r["exits"]) for r in plan["rooms"].values())
        removed = []
        kept = {}
        ex_after = 0
        for rid, room in plan["rooms"].items():
            if rid not in seen_rooms:
                removed.append(rid)
                continue
            # keep only exits that actually fired (i.e. can fire in the game)
            keep_exits = {t: d for t, d in room["exits"].items() if t in fired.get(rid, set())}
            if len(keep_exits) != len(room["exits"]):
                keep_tiles = set(keep_exits)
                room["items"] = [it for it in room["items"] if it in keep_tiles]
                room["exits"] = keep_exits
            ex_after += len(room["exits"])
            kept[rid] = room
        plan["rooms"] = kept
        plan["win_rooms"] = [rid for rid in plan["win_rooms"] if rid in kept]
        stats.append({
            "level": plan["li"] + 1, "name": plan["lv"].name,
            "rooms_before": len(removed) + len(kept), "rooms_after": len(kept),
            "removed": removed,
            "exits_before": ex_before, "exits_after": ex_after,
        })
    return stats


def emit(model):
    parsed = [Level("Level %d" % (i + 1), g) for i, g in enumerate(model["levels"])]
    assets = build_assets(model)
    num_levels = len(parsed)
    counter = [0]
    plans = [plan_level(lv, li, num_levels, counter) for li, lv in enumerate(parsed)]

    # resolve win-room links to the next level's start room (as exits on every
    # floor tile, so any keypress in a won level advances to the next level)
    for li, plan in enumerate(plans):
        if li + 1 < num_levels:
            nxt = plans[li + 1]
            for rid, room in plan["rooms"].items():
                if room["link"] == "NEXT":
                    room["link"] = (nxt["start_room"], nxt["player_b"])
                    drid, dpos = room["link"]
                    for (x, y) in win_prop_tiles(room):
                        room["exits"][(x, y)] = (drid, dpos)

    # cut rooms/exits that can never be reached in the real game (crates as
    # solid sprites can wall off exit tiles inside a room); also keeps the
    # room-graph maps truthful, since they are built from the emitted exits
    prune_stats = prune_unreachable(plans)

    sprite_counter = [0]

    def next_sprite_id():
        sid = letters(sprite_counter[0])
        sprite_counter[0] += 1
        return sid

    item_counter = [0]  # item ids for the teapots (SPR and ITM ids are separate namespaces)

    # Decide each room's content (cat / teapot / empty) by a weighted pick from
    # tools/dialogue.txt. Cat names are assigned first so that <other-cat> can
    # always reference a cat that really exists in this game.
    dialog_templates = load_dialogue_templates()
    total_w = sum(w for w, _, _ in dialog_templates) or 1
    dialog_rng = random.Random("dialogue:%s" % (model.get("title", "")))
    name_rng = random.Random("catnames:%s" % (model.get("title", "")))
    col_rng = random.Random("catcolors:%s" % (model.get("title", "")))
    tea_rng = random.Random("teapots:%s" % (model.get("title", "")))
    other_rng = random.Random("othercat:%s" % (model.get("title", "")))
    cat_names = load_cat_names()
    shuffled = cat_names[:]
    name_rng.shuffle(shuffled)  # random order, still all different
    assigned = []  # cat names in emission order
    for plan in plans:
        for rid, room in plan["rooms"].items():
            pick = dialog_rng.randrange(total_w)
            acc = 0
            w, item, tpl = dialog_templates[-1]
            for cand in dialog_templates:
                acc += cand[0]
                if pick < acc:
                    w, item, tpl = cand
                    break
            room["dlg_tpl"] = tpl
            if item == "cat" and room.get("cat"):
                room["content"] = "cat"
                i = len(assigned)
                name = shuffled[i % len(shuffled)]
                if i >= len(shuffled):
                    name = "%s %s" % (name, roman(i // len(shuffled) + 2))
                room["cat_name"] = name
                room["cat_col"] = col_rng.choice(assets["cat_colors"])
                assigned.append(name)
            else:
                if room.get("cat"):
                    room["sprites"].remove(room["cat"])
                    room["cat"] = None
                if item == "teapot" and room.get("tea_cands"):
                    room["content"] = "teapot"
                    room["teapot"] = tea_rng.choice(room["tea_cands"])
                    room["tea_col"] = col_rng.choice(assets["cat_colors"])
                    room["tea_id"] = letters(item_counter[0])
                    item_counter[0] += 1
                else:
                    room["content"] = "none"  # weighted empty room (or no safe spot)
    assigned_names = assigned
    for plan in plans:
        for rid, room in plan["rooms"].items():
            if room.get("content") == "cat":
                others = [n for n in assigned_names if n != room["cat_name"]]
                pool = others or assigned_names
                other = other_rng.choice(pool) if pool else ""
                room["dlg_text"] = render_template(room["dlg_tpl"], {
                    "name": room["cat_name"],
                    "other-cat": other,
                    "title": model.get("title", ""),
                    "author": model.get("author", ""),
                })
            elif room.get("content") == "teapot":
                room["dlg_text"] = render_template(room["dlg_tpl"], {
                    "name": "tea",
                    "title": model.get("title", ""),
                    "author": model.get("author", ""),
                })
            else:
                room["dlg_text"] = ""

    # template stats for the start/win screens: counts of rooms, cat rooms, teapot rooms
    stats = {
        "rooms": sum(len(p["rooms"]) for p in plans),
        "cats": sum(1 for p in plans for r in p["rooms"].values() if r.get("content") == "cat"),
        "teapots": sum(1 for p in plans for r in p["rooms"].values() if r.get("content") == "teapot"),
    }

    out = []
    # multi-line title (start screen)
    out.append('"""')
    out.append(start_screen_text(model, stats))
    out.append('"""')
    out.append("")
    out.append("# BITSY VERSION 8.15")
    out.append("")
    out.append("! VER_MAJ 8")
    out.append("! VER_MIN 15")
    out.append("! ROOM_FORMAT 1")
    out.append("! DLG_COMPAT 0")
    out.append("! TXT_MODE 0")
    out.append("")
    out.append("PAL 0")
    for (r, g_, b) in assets["palette"]:
        out.append("%d,%d,%d" % (r, g_, b))
    out.append("NAME ps palette")
    out.append("")

    room_dump = {}
    for plan in plans:
        lv = plan["lv"]
        for rid, room in plan["rooms"].items():
            S = room["S"]
            props = []
            label = "free" if room["kind"] == "free" else "stand at (%d,%d)" % room["T"]
            crate_desc = ",".join("(%d,%d)" % c for c in sorted(S))
            props.append("NAME %s %s crates %s" % (lv.name, label, crate_desc))
            if room["ending"]:
                for (x, y) in sorted(win_prop_tiles(room)):
                    props.append("END win %d,%d" % (x, y))
            else:
                for (x, y), (drid, (dx, dy)) in room["exits"].items():
                    props.append("EXT %d,%d %s %d,%d" % (x, y, drid, dx, dy))
            if assets["blip"]:
                for (ix, iy) in room["items"]:
                    props.append("ITM P %d,%d" % (ix, iy))
            if room.get("teapot"):
                # items are placed via a room prop (ITM <id> <x>,<y>), not POS
                props.append("ITM %s %d,%d" % (room["tea_id"], room["teapot"][0], room["teapot"][1]))
            props.append("PAL 0")
            room_dump[rid] = {
                "kind": room["kind"], "T": room["T"], "level": plan["li"],
                "crates": [list(c) for c in room["crates"]],
                "sprites": [list(s) for s in room["sprites"]],
                "ending": room["ending"],
                "content": room.get("content", "none"),
                "cat_name": room.get("cat_name"),
                "teapot": list(room["teapot"]) if room.get("teapot") else None,
                "props": props,
                "tm_rows": ["".join(row) for row in room["tm"]],
            }
            out.append("ROOM %s" % rid)
            for row in room["tm"]:
                out.append(",".join(row))
            out.extend(props)
            out.append("")

    # tiles
    names = {T_FLOOR: "floor", T_WALL: "wall", T_VOID: "void (margin)", T_TARGET: "target", T_CRATE: "crate", T_CRATE_OT: "crate on target"}
    for tid in [T_VOID, T_WALL, T_FLOOR, T_TARGET, T_CRATE, T_CRATE_OT]:
        t = assets["tiles"][tid]
        out.append("TIL %s" % tid)
        out += t["art"]
        if t["wall"]:
            out.append("WAL true")
        out.append("COL %d" % t["col"])
        if "bgc" in t:
            out.append("BGC %s" % t["bgc"])
        out.append("NAME %s" % names[tid])
        out.append("")

    # avatar
    plan0 = plans[0]
    px, py = plan0["player_b"]
    out.append("SPR A")
    out += assets["sprites"]["player"]["art"]
    out.append("POS %s %d,%d" % (plan0["start_room"], px, py))
    out.append("BGC %s" % assets["sprites"]["player"]["bgc"])
    out.append("COL %d" % assets["sprites"]["player"]["col"])
    out.append("NAME player")
    out.append("")

    # crate sprites (crates in FREE rooms / non-adjacent crates in STAND rooms)
    # no BLIP here: bumping a crate is silent now, the push sound comes from
    # the invisible item on the walkable crate tile (see ITM P below)
    for plan in plans:
        lv = plan["lv"]
        for rid, room in plan["rooms"].items():
            for sp in room["sprites"]:
                if room.get("cat") and sp == room["cat"]:
                    continue  # the cat has its own SPR block below
                lc = (sp[0] - plan["ox"], sp[1] - plan["oy"])
                on_target = lc in lv.targets
                key = "crate_on_target" if on_target else "crate"
                sid = next_sprite_id()
                out.append("SPR %s" % sid)
                out += assets["sprites"][key]["art"]
                out.append("POS %s %d,%d" % (rid, sp[0], sp[1]))
                out.append("BGC %s" % assets["sprites"][key]["bgc"])
                out.append("COL %d" % assets["sprites"][key]["col"])
                out.append("NAME %s" % key.replace("_", " "))
                out.append("")

    # room contents (decided above): a cat sprite on its wall tile (bumping it
    # plays the meow BLIP 2 and shows its dialog), the original Bitsy teapot as
    # an item on a safe floor tile (stepping on it picks it up and shows its
    # dialog), or an empty room
    dlg_counter = [0]
    dlg_blocks = []
    for plan in plans:
        for rid, room in plan["rooms"].items():
            kind = room.get("content", "none")
            if kind == "none":
                continue
            dlg_id = "dlg%d" % dlg_counter[0]
            dlg_counter[0] += 1
            dlg_blocks.append((dlg_id, room["dlg_text"]))
            if kind == "cat":
                cx, cy = room["cat"]
                sid = next_sprite_id()
                out.append("SPR %s" % sid)
                out += CAT_ART
                out.append("POS %s %d,%d" % (rid, cx, cy))
                out.append("BGC *")
                out.append("BLIP %d" % MEOW_BLIP)
                out.append("DLG %s" % dlg_id)
                out.append("COL %d" % room["cat_col"])
                out.append("NAME %s" % room["cat_name"])
                out.append("")
            elif kind == "teapot":
                # the ITM block itself carries no POS; the room prop above places it
                out.append("ITM %s" % room["tea_id"])
                out += TEA_ART
                out.append("BGC *")
                out.append("DLG %s" % dlg_id)
                out.append("COL %d" % room["tea_col"])
                out.append("NAME tea")
                out.append("")

    # each room content's dialog (variant text computed above)
    for dlg_id, text in dlg_blocks:
        out.append("DLG %s" % dlg_id)
        out.append('"""')
        out.append(text)
        out.append('"""')
        out.append("")

    # the meow (standard Bitsy cat sound), separate from the push blip
    out.append("BLIP %d" % MEOW_BLIP)
    out.append("E5,B5,B5")
    out.append("ENV 40 99 4 185 138")
    out.append("BEAT 61 115")
    out.append("SQR P2")
    out.append("NAME meow")
    out.append("")

    # invisible item carrying the push sound: placed on every walkable crate
    # tile of every STAND room; stepping onto the tile = the push -> pickup
    # plays the blip and the exit still fires
    if assets["blip"]:
        out.append("ITM P")
        out += ["00000000"] * 8
        out.append("BGC *")
        out.append("BLIP 1")
        out.append("NAME push sound")
        out.append("")

    # sound: one simple blip (plays when bumping an unpushable-side crate)
    if assets["blip"]:
        out.append("BLIP 1")
        out.append("C5,G4,0")
        out.append("ENV 99 65 6 96 152")
        out.append("BEAT 95 0")
        out.append("SQR P4")
        out.append("NAME crate bump")
        out.append("")

    out.append("DLG win")
    out.append('"""')
    out.append(win_screen_text(model, stats))
    out.append('"""')
    out.append("NAME win dialog")
    out.append("")

    level_info = []
    for plan in plans:
        keys, trace = simulate_level(plan)
        level_info.append({
            "name": plan["lv"].name,
            "grid": plan["lv"].grid,
            "start_room": plan["start_room"],
            "win_rooms": plan["win_rooms"],
            "solution_pushes": plan["solution"],
            "solution_keys": keys,
            "trace": trace,
            "player_b": list(plan["player_b"]),
        })

    meta = {
        "title": model["title"], "author": model.get("author", ""),
        "wall_tile": T_WALL, "floor_tile": T_FLOOR, "target_tile": T_TARGET, "void_tile": T_VOID,
        "palette_size": len(assets["palette"]),
        "push_sound": bool(assets["blip"]),
        "builtin": model.get("builtin", False),
        "num_levels": num_levels,
        "prune": prune_stats,
    }
    return "\n".join(out) + "\n", level_info, room_dump, plans, meta


def main():
    global OUT_DIR
    if len(sys.argv) > 1:
        ps = parse_ps_file(sys.argv[1])
        model = model_from_ps(ps)
        model["builtin"] = False
        src = sys.argv[1]
        base = os.path.splitext(os.path.basename(src))[0]
        OUT_DIR = os.path.join(ROOT, "output", base)
    else:
        model = builtin_model()
        model["builtin"] = True
        src = "(built-in PuzzleScript default level)"
        OUT_DIR = os.path.join(ROOT, "output", "builtin")

    data, level_info, room_dump, plans, meta = emit(model)

    os.makedirs(OUT_DIR, exist_ok=True)
    # the generated game data file is named after the game itself, .bitsy
    slug = re.sub(r"[^a-z0-9]+", "_", model["title"].lower()).strip("_") or "game"
    bitsy_path = os.path.join(OUT_DIR, slug + ".bitsy")
    with open(bitsy_path, "w") as f:
        f.write(data)
    summary = {"rooms": room_dump, "levels": level_info, "num_rooms": len(room_dump), "meta": meta}
    with open(os.path.join(OUT_DIR, "summary.json"), "w") as f:
        json.dump(summary, f, indent=1)

    print("generator: %s" % INTRO_TEXT)
    print("source: %s" % src)
    print("game: %s by %s - %d level(s)" % (model["title"], model.get("author", "?"), len(model["levels"])))
    print("wrote %s (%d bytes, %d rooms)" % (bitsy_path, len(data), len(room_dump)))
    for i, li in enumerate(level_info):
        print("level %d %-10s start room %s, %d win room(s), pushes %s, keys %s"
              % (i + 1, li["name"], li["start_room"], len(li["win_rooms"]),
                 li["solution_pushes"], li["solution_keys"]))
    for ps in meta.get("prune", []):
        print("  level %d %-10s pruned %d unreachable room(s) + %d dead exit(s): rooms %d -> %d, exits %d -> %d"
              % (ps["level"], ps["name"], len(ps["removed"]),
                 ps["exits_before"] - ps["exits_after"],
                 ps["rooms_before"], ps["rooms_after"],
                 ps["exits_before"], ps["exits_after"]))


if __name__ == "__main__":
    main()
