"""Turns a drawing, or a phone photo of one, into walls. Only used when INK_MAP is set."""
import os
import numpy as np
from PIL import Image, ImageFilter, ImageOps

DETAIL = 3             # the photo is examined at up to 3x the grid's resolution
SMALL = 400            # longest side of the small copy used to find the paper's brightness
WIDEST_LINE = 1 / 16   # lines up to this share of the page are erased while looking for the paper
NEVER_PAPER = 0.4      # darker than this share of the brightest paper: solid ink, not a shadow
SPECK = 12             # marks and holes smaller than this many grid squares are removed

def load_ink_map(path, width, height, threshold):
    """Returns two arrays of shape (width, height): the walls (ink and empty margin), and the ink alone."""
    if not os.path.isfile(path):
        raise FileNotFoundError(f"INK_MAP not found: {path}")
    gray = read_gray(path)
    fit = min(width / gray.width, height / gray.height)
    fit_w = min(width, max(1, round(gray.width * fit)))
    fit_h = min(height, max(1, round(gray.height * fit)))
    detail = min(DETAIL, max(1, int(np.ceil(gray.width / fit_w - 0.01))))
    gray = gray.resize((fit_w * detail, fit_h * detail), Image.Resampling.BOX)

    paper, solid = study_paper(gray, threshold)
    dark = (np.asarray(gray, np.float32) < threshold * paper) | solid
    dark = remove_specks(dark, SPECK * detail ** 2)
    dark = ~remove_specks(~dark, SPECK * detail ** 2)            # pinholes in solid ink
    # a square is ink if any part of it is, so thin lines survive
    squares = dark.reshape(fit_h, detail, fit_w, detail).any(axis=(1, 3)).T

    left, top = (width - fit_w) // 2, (height - fit_h) // 2
    ink = np.zeros((width, height), bool)
    ink[left:left + fit_w, top:top + fit_h] = squares
    walls = np.ones((width, height), bool)
    walls[left:left + fit_w, top:top + fit_h] = squares
    return walls, ink

def read_gray(path):
    image = ImageOps.exif_transpose(Image.open(path))           # phones store "rotate me" as a note
    if "A" in image.getbands() or "transparency" in image.info:
        image = image.convert("RGBA")
        image = Image.alpha_composite(Image.new("RGBA", image.size, "white"), image)
    return image.convert("L")

def study_paper(gray, threshold):
    """For every pixel: how bright blank paper would be there (following shadows but not ink),
    and whether it lies in a big solid ink area."""
    shrink = min(1, SMALL / max(gray.size))
    small = gray.resize([max(1, round(side * shrink)) for side in gray.size], Image.Resampling.BOX)
    brightest = max(80.0, float(np.percentile(np.asarray(small), 99)))
    # brighten, then darken again: lines disappear, shadows keep their place
    reach = max(1, round(max(small.size) * WIDEST_LINE / 2))
    # the page is continued past its borders, or shadows would be misjudged there
    small = Image.fromarray(np.pad(np.asarray(small), 2 * reach, mode="edge"))
    for filter in [ImageFilter.MaxFilter(3)] * reach + [ImageFilter.MinFilter(3)] * reach:
        small = small.filter(filter)
    paper = np.asarray(small, np.float32)[2 * reach:-2 * reach, 2 * reach:-2 * reach]
    # big solid areas are still dark here: ignore them and their blurred rim, fill in from the paper around
    shade, big = paper, paper < NEVER_PAPER * brightest
    rim = Image.fromarray(big.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(5))
    paper = fill_unknown(shade, np.asarray(rim) == 0, brightest)
    # judged on the smooth small copy, so camera noise cannot punch holes into solid ink
    solid = Image.fromarray((big & (shade < threshold * paper)).astype(np.uint8) * 255)
    solid = solid.filter(ImageFilter.MinFilter(5))               # edges are left to the full picture
    paper = Image.fromarray(paper).resize(gray.size, Image.Resampling.BILINEAR)
    return np.asarray(paper), np.asarray(solid.resize(gray.size, Image.Resampling.NEAREST)) > 0

def fill_unknown(values, known, default):
    """Spread known values into the unknown area, one pixel per round."""
    values, known = np.where(known, values, 0).astype(np.float32), known.copy()
    if not known.any():
        return np.full_like(values, default)
    while not known.all():
        v, k = np.pad(values, 1), np.pad(known, 1).astype(np.float32)
        total = v[:-2, 1:-1] + v[2:, 1:-1] + v[1:-1, :-2] + v[1:-1, 2:]
        count = k[:-2, 1:-1] + k[2:, 1:-1] + k[1:-1, :-2] + k[1:-1, 2:]
        new = ~known & (count > 0)
        values[new] = total[new] / count[new]
        known |= new
    return values

def remove_specks(mask, smallest):
    """Drop connected groups of fewer than `smallest` pixels (touching corners count as connected)."""
    height, width = mask.shape
    # every horizontal run of pixels is one piece; positions count through rows one pixel longer than the image
    edges = np.diff(np.pad(mask, ((0, 0), (1, 1))).astype(np.int8), axis=1).ravel()
    start, stop = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)     # stop is one past the end
    if not len(start):
        return mask.copy()
    # runs in the next row that touch each run
    below = width + 1
    first = np.searchsorted(stop, start + below, side="left")
    last = np.searchsorted(start, stop + below, side="right")
    # diagonal contact must not reach past the next row's ends
    row = start // below
    first = np.maximum(first, np.searchsorted(start, (row + 1) * below, side="left"))
    last = np.minimum(last, np.searchsorted(start, (row + 2) * below, side="left"))
    touching = np.maximum(0, last - first)
    a = np.repeat(np.arange(len(start)), touching)
    b = np.arange(touching.sum()) + np.repeat(first - (np.cumsum(touching) - touching), touching)
    # every run ends up with the lowest number in its group
    group = np.arange(len(start))
    while True:
        low = np.minimum(group[a], group[b])
        before = group.copy()
        np.minimum.at(group, before[a], low)
        np.minimum.at(group, before[b], low)
        while not np.array_equal(group, group[group]):
            group = group[group]
        if np.array_equal(group, before):
            break
    small = np.bincount(group, weights=stop - start, minlength=len(start))[group] < smallest
    change = np.zeros(height * below + 1, np.int8)
    change[start[~small]] = 1
    change[stop[~small]] -= 1
    return np.cumsum(change, dtype=np.int8)[:-1].reshape(height, below)[:, :-1].astype(bool)

def save_preview(walls, path):
    """Black is wall, white is open."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.fromarray(np.where(walls.T, 0, 255).astype(np.uint8)).save(path)
