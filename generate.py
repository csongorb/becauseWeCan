#!/usr/bin/env python3
"""
generate.py -- Recreate PuzzleScript tutorial levels as a Bitsy game.

How crate-pushing is faked in Bitsy (which has no scripting), using several
rooms per crate position so the crate can be accessed from all sides:

For every reachable sokoban STATE S (set of crate positions) there is a
FREE room: the player roams it freely; nothing happens when walking past or
standing next to a crate.  Each tile T next to a crate from which a push is
possible carries an exit to a STAND room (S,T) -- stepping onto T just means
"standing next to the crate" (the rooms look identical).  In the STAND room
the tile T itself carries the push exit: pressing INTO the crate is a blocked
move, the player stays on T, and the exit fires -> the player lands in the
room of the new state S' at the crate's old tile, while the crate sprite there
has moved one tile further.  Walking away from T in a STAND room exits back
to the FREE room, so normal sokoban behaviour (walk by / stand / leave /
push only when walking into the crate, from the correct side) is preserved.
Win states (all targets covered) get an ending on every floor tile, so the
level ends on the next keypress, like PuzzleScript's "all Target on Crate".

ADD MORE LEVELS: append PuzzleScript-style ASCII grids to LEVELS below and
re-run:  python3 generate.py && node build_html.js && node test/harness.js
Legend:  # wall   . floor   P player   * crate   O target   @ crate on target
"""

import json
import os
import sys
from collections import deque

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "out")

# --------------------------------------------------------------------------
# LEVELS -- PuzzleScript's default editor game ("My Game") level is tutorial
# level 1.  Add more levels here later; win rooms of level N link to the
# start room of level N+1 automatically.
# --------------------------------------------------------------------------
LEVELS = [
    {
        "name": "Tutorial 1",
        # PuzzleScript default editor game ("My Game"), first level:
        "grid": [
            "#########",
            "#.......#",
            "#.....@.#",
            "#.P.*.O.#",
            "#.......#",
            "#.......#",
            "#########",
        ],
    },
]

MAP_SIZE = 16          # Bitsy rooms are fixed 16x16
DIRS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}

# Bitsy drawing art (8x8, '1' = foreground pixel). Abstract is fine.
ART = {
    "wall": [
        "11111111", "11111111", "11111111", "11111111",
        "11111111", "11111111", "11111111", "11111111",
    ],
    "target": [
        "00000000",
        "00111100",
        "01100110",
        "01100110",
        "01100110",
        "00111100",
        "00000000",
        "00000000",
    ],
    "crate_on_target": [  # wall tile: parked crate on a target (blocks like a crate)
        "01111110",
        "11111111",
        "11011011",
        "11000011",
        "11011011",
        "11111111",
        "01111110",
        "00000000",
    ],
    "player": [
        "00111000",
        "01111100",
        "01111100",
        "11111111",
        "11111111",
        "01111110",
        "00100100",
        "01000010",
    ],
    "crate": [
        "01111110",
        "11111111",
        "11011011",
        "11111111",
        "11011011",
        "11111111",
        "01111110",
        "00000000",
    ],
}

# Bitsy palette (PuzzleScript-ish): 0 bg, 1 tile fg, 2 sprite fg,
# 3 wall, 4 player, 5 crate, 6 target
PALETTE = [
    (0, 176, 80),      # 0 background green
    (255, 255, 255),   # 1
    (255, 255, 255),   # 2
    (136, 88, 24),     # 3 wall brown
    (48, 48, 255),     # 4 player blue
    (255, 140, 0),     # 5 crate orange
    (0, 0, 160),       # 6 target dark blue
]

TILE_WALL = "1"
TILE_TARGET = "2"
TILE_CRATE_ON_TARGET = "3"


# --------------------------------------------------------------------------
# level parsing + sokoban state graph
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
        self.targets = set()      # 'O' and '@' cells
        self.parked = set()       # '@' cells: static crates on targets
        self.crates = []          # '*' cells: movable crates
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
                    self.parked.add((x, y))
                else:
                    raise ValueError("bad char %r in %s" % (ch, name))
        if not self.player:
            raise ValueError("no player in %s" % name)
        self.start_state = frozenset(self.crates)

    def grid_ch(self, x, y):
        return self.grid[y][x]

    def in_bounds(self, p):
        return 0 <= p[0] < self.w and 0 <= p[1] < self.h

    def blocked(self, p, state):
        """tiles a crate may not enter / a player may not stand on"""
        return (not self.in_bounds(p)) or p in self.walls or p in state or p in self.parked

    def pushes(self, state):
        """all valid pushes from a state: (crate, dir, push_from_tile, new_state)"""
        out = []
        for c in state:
            for dname, (dx, dy) in DIRS.items():
                p = (c[0] - dx, c[1] - dy)    # player stands here to push
                c2 = (c[0] + dx, c[1] + dy)   # crate moves here
                if self.blocked(p, state):
                    continue
                if self.blocked(c2, state):
                    continue
                out.append((c, dname, p, frozenset((state - {c}) | {c2})))
        return out

    def is_win(self, state):
        return self.targets <= (set(state) | self.parked)

    def build_graph(self):
        """BFS over push states; returns states, transitions, wins, solution"""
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
# room planning: FREE room per state + STAND room per push side
# --------------------------------------------------------------------------
def letters(n):
    """0->b, 1->c, ... 24->z, 25->aa ... (sprite ids; 'A' is the avatar)"""
    out = ""
    n += 1
    while n > 0:
        n, r = divmod(n - 1, 26)
        out = chr(ord("a") + r) + out
    return out


def plan_level(lv, li, num_levels):
    """Build the room registry for one level.

    Returns dict with:
      states, transitions, wins, solution, push_options, room_of, rooms,
      ox, oy, player_b, start_room
    rooms[rid] = {kind: 'free'|'stand', S, T, exits: {(x,y): (rid2, (x,y))},
                  ending: bool, link: (rid, (x,y))|None, crates: [bitsy pos]}
    """
    states, transitions, wins, solution = lv.build_graph()
    win_set = set(wins)
    ox = (MAP_SIZE - lv.w) // 2
    oy = (MAP_SIZE - lv.h) // 2

    def B(p):
        return (ox + p[0], oy + p[1])

    # push options per state (win states have none): push-from tile -> (crate, dir, newstate)
    push_options = {}
    for S in states:
        opts = {}
        if S not in win_set:
            for (c, dname, p, ns) in transitions[S]:
                if p not in opts:
                    opts[p] = (c, dname, ns)
                else:
                    print("warning: two pushes share push-from tile %s in %s; keeping first"
                          % (p, lv.name), file=sys.stderr)
        push_options[S] = opts

    # assign room ids
    room_of = {}
    counter = [0]

    def nid():
        r = str(counter[0])
        counter[0] += 1
        return r

    for S in states:
        room_of[("free", S, None)] = nid()
        for T in push_options[S]:
            room_of[("stand", S, T)] = nid()

    # shared tilemap for the whole level (crates are sprites, not tiles)
    tm = [[TILE_WALL] * MAP_SIZE for _ in range(MAP_SIZE)]
    for y in range(lv.h):
        for x in range(lv.w):
            ch = lv.grid_ch(x, y)
            bx, by = B((x, y))
            if ch == "#":
                tm[by][bx] = TILE_WALL
            elif ch == "O":
                tm[by][bx] = TILE_TARGET
            elif ch == "@":
                tm[by][bx] = TILE_CRATE_ON_TARGET
            else:  # '.', 'P', '*'
                tm[by][bx] = "0"

    def floor_tiles(S):
        """walkable, non-crate tiles (bitsy coords)"""
        out = []
        for y in range(MAP_SIZE):
            for x in range(MAP_SIZE):
                if tm[y][x] == TILE_WALL:
                    continue
                lp = (x - ox, y - oy)
                if lp in S:      # crate sprite sits here
                    continue
                out.append((x, y))
        return out

    rooms = {}

    def add_room(rid, kind, S, T):
        rooms[rid] = {"kind": kind, "S": S, "T": T, "exits": {},
                      "ending": False, "link": None, "crates": [B(c) for c in S]}

    for S in states:
        # ---- FREE room ----
        rid = room_of[("free", S, None)]
        add_room(rid, "free", S, None)
        if S in win_set:
            if li == num_levels - 1:
                rooms[rid]["ending"] = True
            else:
                rooms[rid]["link"] = "NEXT"  # resolved after all levels planned
        else:
            for T, (c, dname, ns) in push_options[S].items():
                rooms[rid]["exits"][B(T)] = (room_of[("stand", S, T)], B(T))
        # ---- STAND rooms ----
        for T, (c, dname, ns) in push_options[S].items():
            rid = room_of[("stand", S, T)]
            add_room(rid, "stand", S, T)
            # the push itself: exit on T -> new state room at the crate's old tile c
            # (if c is itself a push-from tile in the new state, land in that STAND
            # room so chained pushes work; otherwise land in the new FREE room)
            dest_tile = B(c)
            if any(B(t) == dest_tile for t in push_options.get(ns, {})):
                dest_room = room_of[("stand", ns, c)]
            else:
                dest_room = room_of[("free", ns, None)]
            rooms[rid]["exits"][B(T)] = (dest_room, dest_tile)
            # every other walkable tile routes back out (to STAND of that side, or FREE)
            for U in floor_tiles(S):
                if U == B(T):
                    continue
                lu = (U[0] - ox, U[1] - oy)
                if lu in push_options[S]:
                    rooms[rid]["exits"][U] = (room_of[("stand", S, lu)], U)
                else:
                    rooms[rid]["exits"][U] = (room_of[("free", S, None)], U)

    return {
        "lv": lv, "li": li, "states": states, "transitions": transitions,
        "wins": wins, "solution": solution, "push_options": push_options,
        "room_of": room_of, "rooms": rooms, "tm": tm, "ox": ox, "oy": oy,
        "B": B, "player_b": B(lv.player),
        "start_room": room_of[("free", lv.start_state, None)],
        "win_rooms": [room_of[("free", S, None)] for S in wins],
    }


def simulate_level(plan, max_keys=400):
    """Simulate the exact Bitsy room/exit semantics; BFS a keypress solution.
    Returns (keys, trace) where trace[i] = {key, room, player, ending}."""
    lv = plan["lv"]
    rooms = plan["rooms"]
    B = plan["B"]
    ox, oy = plan["ox"], plan["oy"]

    def state_of(rid):
        return rooms[rid]["S"]

    def walkable(p, S):
        lp = (p[0] - ox, p[1] - oy)
        return (0 <= lp[0] < lv.w and 0 <= lp[1] < lv.h and lp not in lv.walls
                and lp not in S and lp not in lv.parked)

    def press(rid, pos, dname):
        """returns (new_rid, new_pos, ended)"""
        dx, dy = DIRS[dname]
        S = state_of(rid)
        t = (pos[0] + dx, pos[1] + dy)
        newpos = pos if not walkable(t, S) else t
        room = rooms[rid]
        if room["ending"] or room["link"]:
            return (rid, newpos, True)   # win room: any keypress ends the level
        ext = room["exits"].get(newpos)
        if ext is not None:
            return (ext[0], ext[1], False)
        return (rid, newpos, False)

    start = (plan["start_room"], plan["player_b"])
    # BFS
    prev = {start: None}
    q = deque([start])
    goal = None
    while q:
        cur = q.popleft()
        rid, pos = cur
        if rooms[rid]["ending"] or rooms[rid]["link"]:
            # any keypress from here ends the level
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
    # replay for the trace
    trace = []
    rid, pos = start
    for k in keys:
        rid, pos, ended = press(rid, pos, k)
        trace.append({"key": k, "room": rid, "player": [pos[0], pos[1]],
                      "ending": ended})
    # final keypress triggers the ending in the win room
    rid, pos, ended = press(rid, pos, "up")
    trace.append({"key": "up", "room": rid, "player": [pos[0], pos[1]],
                  "ending": ended})
    return keys, trace


# --------------------------------------------------------------------------
# emission
# --------------------------------------------------------------------------
def emit(parsed):
    num_levels = len(parsed)
    plans = [plan_level(lv, li, num_levels) for li, lv in enumerate(parsed)]

    # resolve win-room links to the next level's start room
    for li, plan in enumerate(plans):
        if li + 1 < num_levels:
            nxt = plans[li + 1]
            for rid, room in plan["rooms"].items():
                if room["link"] == "NEXT":
                    room["link"] = (nxt["start_room"], nxt["player_b"])

    # sprite ids
    sprite_counter = [0]

    def next_sprite_id():
        sid = letters(sprite_counter[0])
        sprite_counter[0] += 1
        return sid

    out = []
    out.append("PuzzleScript Tutorial - Bitsy (push the crate onto the dot!)")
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
    for (r, g_, b) in PALETTE:
        out.append("%d,%d,%d" % (r, g_, b))
    out.append("NAME puzzlescript green")
    out.append("")

    room_dump = {}
    for plan in plans:
        lv = plan["lv"]
        tm = plan["tm"]
        for rid, room in plan["rooms"].items():
            S = room["S"]
            props = []
            if room["kind"] == "free":
                label = "free"
            else:
                label = "stand at (%d,%d)" % room["T"]
            crate_desc = ",".join("(%d,%d)" % c for c in sorted(S))
            props.append("NAME %s %s crates %s" % (lv.name, label, crate_desc))
            if room["ending"]:
                for y in range(MAP_SIZE):
                    for x in range(MAP_SIZE):
                        if tm[y][x] != TILE_WALL:
                            props.append("END win %d,%d" % (x, y))
            elif room["link"]:
                drid, (dx, dy) = room["link"]
                for y in range(MAP_SIZE):
                    for x in range(MAP_SIZE):
                        if tm[y][x] != TILE_WALL:
                            props.append("EXT %d,%d %s %d,%d" % (x, y, drid, dx, dy))
            else:
                for (x, y), (drid, (dx, dy)) in room["exits"].items():
                    props.append("EXT %d,%d %s %d,%d" % (x, y, drid, dx, dy))
            props.append("PAL 0")
            room_dump[rid] = {
                "kind": room["kind"], "T": room["T"],
                "level": plan["li"],
                "crates": [list(c) for c in room["crates"]],
                "ending": room["ending"],
                "props": props,
                "tm_rows": ["".join(row) for row in tm],
            }
            # emit the ROOM block
            out.append("ROOM %s" % rid)
            for row in tm:
                out.append(",".join(row))
            out.extend(props)
            out.append("")

    # tiles
    out.append("TIL %s" % TILE_WALL)
    out += ART["wall"]
    out.append("WAL true")
    out.append("COL 3")
    out.append("NAME wall")
    out.append("")
    out.append("TIL %s" % TILE_TARGET)
    out += ART["target"]
    out.append("COL 6")
    out.append("NAME target")
    out.append("")
    out.append("TIL %s" % TILE_CRATE_ON_TARGET)
    out += ART["crate_on_target"]
    out.append("WAL true")
    out.append("COL 5")
    out.append("NAME crate on target")
    out.append("")

    # avatar in the first level's start (free) room
    plan0 = plans[0]
    px, py = plan0["player_b"]
    out.append("SPR A")
    out += ART["player"]
    out.append("POS %s %d,%d" % (plan0["start_room"], px, py))
    out.append("COL 4")
    out.append("NAME player")
    out.append("")

    # one crate sprite per room per crate
    for plan in plans:
        for rid, room in plan["rooms"].items():
            for c in room["crates"]:
                sid = next_sprite_id()
                out.append("SPR %s" % sid)
                out += ART["crate"]
                out.append("POS %s %d,%d" % (rid, c[0], c[1]))
                out.append("COL 5")
                out.append("NAME crate")
                out.append("")

    out.append("DLG win")
    out.append('"""')
    out.append("LEVEL COMPLETE!" if num_levels > 1 else "LEVEL 1 COMPLETE!")
    out.append("")
    out.append("You pushed the crate onto the target,")
    out.append("just like in the PuzzleScript tutorial.")
    out.append("")
    out.append("press any key to play again")
    out.append('"""')
    out.append("NAME win dialog")
    out.append("")

    level_info = []
    for plan in plans:
        keys, trace = simulate_level(plan)
        level_info.append({
            "name": plan["lv"].name,
            "start_room": plan["start_room"],
            "win_rooms": plan["win_rooms"],
            "solution_pushes": plan["solution"],
            "solution_keys": keys,
            "trace": trace,
            "player_b": list(plan["player_b"]),
        })

    return "\n".join(out) + "\n", level_info, room_dump, plans


def main():
    parsed = [Level(l["name"], l["grid"]) for l in LEVELS]
    data, level_info, room_dump, plans = emit(parsed)

    os.makedirs(OUT_DIR, exist_ok=True)
    txt_path = os.path.join(OUT_DIR, "puzzlebitsy.txt")
    with open(txt_path, "w") as f:
        f.write(data)

    summary = {
        "rooms": room_dump,
        "levels": level_info,
        "num_rooms": len(room_dump),
    }
    with open(os.path.join(OUT_DIR, "summary.json"), "w") as f:
        json.dump(summary, f, indent=1)

    print("wrote %s (%d bytes, %d rooms)" % (txt_path, len(data), len(room_dump)))
    for i, li in enumerate(level_info):
        print("level %d %-12s start room %s, %d win room(s), pushes %s, keys %s"
              % (i + 1, li["name"], li["start_room"], len(li["win_rooms"]),
                 li["solution_pushes"], li["solution_keys"]))
        if li["trace"]:
            for t in li["trace"]:
                print("    key=%-5s room=%-3s player=%s ending=%s"
                      % (t["key"], t["room"], t["player"], t.get("ending", False)))


if __name__ == "__main__":
    main()
