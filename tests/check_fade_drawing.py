"""New trail fade and drawing against the original code. Run: python tests/check_fade_drawing.py"""
import os
import random
import sys
os.environ["SDL_VIDEODRIVER"] = "dummy"
import numpy as np
import pygame
import old_version as old
import rendering
import world as new
from settings import *

def check(name, good, detail=""):
    print(f"{name}: {'match' if good else 'MISMATCH'} {detail}", flush=True)
    return good

def fade(width, height, ticks):
    """Random scent added every tick, also on the edges, where scent wraps around."""
    rng = np.random.default_rng(width)
    a, b = old.make_world(width, height), new.World(width, height)
    worst = 0.0
    for _ in range(ticks):
        x, y = rng.integers(0, width, 500), rng.integers(0, height, 500)
        x[:50], x[50:100], y[100:150], y[150:200] = 0, width - 1, 0, height - 1
        amount = rng.choice([1.0, 10.0], 500)
        for w in (a, b):
            np.add.at(w.trail, (x, y), amount)
            w.update_trail()
        worst = max(worst, float(np.abs(a.trail - b.trail).max()))
    return check(f"fade {width}x{height}, {ticks} ticks", worst <= 1e-6 and b.trail.dtype == np.float32,
                 f"(biggest gap {worst:.1e})")

def same_picture(screen, trail):
    pictures = []
    for draw in (old.rendering.trail_drawing, rendering.trail_drawing):
        screen.fill((9, 9, 9))
        draw(screen, trail)
        pictures.append(pygame.surfarray.array3d(screen))
    different = int((pictures[0] != pictures[1]).any(axis=2).sum())
    return different == 0, f"({different} of {trail.size} pixels differ, {len(np.unique(pictures[0]))} brightness levels)"

def color_steps(shape):
    """Values just below, on and above every point where a color changes."""
    edges = np.concatenate([5 * (np.arange(n + 1) / n) ** 2 for n in (3, 158, 255)]).astype(np.float32)
    values = [edges]
    up = down = edges
    for _ in range(20):
        up, down = np.nextafter(up, np.float32(99)), np.nextafter(down, np.float32(0))
        values += [up, down]
    return np.resize(np.concatenate(values + [np.float32([0, 1e-40, 1e-20, 6, 1e6])]), shape)

if __name__ == "__main__":
    random.seed(1)
    pygame.init()
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    good = fade(GRID_WIDTH, GRID_HEIGHT, 60)
    for size in ((240, 135), (129, 40), (64, 50), (65, 50), (20, 30)):
        good &= fade(*size, 300)
    for name, shape in (("same size as window", (WINDOW_WIDTH, WINDOW_HEIGHT)), ("resized grid", (480, 270))):
        good &= check(f"drawing, {name}, color steps", *same_picture(screen, color_steps(shape)))
        w = new.World(*shape)
        w.random_population(1000)
        for tick in range(1, 101):
            w.update_all()
            w.handle_eating()
            w.spawn_food()
            w.update_trail()
            if tick in (1, 20, 100):
                good &= check(f"drawing, {name}, simulation tick {tick}", *same_picture(screen, w.trail))
    print("ALL MATCH" if good else "MISMATCH FOUND")
    sys.exit(not good)
