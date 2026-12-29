"""Untouched old version against the new one over many seeds, no drawing, capped at 10 minutes.

Uses a quarter-size map (480x270) with the real settings' cell density, so runs last long enough
to include the early boom, the starvation crash and the recovery. Run: python tests/compare_seeds.py"""
import multiprocessing as mp
import random
import time
import numpy as np
import old_version as old
import world as new

WIDTH, HEIGHT, CELLS, TICKS, SEEDS = 480, 270, 60, 2500, 20
CHECKPOINTS = (500, 1250, 1500, 2500)
CAP = 570                    # seconds, leaves room to stop within 10 minutes
WORKERS = 5
NAMES = ("cells", "mean energy", "mean speed", "mean vision", "food left", "total scent", "scent in top 1% squares")

def measure(w, is_old):
    if is_old:
        n = len(w.cells)
        energy, speed, vision = ([c.energy for c in w.cells], [c.genome.speed for c in w.cells],
                                 [c.genome.vision for c in w.cells])
    else:
        n, energy, speed, vision = w.count, w.energy, w.speed, w.vision
    total = float(w.trail.sum())
    top = np.sort(w.trail, axis=None)[-w.trail.size // 100:].sum() / total if total else 0.0
    return [n, *(float(np.mean(v)) if n else 0.0 for v in (energy, speed, vision)), len(w.food), total, float(top)]

def run(job):
    seed, is_old = job
    random.seed(seed)
    w = old.make_world(WIDTH, HEIGHT) if is_old else new.World(WIDTH, HEIGHT)
    w.random_population(CELLS)
    rows = []
    for tick in range(1, TICKS + 1):
        w.update_all()
        w.handle_eating()
        if tick % 2 == 0:
            w.spawn_food()
        w.update_trail()
        if tick in CHECKPOINTS:
            rows.append(measure(w, is_old))
    return seed, is_old, rows

if __name__ == "__main__":
    began = time.time()
    results = {}
    pool = mp.Pool(WORKERS)
    answers = pool.imap_unordered(run, [(s, v) for s in range(1, SEEDS + 1) for v in (True, False)])
    try:
        while len(results) < 2 * SEEDS:
            seed, is_old, rows = answers.next(timeout=max(0.1, CAP - (time.time() - began)))
            results[seed, is_old] = rows
    except mp.TimeoutError:
        print("time cap reached")
    pool.terminate()
    done = [s for s in range(1, SEEDS + 1) if (s, True) in results and (s, False) in results]
    print(f"{len(done)} of {SEEDS} seeds finished in {time.time() - began:.0f}s")
    if len(done) > 1:
        a = np.array([results[s, True] for s in done])
        b = np.array([results[s, False] for s in done])
        print("t = difference / its standard error; beyond about 2.7 is unusual by chance (1 in 100)")
        for i, tick in enumerate(CHECKPOINTS):
            for j, name in enumerate(NAMES):
                o, n = a[:, i, j], b[:, i, j]
                error = np.sqrt((o.var(ddof=1) + n.var(ddof=1)) / len(done))
                t = (n.mean() - o.mean()) / error if error else 0.0
                print(f"tick {tick:5} {name:24} old {o.mean():10.3f} +- {o.std(ddof=1):8.3f}   "
                      f"new {n.mean():10.3f} +- {n.std(ddof=1):8.3f}   t {t:5.2f}")
