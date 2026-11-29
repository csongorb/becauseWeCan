#!/usr/bin/env python3
"""gen_collision.py -- build a tiny game from the user's collision scenario:

    #####
    #...#
    #.pc#     p = player, c = crate (right of p), c = crate (below p)
    #.c.#
    #...#
    #####

The player's tile is the push-from tile for TWO pushes (crate right -> push
right; crate below -> push down).  Writes test/fixtures/collision/collision.bitsy +
summary.json for test/collision_test.js.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import generate as G

GRID = [
    "######",
    "#....#",
    "#.P*O#",   # P at (2,1), crate at (3,1) (right of player), target O at (4,1)
    "#.*..#",   # crate at (2,2) (below player)
    "#....#",
    "######",
]

full = ["11111"] * 5
objects = {
    "Background": G.PSObject("Background", ["green"], ["....."] * 5),
    "Wall": G.PSObject("Wall", ["brown"], full),
    "Target": G.PSObject("Target", ["darkblue"], [".....", ".000.", ".0.0.", ".000.", "....."]),
    "Player": G.PSObject("Player", ["blue"], ["..0..", ".000.", "00000", ".000.", "..0.."]),
    "Crate": G.PSObject("Crate", ["orange"], ["00000", "0...0", "0.0.0", "0...0", "00000"]),
}
model = {
    "title": "collision test", "author": "test", "homepage": "",
    "objects": objects,
    "levels": [GRID],
    "bg_name": "Background", "wall_name": "Wall", "target_name": "Target",
    "player_name": "Player", "crate_name": "Crate",
    "crate_move_sound": False, "builtin": False,
}

data, level_info, room_dump, plans, meta = G.emit(model)
out = os.path.join(ROOT, "test", "fixtures", "collision")
os.makedirs(out, exist_ok=True)
with open(os.path.join(out, "collision.bitsy"), "w") as f:
    f.write(data)
with open(os.path.join(out, "summary.json"), "w") as f:
    json.dump({"rooms": room_dump, "levels": level_info, "num_rooms": len(room_dump), "meta": meta}, f, indent=1)
print("collision test level: rooms=%d keys=%s" % (len(room_dump), level_info[0]["solution_keys"]))
