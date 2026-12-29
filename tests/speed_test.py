"""Old against new speed. Run it alone: python tests/speed_test.py
Steady population with 100 food items, then a normal start (1000 energy: every cell becomes 8)."""
import os
import random
import time
os.environ["SDL_VIDEODRIVER"] = "dummy"
import numpy as np
import pygame
import old_version as old
import world as new
import rendering
from settings import *

def steady(version, n):
    random.seed(1)
    w = old.make_world(GRID_WIDTH, GRID_HEIGHT) if version == "old" else new.World(GRID_WIDTH, GRID_HEIGHT)
    w.random_population(n)
    if version == "old":
        for c in w.cells:
            c.energy = 90
    else:
        w.energy[:] = 90
    for _ in range(100):
        w.spawn_food()
    return w

def size(w):
    return len(w.cells) if hasattr(w, "cells") else w.count

if __name__ == "__main__":
    pygame.init()
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    print("steady population, median ms per tick")
    for n, ticks in ((500, 40), (5_000, 20), (50_000, 7)):
        for version in ("old", "new"):
            w = steady(version, n)
            draw = (old.rendering if version == "old" else rendering).trail_drawing
            rows = []
            for _ in range(ticks):
                marks = [time.perf_counter()]
                for part in (w.update_all, w.handle_eating, w.update_trail, lambda: draw(screen, w.trail)):
                    part()
                    marks.append(time.perf_counter())
                rows.append(np.diff(marks) * 1000)
            cells, eating, fade, drawing = np.median(rows, axis=0)
            print(f"{n:6} {version}: cells {cells:7.1f}  eating {eating:6.1f}  fade {fade:5.1f}  drawing {drawing:5.1f}  "
                  f"total {np.median(np.sum(rows, axis=1)):7.1f}   ({size(w)} cells at the end)", flush=True)
    print("normal start, total ms for the first 5 ticks, cells and eating only")
    for n in (500, 5_000, 50_000):
        for version in ("old", "new"):
            random.seed(1)
            w = old.make_world(GRID_WIDTH, GRID_HEIGHT) if version == "old" else new.World(GRID_WIDTH, GRID_HEIGHT)
            w.random_population(n)
            began = time.perf_counter()
            for _ in range(5):
                w.update_all()
                w.handle_eating()
            print(f"{n:6} {version}: {(time.perf_counter() - began) * 1000:8.1f}   ({size(w)} cells)", flush=True)
