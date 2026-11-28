#!/usr/bin/env python3
"""gen_collision.py -- build a tiny game from the user's collision scenario:

    #####
    #...#
    #.pc#     p = player, c = crate (right of p), c = crate (below p)
    #.c.#
    #...#
    #####

The player's tile is the push-from tile for TWO pushes (crate right -> push
right; crate below -> push down).  Writes out_collision/puzzlebitsy.txt +
summary.json for test/collision_test.js.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import generate as G

GRID = [
    "######",
    "#....#",
    "#.P*O#",   # P at (2,1), crate at (3,1) (right of player), target O at (4,1)
    "#.*..#",   # crate at (2,2) (below player)
    "#....#",
    "######",
]

parsed = [G.Level("collision", GRID)]
data, level_info, room_dump, plans = G.emit(parsed)
out = os.path.join(ROOT, "out_collision")
os.makedirs(out, exist_ok=True)
with open(os.path.join(out, "puzzlebitsy.txt"), "w") as f:
    f.write(data)
with open(os.path.join(out, "summary.json"), "w") as f:
    json.dump({"rooms": room_dump, "levels": level_info, "num_rooms": len(room_dump)}, f, indent=1)
print("collision test level: rooms=%d keys=%s" % (len(room_dump), level_info[0]["solution_keys"]))
