"""Ink maps: nothing may ever be on ink, and with INK_MAP off everything must equal commit 257e16e exactly.
Run: python tests/check_ink_map.py          add check names to run only those,
and --screenshots to also save screenshots/ink_normal.png and ink_art.png"""
import os
import random
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
import check_art_mode as helper          # also sets the dummy screen and the import path
import numpy as np
import pygame
from PIL import Image, ImageDraw, ImageFilter
import ink_map
import main
import rendering
import world as new
from settings import *

BEFORE = "257e16e"
TEST_MAP = os.path.join(helper.ROOT, "reference", "test_map.png")
TICKS = 1000

def need(ok, what):
    if not ok:
        raise AssertionError(what)

def nothing_on_ink(w, when):
    need(not w.walls[w.gx, w.gy].any(), f"{when}: a cell is on ink")
    need(not any(w.walls[f] for f in w.food), f"{when}: food is on ink")
    need(not w.trail.ravel()[w.ink_squares].any(), f"{when}: scent is on ink")

# ---- the real loop on the test map ----

def thousand_ticks(art, save):
    random.seed(11)
    walls, ink = ink_map.load_ink_map(TEST_MAP, GRID_WIDTH, GRID_HEIGHT, INK_THRESHOLD)
    w = new.World(GRID_WIDTH, GRID_HEIGHT, art=art, walls=walls)
    w.ink_squares = np.flatnonzero(walls)       # faster to look up than the whole map
    w.random_population(ART_POPULATION if art else POPULATION)
    nothing_on_ink(w, "start")
    for tick in range(1, TICKS + 1):            # same order as main.py
        w.update_all()
        w.handle_eating()
        if art:
            w.cap_trail()
        if tick % 2 == 0:
            w.spawn_food()
        nothing_on_ink(w, f"tick {tick}, before the blur")
        if tick == TICKS and save:
            pygame.init()
            screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
            (rendering.art_drawing if art else rendering.trail_drawing)(screen, w.trail)
            screen.blit(rendering.ink_picture(ink, screen.get_size()), (0, 0))
            folder = os.path.join(helper.ROOT, SCREENSHOT_DIR)
            os.makedirs(folder, exist_ok=True)
            pygame.image.save(screen, os.path.join(folder, "ink_art.png" if art else "ink_normal.png"))
        w.update_trail()
        nothing_on_ink(w, f"tick {tick}, after the blur")
    need(w.count > 0 and w.trail.max() > 0, "nobody left, so the run proves nothing")
    return f"{w.count} cells, {len(w.food)} food at the end"

def thousand_normal(save):
    return thousand_ticks(False, save)

def thousand_art(save):
    return thousand_ticks(True, save)

# ---- rules, one at a time ----

def small_world(walls, **cells):
    random.seed(5)
    w = new.World(*walls.shape, walls=walls)
    n = len(cells["x"])
    w.add_cells(**{**dict(angle=np.zeros(n), kind=np.zeros(n), energy=np.full(n, 100), age=np.zeros(n),
                          speed=np.ones(n), vision=np.full(n, 6)), **cells})
    return w

def path_check(save):
    """blocked() against plain geometry: does the line overlap the inside of any ink square?"""
    rng = np.random.default_rng(3)
    hits = 0
    for density in (0.002, 0.02, 0.1, 0.3):
        walls = rng.random((70, 50)) < density
        w = new.World(70, 50, walls=walls)
        opened = np.argwhere(~walls)
        a = opened[rng.integers(0, len(opened), 4000)] + rng.random((4000, 2))
        angle, length = rng.uniform(0, 7, 4000), rng.choice([0.5, 1, 3, 20, 60], 4000)
        b = a + np.stack([np.cos(angle), np.sin(angle)], 1) * length[:, None]
        ink = np.argwhere(walls)[None]
        d = (b - a)[:, None]
        t1, t2 = (ink - a[:, None]) / d, (ink + 1 - a[:, None]) / d
        enter = np.maximum(np.minimum(t1, t2).max(axis=2), 0)
        leave = np.minimum(np.maximum(t1, t2).min(axis=2), 1)
        truth = (enter < leave).any(axis=1)
        answer = w.blocked(a[:, 0], a[:, 1], b[:, 0], b[:, 1])
        need(np.array_equal(truth, answer), f"{(truth != answer).sum()} of 4000 lines wrong at ink density {density}")
        hits += truth.sum()
    return f"16000 lines, {hits} of them blocked"

def fast_cells_and_thin_lines(save):
    """Fast, breeding cells on one side of a one-square line never get to the other side."""
    column, row = np.mgrid[0:200, 0:120]
    for name, walls, left in (("straight", column == 100, column < 100),
                              ("diagonal", column == row + 40, column < row + 40)):
        for speed in (1, 7, 40):
            start = np.argwhere(left)[::20]
            n = len(start)
            w = small_world(walls, x=start[:, 0], y=start[:, 1], angle=np.linspace(0, 50, n),
                            speed=np.full(n, speed), energy=np.full(n, 1000))
            for _ in range(200):
                w.update_all()
                need(left[w.gx, w.gy].all(), f"{name} line: a cell of speed {speed} got through")

def hitting_ink(save):
    walls = np.zeros((60, 40), bool)
    walls[30] = True
    w = small_world(walls, x=np.full(500, 29.5), y=np.full(500, 20.5))
    w.move_forward()
    need((w.x == 29.5).all() and (w.y == 20.5).all(), "a blocked cell moved")
    need(len(np.unique(w.angle)) == 500 and np.ptp(w.angle) > 6, "the new direction is not random")

def sensors_and_hidden_food(save):
    walls = np.zeros((80, 60), bool)
    walls[30, 25:] = True                                   # thin line, sensor end lies well behind it
    w = small_world(walls, x=[25.5, 25.5], y=[30.5, 10.5])
    who = np.arange(2)
    need(w.sense(who, 0).tolist() == [new.INK_SMELL, 0], "a sensor overlooks a thin line")
    w.trail[45, 30] = 5
    need(w.sense(who, 0)[0] == new.INK_SMELL, "a sensor smells through ink")
    w.angle[0] = -0.3                                       # left sensor is clear of the line, the others are not
    w.follow_trail(np.array([0]), np.zeros(2))
    need(w.angle[0] < -0.3, "a cell does not turn away from ink")
    w.x[0], w.food = 28.5, [(32, 30)]
    need(w.nearest_food()[0] == -1, "food is seen through ink")
    w.food.append((26, 30))
    need(w.nearest_food()[0] == 1, "food on the same side is not seen")

def births_food_and_starts(save):
    walls = np.ones((60, 60), bool)
    walls[30, 30] = walls[31, 31] = walls[2, 2] = False     # two open squares touching only at a corner
    w = small_world(walls, x=np.full(300, 30.5), y=np.full(300, 30.5), energy=np.full(300, 400))
    w.reproduce()
    need(w.count == 600 and (w.gx == 30).all() and (w.gy == 30).all(), "a child was born in or across ink")
    w.hotspots = [(50, 10)]                                 # a food patch that is completely ink
    for _ in range(50):
        w.spawn_food()
    need(len(w.food) == 50 and not any(walls[f] for f in w.food), "food on ink")
    walls, _ = ink_map.load_ink_map(TEST_MAP, 480, 270, INK_THRESHOLD)
    w = new.World(480, 270, art=True, walls=walls)
    w.ink_squares = np.flatnonzero(walls)
    w.circle_population(5000)
    nothing_on_ink(w, "circle start")
    off = (w.angle - np.arctan2(135 - w.y, 240 - w.x) + np.pi) % (2 * np.pi) - np.pi
    need(np.abs(off).max() < 1e-9 and np.hypot(w.x - 240, w.y - 135).max() <= 0.46 * 270, "circle start is off")
    try:
        new.World(60, 60, walls=np.ones((60, 60), bool))
    except ValueError:
        return
    need(False, "a map without open space gives no error")

# ---- loading ----

def clean_picture(save):
    walls, ink = ink_map.load_ink_map(TEST_MAP, 1920, 1080, 0.6)
    truth = np.asarray(Image.open(TEST_MAP).convert("L")).T.repeat(2, 0).repeat(2, 1) < 128
    need(np.array_equal(walls, truth) and np.array_equal(ink, truth), "the test map is not read exactly")
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "sub", "preview.png")
        ink_map.save_preview(walls, path)
        need(np.array_equal(np.asarray(Image.open(path)) == 0, truth.T), "the preview is wrong")

def phone_photo(save):
    """Made-up photo: 4:3, stored sideways, uneven light, a hard shadow, noise, specks, thin lines, big solid shapes."""
    rng = np.random.default_rng(8)
    width, height = 4000, 3000
    drawing = Image.new("L", (width, height), 0)
    pen = ImageDraw.Draw(drawing)
    pen.line([(300, 300), (3700, 420)], fill=255, width=9)
    pen.line([(300, 2800), (1500, 2100), (3600, 2850)], fill=255, width=9)
    pen.ellipse((300, 800, 1400, 1900), fill=255)                   # solid, in the light
    pen.rectangle((2300, 700, 3600, 1900), fill=255)                # solid, half in the shadow
    line = np.asarray(drawing) > 0
    specks = Image.new("L", (width, height), 0)
    pen = ImageDraw.Draw(specks)
    spots = [(x, y) for x in range(1560, 2200, 100) for y in range(700, 1900, 150)]
    for x, y in spots:
        pen.ellipse((x - 3, y - 3, x + 3, y + 3), fill=255)
    column, row = np.arange(width)[None], np.arange(height)[:, None]
    light = 235 - 60 * column / width - 30 * row / height
    light = np.where(column + 0.3 * row > 3200, light * 0.6, light)
    picture = np.where(line | (np.asarray(specks) > 0), light * 0.35, light)
    picture = Image.fromarray(np.clip(picture, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5))
    picture = np.asarray(picture) + rng.normal(0, 6, (height, width))
    picture = Image.fromarray(np.clip(picture, 0, 255).astype(np.uint8))
    exif = Image.Exif()
    exif[274] = 6                                                   # "turn me a quarter to the right to view"
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "photo.jpg")
        picture.transpose(Image.Transpose.ROTATE_90).save(path, quality=85, exif=exif)
        walls, ink = ink_map.load_ink_map(path, 1920, 1080, 0.6)
    need(walls[:240].all() and walls[1680:].all() and not ink[:240].any() and not ink[1680:].any(),
         "the empty margin is not wall, or is drawn as ink")
    page = ink[240:1680]                                            # 1440x1080, proportions kept
    size = (1440, 1080)
    def shrink(mask, grow):
        small = Image.fromarray(mask.astype(np.uint8) * 255).resize(size, Image.Resampling.BOX)
        small = small.point(lambda v: 255 if v > (0 if grow else 254) else 0)
        return np.asarray(small.filter(ImageFilter.MaxFilter(5)) if grow else small).T > 0
    sure_ink, near_ink = shrink(line, False), shrink(line, True)
    missing = int((sure_ink & ~page).sum())
    false = int((page & ~near_ink).sum())
    need(missing == 0, f"{missing} squares of ink or solid black were read as paper")
    need(false == 0, f"{false} squares of blank paper, shadow or specks were read as ink")
    return f"{int(sure_ink.sum())} ink squares all found, {len(spots)} specks gone"

# ---- with INK_MAP off ----

def off_is_identical(save):
    need(INK_MAP == "", "INK_MAP is not off in settings.py")
    before = helper.load_before(BEFORE)
    for seed in (1, 2, 3):
        need(helper.same_world(before, seed, 300), f"world differs, seed {seed}")
    for art, start in ((False, "random"), (True, "random"), (True, "circle")):
        for module in (before["main"], main):
            module.ART_MODE, module.ART_START = art, start
        need(helper.play(before["main"], 60) == helper.play(main, 60), f"program differs, art {art}, start {start}")

def program_runs(save):
    with tempfile.TemporaryDirectory() as folder:
        main.SCREENSHOT_DIR, main.INK_MAP = folder, "reference/test_map.png"
        for main.ART_MODE in (False, True):
            frames, printed = helper.play(main, 5)
            need(len(frames) >= 5 and "test_map_walls.png" in printed, "the program does not run with a map")
            shown = pygame.image.load(os.path.join(folder, "test_map_walls.png"))
            need(shown.get_size() == (GRID_WIDTH, GRID_HEIGHT), "no preview")

CHECKS = [thousand_art, thousand_normal, off_is_identical, phone_photo, fast_cells_and_thin_lines, path_check,
          hitting_ink, sensors_and_hidden_food, births_food_and_starts, clean_picture, program_runs]

def run(job):
    check, save = job
    began = time.perf_counter()
    try:
        ok, detail = True, check(save) or ""
    except AssertionError as e:
        ok, detail = False, str(e)
    return ok, f"{check.__name__}: {'ok' if ok else 'FAILED'} {detail} ({time.perf_counter() - began:.0f}s)"

if __name__ == "__main__":
    good = True
    save = "--screenshots" in sys.argv
    names = [a for a in sys.argv[1:] if a != "--screenshots"]
    chosen = [check for check in CHECKS if not names or check.__name__ in names]
    if len(chosen) < len(names):
        sys.exit("unknown check name")
    with ProcessPoolExecutor(4) as pool:
        for ok, line in pool.map(run, [(check, save) for check in chosen]):
            good &= ok
            print(line, flush=True)
    print("ALL OK" if good else "PROBLEM FOUND")
    sys.exit(not good)
