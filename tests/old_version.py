"""Loads the original object-per-cell code straight from git, unmodified."""
import os
import subprocess
import sys
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
OLD_COMMIT = "60a3459"

def _load(name):
    source = subprocess.run(["git", "show", f"{OLD_COMMIT}:{name}.py"], cwd=ROOT,
                            capture_output=True, check=True).stdout
    module = types.ModuleType("old_" + name)
    exec(compile(source, f"{OLD_COMMIT}:{name}.py", "exec"), module.__dict__)
    return module

# the old files import each other by plain name, so lend them those names while loading
_before = {n: sys.modules.get(n) for n in ("genome", "cell")}
genome = sys.modules["genome"] = _load("genome")
cell = sys.modules["cell"] = _load("cell")
world = _load("world")
rendering = _load("rendering")
for _n, _m in _before.items():
    if _m is None:
        del sys.modules[_n]
    else:
        sys.modules[_n] = _m

def make_world(width, height):
    cell.GRID_WIDTH, cell.GRID_HEIGHT = width, height   # old cells read the size from settings
    return world.World(width, height)
