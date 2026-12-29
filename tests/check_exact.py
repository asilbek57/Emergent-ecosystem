"""Old and new version side by side: same start, same random numbers, compared after every tick.

The old code runs unmodified except that its cells read a frozen trail and their scent is
added after all have moved (the agreed smell-order change). Run: python tests/check_exact.py"""
import math
import random
import sys
import time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import old_version as old
import world as new
from settings import *

TOLERANCE = 1e-6

class SharedDice:
    """Replaces `random` inside the old cell code, handing out the numbers the new version gets."""
    def __init__(self, rng, n):
        self.wander = rng.uniform(-WANDER, WANDER, n)
        self.coin = rng.choice([-ROTATION_ANGLE, ROTATION_ANGLE], n)
        self.birth = rng.integers(-1, 2, (4, n))        # dx, dy, speed, vision
        self.birth_angle = rng.uniform(0, 2 * math.pi, n)
        self.cell, self.born, self.part = -1, 0, 0

    def uniform(self, low, high):
        if low < 0:                                     # start of a cell's turn
            self.cell += 1
            return float(self.wander[self.cell])
        return float(self.birth_angle[self.born])

    def choice(self, options):
        if len(options) == 2:
            return float(self.coin[self.cell])
        value = int(self.birth[self.part, self.born])
        self.part += 1
        if self.part == 4:
            self.part, self.born = 0, self.born + 1
        return value

class FrozenTrail:
    def __init__(self, trail):
        self.trail, self.deposits = trail, []
    def __getitem__(self, key):
        return self.trail[key]
    def __setitem__(self, key, value):
        self.deposits.append(key)

class Pair:
    def __init__(self, width, height, cells, food=(), seed=0):
        """cells: list of dicts with x, y, angle, energy, age, speed, vision"""
        self.rng = np.random.default_rng(seed)
        self.old, self.new = old.make_world(width, height), new.World(width, height)
        self.new.hotspots = self.old.hotspots
        self.old.food, self.new.food = list(food), list(food)
        for c in cells:
            o = old.cell.Cell(0, 0, c["energy"], age=int(c["age"]))
            o.x, o.y, o.heading = float(c["x"]), float(c["y"]), float(c["angle"])
            o.genome = old.genome.Genome(int(c["speed"]), int(c["vision"]))
            self.old.cells.append(o)
        self.new.add_cells(kind=np.arange(len(cells)) % 2,
                           **{k: [c[k] for c in cells] for k in ("x", "y", "angle", "energy", "age", "speed", "vision")})
        self.worst = {"x": 0.0, "y": 0.0, "angle": 0.0, "energy": 0.0, "trail": 0.0}
        self.births = self.deaths = self.eaten = self.shared_food = self.ticks = 0

    def tick(self, spawn=0):
        self.ticks += 1
        before = len(self.old.cells)
        dice = SharedDice(self.rng, before)
        old.cell.random = old.genome.random = dice
        real, self.old.trail = self.old.trail, FrozenTrail(self.old.trail)
        self.old.update_all()
        old.cell.random = old.genome.random = random    # real random again outside the tick
        for key in self.old.trail.deposits:
            real[key] += DEPOSIT
        self.old.trail = real
        self.births += dice.born
        self.deaths += before + dice.born - len(self.old.cells)

        self.new.dice_for_cells = lambda n: (dice.wander[:n], dice.coin[:n])
        self.new.dice_for_births = lambda n: (dice.birth[0, :n], dice.birth[1, :n], dice.birth_angle[:n],
                                              dice.birth[2, :n], dice.birth[3, :n])
        self.new.update_all()

        on_square = {}
        for c in self.old.cells:
            on_square[c.gx, c.gy] = on_square.get((c.gx, c.gy), 0) + 1
        self.shared_food += sum(on_square.get(f, 0) > 1 for f in self.old.food)
        food_before = len(self.old.food)
        self.old.handle_eating()
        self.new.handle_eating()
        self.eaten += food_before - len(self.old.food)
        for _ in range(spawn):
            state = random.getstate()
            self.old.spawn_food()
            random.setstate(state)
            self.new.spawn_food()
        self.old.update_trail()
        self.new.update_trail()
        self.compare()

    def compare(self):
        cells, w = self.old.cells, self.new
        def fail(what):
            raise AssertionError(f"tick {self.ticks}: {what}")
        if len(cells) != w.count:
            fail(f"cell count old {len(cells)} new {w.count}")
        for name in w.PROPERTIES:
            if len(getattr(w, name)) != w.count:
                fail(f"array {name} has the wrong length")
        if self.old.food != w.food:
            fail("food lists differ")
        for name, get in (("age", lambda c: c.age), ("speed", lambda c: c.genome.speed), ("vision", lambda c: c.genome.vision)):
            if [get(c) for c in cells] != getattr(w, name).tolist():
                fail(f"{name} differs")
        for name, a, b in (("x", [c.x for c in cells], w.x), ("y", [c.y for c in cells], w.y),
                           ("angle", [c.heading for c in cells], w.angle),
                           ("energy", [c.energy for c in cells], w.energy), ("trail", self.old.trail, w.trail)):
            gap = float(np.abs(np.asarray(a, dtype=np.float64) - b).max(initial=0))
            self.worst[name] = max(self.worst[name], gap)
            if not gap <= TOLERANCE:
                fail(f"{name} differs by {gap}")

def random_cells(rng, n, width, height, energy, mixed):
    return [dict(x=int(rng.integers(0, width)), y=int(rng.integers(0, height)), angle=rng.uniform(0, 2 * math.pi),
                 energy=rng.uniform(*energy) if mixed else 1000,
                 age=int(rng.choice([0, 99_900])) if mixed else 0,
                 speed=int(rng.integers(1, 5)) if mixed else 1,
                 vision=int(rng.integers(1, 16)) if mixed else 6) for _ in range(n)]

RUNS = [  # name, width, height, cells, energy range, mixed ages and genes, food per tick, ticks, seed
    ("real map and settings", GRID_WIDTH, GRID_HEIGHT, 100, None, False, 2, 200, 1),
    ("mixed, seed 2", 240, 135, 300, (1, 300), True, 2, 400, 2),
    ("mixed, seed 3", 240, 135, 300, (1, 300), True, 2, 400, 3),
    ("crowded small map", 60, 40, 300, (1, 100), True, 3, 400, 4),
    ("starving", 240, 135, 500, (1, 30), True, 0, 400, 5),
]

def long_run(spec):
    name, width, height, n, energy, mixed, spawn, ticks, seed = spec
    random.seed(seed)
    began = time.perf_counter()
    pair = Pair(width, height, random_cells(np.random.default_rng(seed), n, width, height, energy, mixed), seed=seed)
    problem = "match"
    try:
        for _ in range(ticks):
            pair.tick(spawn)
    except AssertionError as e:
        problem = f"MISMATCH {e}"
    worst = ", ".join(f"{k} {v:.1e}" for k, v in pair.worst.items())
    return problem == "match", (f"{name}: {problem} | {pair.ticks} ticks, {n} -> {pair.new.count} cells, {pair.births} births, "
        f"{pair.deaths} deaths, {pair.eaten} eaten, {pair.shared_food} foods with 2+ cells on them, "
        f"{time.perf_counter() - began:.0f}s\n    biggest gap: {worst}")

# ---- edge cases: compared with the old code, and against the outcome we expect ----

def cell(x, y, angle=0.0, energy=100, age=0, speed=1, vision=6):
    return dict(x=x, y=y, angle=angle, energy=energy, age=age, speed=speed, vision=vision)

def no_cells():
    p = Pair(60, 40, [], [(5, 5)])
    for _ in range(3):
        p.tick(1)
    assert p.new.count == 0 and len(p.new.food) == 4

def all_die_at_once():
    p = Pair(60, 40, [cell(i, i, energy=0.05) for i in range(20)] + [cell(9, 9, age=100_000)], [(5, 5)])
    p.tick()
    assert p.new.count == 0 and p.new.trail.sum() == 0
    p.tick()

def births_on_one_square():
    p = Pair(60, 40, [cell(20, 20, 1.0, energy=400) for _ in range(12)])
    p.tick()
    assert p.births == 12 and p.new.count == 24
    assert p.new.kind[12:].tolist() == p.new.kind[:12].tolist()     # children inherit kind
    squares = list(zip(p.new.gx[12:].tolist(), p.new.gy[12:].tolist()))
    assert len(set(squares)) < 12                                   # some children do share a square
    for _ in range(5):
        p.tick()

def two_foods_on_one_square():
    p = Pair(60, 40, [cell(23.4 - STEP, 20.5)], [(23, 20), (23, 20)])
    p.tick()
    assert p.eaten == 2 and abs(p.new.energy[0] - 199.9) < 1e-9

def two_cells_reach_same_food():
    for order in (1, -1):
        # one comes from the left, one from the right, both arrive in the same tick
        p = Pair(60, 40, [cell(23.4 - STEP, 20.5, 0.0), cell(23.4 + STEP, 20.5, math.pi)][::order], [(23, 20)])
        p.tick()
        assert p.shared_food == 1 and p.eaten == 1
        assert abs(p.new.energy[0] - 149.9) < 1e-9 and abs(p.new.energy[1] - 99.9) < 1e-9   # first in the list eats

def equally_near_foods():
    for foods in ([(23, 18), (23, 22)], [(23, 22), (23, 18)]):
        p = Pair(60, 40, [cell(20, 20)], foods)
        assert p.new.nearest_food()[0] == 1 and p.old.cells[0].nearest_food(foods) == foods[1]
        p.tick()

def screen_corners():
    corners = [(0, 0), (59, 0), (0, 39), (59, 39)]
    p = Pair(60, 40, [cell(x, y, a, energy=200, speed=s) for x, y in corners
                      for a in np.arange(0, 6.28, 0.4) for s in (1, 30)], corners)
    for _ in range(20):
        p.tick()
    assert p.new.x.min() >= 0 and p.new.x.max() <= 59 and p.new.y.min() >= 0 and p.new.y.max() <= 39

EDGE_CASES = [no_cells, all_die_at_once, births_on_one_square, two_foods_on_one_square,
              two_cells_reach_same_food, equally_near_foods, screen_corners]

if __name__ == "__main__":
    good = True
    random.seed(0)
    for case in EDGE_CASES:
        try:
            case()
            print("edge case", case.__name__, "match")
        except AssertionError as e:
            good = False
            print("edge case", case.__name__, "MISMATCH", e or "unexpected outcome")
    with ProcessPoolExecutor(5) as pool:
        for ok, line in pool.map(long_run, RUNS):
            good &= ok
            print(line, flush=True)
    print("ALL MATCH" if good else "MISMATCH FOUND")
    sys.exit(not good)
