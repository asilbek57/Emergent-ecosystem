import math
import random
import numpy as np
from settings import *

START_SPEED = 1      # genes of the first generation
START_VISION = 6
MAX_PAIRS = 2_000_000   # most cell-food pairs compared at once, keeps memory bounded
STRIP = 64              # trail columns faded at once, small enough to stay in the CPU cache

class World:
    # one array per property; index i is the same cell in all of them
    PROPERTIES = {"x": np.float64, "y": np.float64, "angle": np.float64, "kind": np.int64,
                  "energy": np.float64, "age": np.int64, "speed": np.int64, "vision": np.int64}

    def __init__(self, width, height, art=False):
        self.art = art          # art mode: no energy loss, capped trail
        self.width = width
        self.height = height
        for name, dtype in self.PROPERTIES.items():
            setattr(self, name, np.zeros(0, dtype))
        self.food = []
        self.trail = np.zeros((width, height), dtype=np.float32)
        self.next_trail = np.zeros_like(self.trail)       # reused every tick instead of new arrays
        self.neighbors = np.zeros((min(STRIP, width), height), dtype=np.float32)
        self.hotspots = [(random.randint(10, width - 10), random.randint(10, height - 10)) for _ in range(100)]
        self.rng = np.random.default_rng(random.getrandbits(64))   # random.seed() still controls everything

    @property
    def count(self):
        return len(self.x)

    @property
    def gx(self):
        return self.x.astype(np.int64)

    @property
    def gy(self):
        return self.y.astype(np.int64)

    def update_trail(self, decay=0.98, spread=0.2):
        """Each square mixes with its 4 neighbors (edges wrap around), then everything fades."""
        for start in range(0, self.width, STRIP):
            stop = min(self.width, start + STRIP)
            if start > 0 and stop < self.width:
                block = self.trail[start - 1:stop + 1]      # the strip plus one column on each side
            else:
                block = self.trail[np.arange(start - 1, stop + 1) % self.width]
            here = block[1:-1]
            # same order of additions as the np.roll version, so results are identical
            neighbors = self.neighbors[:stop - start]
            np.add(block[:-2], block[2:], out=neighbors)
            neighbors[:, 1:] += here[:, :-1]
            neighbors[:, 0] += here[:, -1]
            neighbors[:, :-1] += here[:, 1:]
            neighbors[:, -1] += here[:, 0]
            neighbors /= 4
            neighbors *= spread
            result = self.next_trail[start:stop]
            np.multiply(here, 1 - spread, out=result)
            result += neighbors
            result *= decay
        self.trail, self.next_trail = self.next_trail, self.trail

    # ---- adding and removing cells: always all arrays together ----

    def add_cells(self, **new):
        """Append cells. Needs one equally long array for every property."""
        for name, dtype in self.PROPERTIES.items():
            setattr(self, name, np.concatenate([getattr(self, name), np.asarray(new[name], dtype)]))

    def keep_cells(self, mask):
        for name in self.PROPERTIES:
            setattr(self, name, getattr(self, name)[mask])

    def random_population(self, num_cells):
        self.add_cells(
            x=self.rng.integers(0, self.width, num_cells),
            y=self.rng.integers(0, self.height, num_cells),
            angle=self.rng.uniform(0, 2 * math.pi, num_cells),
            kind=np.zeros(num_cells),                 # stored and inherited, no effect yet
            energy=np.full(num_cells, 1000),
            age=np.zeros(num_cells),
            speed=np.full(num_cells, START_SPEED),
            vision=np.full(num_cells, START_VISION))

    def circle_population(self, num_cells):
        """Like random_population, but in a disc in the middle, everyone facing the center."""
        old_count = self.count
        self.random_population(num_cells)
        direction = self.rng.uniform(0, 2 * math.pi, num_cells)
        # the square root spreads cells evenly instead of crowding the middle
        distance = 0.46 * min(self.width, self.height) * np.sqrt(self.rng.random(num_cells))
        self.x[old_count:] = self.width / 2 + np.cos(direction) * distance
        self.y[old_count:] = self.height / 2 + np.sin(direction) * distance
        self.angle[old_count:] = direction + math.pi

    # ---- random numbers, kept apart so a test can supply its own ----

    def dice_for_cells(self, n):
        wander = self.rng.uniform(-WANDER, WANDER, n)
        coin = self.rng.choice([-ROTATION_ANGLE, ROTATION_ANGLE], n)
        return wander, coin

    def dice_for_births(self, n):
        dx, dy, speed_change, vision_change = self.rng.integers(-1, 2, (4, n))
        return dx, dy, self.rng.uniform(0, 2 * math.pi, n), speed_change, vision_change

    # ---- one tick ----

    def update_all(self):
        self.grow_older()
        self.steer()
        self.move_forward()
        np.add.at(self.trail, (self.gx, self.gy), DEPOSIT)   # add.at counts cells sharing a square
        self.reproduce()

    def grow_older(self):
        self.age += 1
        if not self.art:
            self.energy -= 0.1
        self.keep_cells((self.energy > 0) & (self.age <= 100000))

    def steer(self):
        wander, coin = self.dice_for_cells(self.count)
        self.angle += wander
        target = self.nearest_food()
        self.follow_trail(np.flatnonzero(target < 0), coin)
        self.steer_toward_food(np.flatnonzero(target >= 0), target)

    def nearest_food(self):
        """Index of the closest visible food for each cell, -1 if none. On a tie the newest food wins."""
        target = np.full(self.count, -1, dtype=np.int64)
        if not self.food or not self.count:
            return target
        food = np.array(self.food)
        by_x = np.argsort(food[:, 0])
        food_x = food[by_x, 0]
        # only food in the vertical strip a cell can see; the extra 1 is a rounding margin
        first = np.searchsorted(food_x, self.x - self.vision - 1, side="left")
        last = np.searchsorted(food_x, self.x + self.vision + 1, side="right")
        batch = max(1, MAX_PAIRS // len(food))
        for start in range(0, self.count, batch):
            lo, hi = first[start:start + batch], last[start:start + batch]
            sizes = hi - lo
            cell = np.repeat(np.arange(start, start + len(lo)), sizes)
            # positions lo..hi-1 for every cell, laid end to end
            position = np.arange(sizes.sum()) + np.repeat(lo - (np.cumsum(sizes) - sizes), sizes)
            item = by_x[position]
            distance = np.hypot(food[item, 0] - self.x[cell], food[item, 1] - self.y[cell])
            visible = distance <= self.vision[cell]
            cell, item, distance = cell[visible], item[visible], distance[visible]
            order = np.lexsort((-item, distance, cell))
            cells, best = np.unique(cell[order], return_index=True)
            target[cells] = item[order][best]
        return target

    def steer_toward_food(self, who, target):
        if not len(who):
            return
        food = np.array(self.food)[target[who]]
        wanted = np.arctan2(food[:, 1] + 0.5 - self.y[who], food[:, 0] + 0.5 - self.x[who])
        # shortest signed angle difference, limited to MAX_TURN
        diff = (wanted - self.angle[who] + math.pi) % (2 * math.pi) - math.pi
        self.angle[who] += np.clip(diff, -MAX_TURN, MAX_TURN)

    def sense(self, who, offset):
        a = self.angle[who] + offset
        sx = (self.x[who] + np.cos(a) * SENSOR_DIST).astype(np.int64)
        sy = (self.y[who] + np.sin(a) * SENSOR_DIST).astype(np.int64)
        inside = (0 < sx) & (sx < self.width) & (0 < sy) & (sy < self.height)
        smell = np.zeros(len(who), dtype=np.float32)        # 0 means nothing there
        smell[inside] = self.trail[sx[inside], sy[inside]]
        return smell

    def follow_trail(self, who, coin):
        f = self.sense(who, 0)
        fl = self.sense(who, -SENSOR_ANGLE)
        fr = self.sense(who, SENSOR_ANGLE)
        straight = (f > fl) & (f > fr)
        torn = (fl == fr) & (f < fl)                        # both sides equally better: flip a coin
        turn = np.where(fl > fr, -ROTATION_ANGLE, np.where(fr > fl, ROTATION_ANGLE, 0.0))
        turn = np.where(torn, coin[who], turn)
        self.angle[who] += np.where(straight, 0.0, turn)

    def move_forward(self):
        step = STEP * self.speed
        self.x += np.cos(self.angle) * step
        self.y += np.sin(self.angle) * step
        hit = (self.x < 0) | (self.x > self.width - 1)      # bounce off walls
        self.angle[hit] = math.pi - self.angle[hit]
        hit = (self.y < 0) | (self.y > self.height - 1)
        self.angle[hit] = -self.angle[hit]
        np.clip(self.x, 0.0, self.width - 1.0, out=self.x)
        np.clip(self.y, 0.0, self.height - 1.0, out=self.y)

    def reproduce(self):
        parents = np.flatnonzero(self.energy >= 150)
        if not len(parents):
            return
        dx, dy, angle, speed_change, vision_change = self.dice_for_births(len(parents))
        self.energy[parents] //= 2
        self.add_cells(                                     # children go last and first act next tick
            x=np.clip(self.gx[parents] + dx, 0, self.width - 1),
            y=np.clip(self.gy[parents] + dy, 0, self.height - 1),
            angle=angle,
            kind=self.kind[parents],
            energy=self.energy[parents],
            age=np.zeros(len(parents)),
            speed=np.maximum(1, self.speed[parents] + speed_change),
            vision=np.maximum(1, self.vision[parents] + vision_change))

    def cap_trail(self):
        np.minimum(self.trail, TRAIL_CAP, out=self.trail)

    def spawn_food(self):
        hx, hy = random.choice(self.hotspots)
        fx = max(0, min(self.width - 1, int(random.gauss(hx, 4))))
        fy = max(0, min(self.height - 1, int(random.gauss(hy, 4))))
        self.food.append((fx, fy))

    def handle_eating(self):
        """Each food goes to the first cell (lowest index) on its square; one cell can eat several."""
        if not self.food or not self.count:
            return
        food = np.array(self.food)
        food_square = food[:, 0] * self.height + food[:, 1]
        squares, first_cell = np.unique(self.gx * self.height + self.gy, return_index=True)
        spot = np.minimum(np.searchsorted(squares, food_square), len(squares) - 1)
        eaten = squares[spot] == food_square
        np.add.at(self.energy, first_cell[spot[eaten]], 50)
        np.add.at(self.trail, (food[eaten, 0], food[eaten, 1]), 10)
        self.food = [item for item, gone in zip(self.food, eaten) if not gone]
