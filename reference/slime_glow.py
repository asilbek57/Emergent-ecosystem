"""Slime trails with one or two species. Keys 1-4: styles, R: new seed, S: screenshot.
Needs: pip install pygame numpy numba
Run: python slime_glow.py            or with walls: python slime_glow.py my_ink_map.png
Ideas from Jeff Jones (2010) and Sebastian Lague's Slime-Simulation; code written separately."""
import numpy as np
from numba import njit, prange

W, H = 960, 540              # smaller = faster
AGENTS = 80_000              # more agents = finer webs

# FOLLOW[a][b]: +1 species a follows b's scent, -1 avoids it, 0 ignores it
BLUE, GREEN, FIRE = (20, 110, 255), (40, 255, 60), (255, 130, 70)
# angle/turn: degrees and radians, reach: pixels, one value per species
STYLES = {
    "veins": dict(follow=[[1]], angle=[45], reach=[9], turn=[0.8], deposit=0.03, fade=0.004,
                  start="random", colors=[FIRE], wall="circle"),
    "burst": dict(follow=[[1]], angle=[22], reach=[14], turn=[0.3], deposit=0.03, fade=0.003,
                  start="inward", colors=[FIRE], wall="circle"),
    "rivals": dict(follow=[[1, -1], [-1, 1]], angle=[45, 60], reach=[10, 15], turn=[2.0, 0.6],
                  deposit=0.25, fade=0.010, start="random", colors=[BLUE, GREEN], share=0.3),
    "chase": dict(follow=[[1, -1], [1, 0.3]], angle=[30, 30], reach=[12, 20], turn=[1.0, 1.0],
                  deposit=0.08, fade=0.008, start="random", colors=[BLUE, GREEN], share=0.3),
}
INK = None                   # set by: python slime_glow.py my_map.png
BLUR, SPEED = 0.15, 1.0

def make_walls(kind):
    """True = open, False = wall."""
    if INK is not None:
        return INK
    yy, xx = np.mgrid[0:H, 0:W]
    if kind == "circle":
        return (xx - W / 2) ** 2 + (yy - H / 2) ** 2 < (H * 0.47) ** 2
    return np.ones((H, W), np.bool_)

def start(style, seed):
    rng = np.random.default_rng(seed)
    ground = make_walls(style.get("wall"))
    cells = rng.choice(np.flatnonzero(ground), AGENTS)
    if style["start"] == "inward":                       # begin in a disc, face the centre
        yy, xx = np.mgrid[0:H, 0:W]
        disc = ground & ((xx - W / 2) ** 2 + (yy - H / 2) ** 2 < (H * 0.46) ** 2)
        cells = rng.choice(np.flatnonzero(disc), AGENTS)
    x, y = cells % W + rng.random(AGENTS), cells // W + rng.random(AGENTS)
    a = rng.random(AGENTS) * 2 * np.pi
    if style["start"] == "inward":
        a = np.arctan2(H / 2 - y, W / 2 - x)
    kind = (rng.random(AGENTS) < style.get("share", 0)).astype(np.int64)
    trail = np.zeros((len(style["follow"]), H, W), np.float32)
    return x, y, a, kind, trail, ground, rng

@njit(fastmath=True)
def smell(trail, ground, follow, k, x, y):
    cx, cy = int(np.floor(x)), int(np.floor(y))
    total = 0.0
    for j in range(cy - 1, cy + 2):
        for i in range(cx - 1, cx + 2):
            if i < 0 or j < 0 or i >= W or j >= H or not ground[j, i]:
                total -= 1.0                              # walls smell bad
            else:
                for s in range(trail.shape[0]):
                    total += follow[k, s] * trail[s, j, i]
    return total

@njit(parallel=True, fastmath=True)
def move(x, y, a, kind, trail, ground, follow, angle, reach, turn, dice1, dice2):
    for n in prange(len(x)):
        k = kind[n]
        SA, SO = angle[k], reach[k]
        f = smell(trail, ground, follow, k, x[n] + SO * np.cos(a[n]), y[n] + SO * np.sin(a[n]))
        l = smell(trail, ground, follow, k, x[n] + SO * np.cos(a[n] - SA), y[n] + SO * np.sin(a[n] - SA))
        r = smell(trail, ground, follow, k, x[n] + SO * np.cos(a[n] + SA), y[n] + SO * np.sin(a[n] + SA))
        dice = dice1[n]
        if f > l and f > r:
            pass
        elif f < l and f < r:
            a[n] += (dice - 0.5) * 2 * turn[k]
        elif l > r:
            a[n] -= dice * turn[k]
        elif r > l:
            a[n] += dice * turn[k]
        nx, ny = x[n] + SPEED * np.cos(a[n]), y[n] + SPEED * np.sin(a[n])
        if 0 <= nx < W and 0 <= ny < H and ground[int(ny), int(nx)]:
            x[n], y[n] = nx, ny
        else:
            a[n] = dice2[n] * 2 * np.pi          # hit a wall: new direction

@njit
def leave_scent(x, y, kind, trail, deposit):
    for n in range(len(x)):
        j, i, k = int(y[n]), int(x[n]), kind[n]
        trail[k, j, i] = min(1.0, trail[k, j, i] + deposit)

@njit(parallel=True, fastmath=True)
def blur_and_fade(trail, ground, fade):
    out = np.zeros_like(trail)
    for s in range(trail.shape[0]):
        for j in prange(H):
            for i in range(W):
                if ground[j, i]:
                    t = 0.0
                    for dj in range(-1, 2):
                        for di in range(-1, 2):
                            t += trail[s, min(H - 1, max(0, j + dj)), min(W - 1, max(0, i + di))]
                    v = trail[s, j, i] * (1 - BLUR) + t / 9 * BLUR - fade
                    out[s, j, i] = max(0.0, v)
    return out

def step(world, style):
    x, y, a, kind, trail, ground, rng = world
    move(x, y, a, kind, trail, ground, np.array(style["follow"], np.float64),
         np.radians(np.array(style["angle"], np.float64)),
         np.array(style["reach"], np.float64), np.array(style["turn"], np.float64),
         rng.random(AGENTS), rng.random(AGENTS))
    leave_scent(x, y, kind, trail, style.get("deposit", 0.25))
    return x, y, a, kind, blur_and_fade(trail, ground, style.get("fade", 0.01)), ground, rng

def picture(trail, style):
    """Turn scent into colour."""
    rgb = np.zeros((H, W, 3), np.float32)
    for t, c in zip(trail, style["colors"]):
        c = np.array(c, np.float32) / 255
        t = t[..., None]
        if len(trail) == 1:                              # dark purple -> colour -> pale yellow
            t = np.sqrt(np.minimum(1, t / (np.percentile(t, 99.5) + 1e-6)))
            stops = np.array([[0, 0, 0], [0.35, 0.08, 0.30], c, [1, 0.95, 0.6]], np.float32)
            rgb += np.stack([np.interp(t[..., 0], [0, 0.35, 0.75, 1], stops[:, j]) for j in range(3)], 2)
        else:
            rgb += c ** (2.2 - 1.4 * t) * t
    return (np.clip(rgb, 0, 1) * 255).astype(np.uint8)

if __name__ == "__main__":
    import sys
    import time
    import pygame
    pygame.init()
    screen = pygame.display.set_mode((W, H))
    if len(sys.argv) > 1:                                  # dark ink = wall, white = open
        page = pygame.transform.smoothscale(pygame.image.load(sys.argv[1]).convert(), (W, H))
        INK = pygame.surfarray.array3d(page).mean(axis=2).T > 128
    clock, names, i, seed, running = pygame.time.Clock(), list(STYLES), 0, 1, True
    world = start(STYLES[names[i]], seed)
    while running:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.KEYDOWN:
                if pygame.K_1 <= e.key < pygame.K_1 + len(names):
                    i = e.key - pygame.K_1
                    world = start(STYLES[names[i]], seed)
                elif e.key == pygame.K_r:
                    seed += 1
                    world = start(STYLES[names[i]], seed)
                elif e.key == pygame.K_s:
                    pygame.image.save(screen, f"slime_{names[i]}_{int(time.time())}.png")
        for _ in range(2):
            world = step(world, STYLES[names[i]])
        rgb = picture(world[4], STYLES[names[i]])
        pygame.surfarray.blit_array(screen, rgb.swapaxes(0, 1))
        pygame.display.set_caption(f"{names[i]}  seed {seed}  {clock.get_fps():.0f} fps")
        pygame.display.flip()
        clock.tick(60)
    pygame.quit()