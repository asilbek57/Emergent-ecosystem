"""Art mode off must equal the code of commit 8b5419a exactly, both using the current settings; then each art mode feature is checked.
Run: python tests/check_art_mode.py"""
import contextlib
import hashlib
import io
import math
import os
import random
import subprocess
import sys
import tempfile
import types
os.environ["SDL_VIDEODRIVER"] = "dummy"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import numpy as np
import pygame
import main
import rendering
import world as new
from settings import *

BEFORE = "8b5419a"

def load_before(commit=BEFORE):
    """world, rendering and main as they were at a commit (by default before art mode), straight from git, with today's settings."""
    names, loaded = ("genome", "cell", "world", "rendering", "main"), {}
    current = {n: sys.modules.get(n) for n in names}
    for n in names:
        source = subprocess.run(["git", "show", f"{commit}:{n}.py"], cwd=ROOT, capture_output=True, check=True).stdout
        module = types.ModuleType(n)
        sys.modules[n] = module
        exec(compile(source, f"{commit}:{n}.py", "exec"), module.__dict__)
        loaded[n] = module
    for n, m in current.items():
        if m is None:
            del sys.modules[n]
        else:
            sys.modules[n] = m
    return loaded

def play(module, frames, press_s=()):
    """Run the real program from a fixed seed; returns a fingerprint of every frame."""
    random.seed(7)
    prints, flip = [], pygame.display.flip
    def counting_flip():
        prints.append(hashlib.md5(pygame.surfarray.array3d(pygame.display.get_surface()).tobytes()).hexdigest())
        if len(prints) in press_s:
            pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_s))
        if len(prints) == frames:
            pygame.event.post(pygame.event.Event(pygame.QUIT))
    pygame.display.flip = counting_flip
    try:
        with contextlib.redirect_stdout(io.StringIO()) as printed:
            module.run_game()
    except SystemExit:
        pass
    finally:
        pygame.display.flip = flip
    return prints, printed.getvalue()

def same_world(before, seed, ticks):
    worlds = []
    for module in (before["world"], new):
        random.seed(seed)
        w = module.World(480, 270)
        w.random_population(300)
        w.energy[:150] = 15                             # some starve within the run
        for tick in range(ticks):
            w.update_all()
            w.handle_eating()
            w.spawn_food()
            w.update_trail()
        worlds.append(w)
    a, b = worlds
    return (all(np.array_equal(getattr(a, n), getattr(b, n)) for n in a.PROPERTIES)
            and np.array_equal(a.trail, b.trail) and a.food == b.food)

if __name__ == "__main__":
    good = True
    def check(name, ok):
        global good
        good &= bool(ok)
        print(name + ":", "ok" if ok else "FAILED", flush=True)

    before = load_before()
    check("art mode is off by default", ART_MODE is False)
    for seed in (1, 2, 3):
        check(f"off: world identical after 400 ticks, seed {seed}", same_world(before, seed, 400))
    main.ART_MODE = False
    check("off: 60 frames of the real program identical", play(before["main"], 60) == play(main, 60))

    random.seed(1)
    w = new.World(GRID_WIDTH, GRID_HEIGHT, art=True)
    w.random_population(ART_POPULATION)
    capped = True
    counts = []
    for _ in range(6):
        w.update_all()
        w.handle_eating()
        w.cap_trail()
        capped &= w.trail.max() <= TRAIL_CAP
        w.update_trail()
        counts.append(w.count)
    print("cells per tick:", counts)
    check("12,000 cells become 96,000", counts[0] == 24_000 and counts[-1] == 96_000)
    check("trail never above the cap", capped)
    check("no energy lost", w.energy.sum() == 1000 * ART_POPULATION)

    w = new.World(GRID_WIDTH, GRID_HEIGHT, art=True)
    w.circle_population(5000)
    to_center = np.arctan2(GRID_HEIGHT / 2 - w.y, GRID_WIDTH / 2 - w.x)
    turn = (w.angle - to_center + math.pi) % (2 * math.pi) - math.pi
    distance = np.hypot(w.x - GRID_WIDTH / 2, w.y - GRID_HEIGHT / 2)
    check("circle start faces the center", np.abs(turn).max() < 1e-9 and distance.max() <= 0.46 * GRID_HEIGHT + 1e-9)

    pygame.init()
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    trail = np.zeros((WINDOW_WIDTH, WINDOW_HEIGHT), np.float32)
    for i, (strength, _) in enumerate(ART_COLORS):
        trail[i] = strength * TRAIL_CAP
    rendering.art_drawing(screen, trail)
    shown = [screen.get_at((i, 0))[:3] for i in range(len(ART_COLORS))]
    check("the four colors", all(abs(a - b) <= 1 for s, (_, c) in zip(shown, ART_COLORS) for a, b in zip(s, c)))

    with tempfile.TemporaryDirectory() as folder:
        main.SCREENSHOT_DIR = folder
        play(main, 4, press_s=(1, 2))
        check("S does nothing with art mode off", not os.listdir(folder))
        main.ART_MODE = True
        for main.ART_START in ("random", "circle"):
            already = len(os.listdir(folder))
            frames, _ = play(main, 4, press_s=(1, 2))
            files = sorted(os.listdir(folder))
            pictures = [pygame.surfarray.array3d(pygame.image.load(os.path.join(folder, f))) for f in files]
            saved = {hashlib.md5(p.tobytes()).hexdigest() for p in pictures}
            check(f"program runs and S saves the shown frame, start {main.ART_START}",
                  len(files) == already + 2 and set(frames[1:3]) <= saved)
    print("ALL OK" if good else "PROBLEM FOUND")
    sys.exit(not good)
