import pygame
import numpy as np
from settings import WINDOW_WIDTH, WINDOW_HEIGHT, FOOD_SIZE, TRAIL_CAP, ART_COLORS
def food_drawing(screen, food, cell_size):
    offset = (cell_size - FOOD_SIZE) // 2
    for fx, fy in food:
        pixel_x = fx * cell_size + offset
        pixel_y = fy * cell_size + offset
        pygame.draw.rect(screen, (242, 172, 232), (pixel_x, pixel_y, FOOD_SIZE, FOOD_SIZE))

STRIP = 32   # trail columns colored at once, small enough to stay in the CPU cache

INK_COLOR = (222, 216, 202)   # soft off-white

def ink_picture(ink, size):
        """The ink lines as a picture that is see-through everywhere else, to lay over the trail."""
        surf = pygame.Surface(ink.shape, 0, 32)
        pixels = pygame.surfarray.pixels2d(surf)
        pixels[ink] = surf.map_rgb(INK_COLOR)
        del pixels   #unlocks the surface
        if ink.shape != tuple(size):
            surf = pygame.transform.scale(surf, size)
        surf.set_colorkey((0, 0, 0), pygame.RLEACCEL)
        return surf

def paint(screen, trail, color_strip):
        """Color the trail strip by strip. color_strip turns scent into pixel values."""
        #one trail square per pixel: color the screen directly, no resizing needed
        direct = trail.shape == screen.get_size() and screen.get_bitsize() == 32
        surf = screen if direct else pygame.Surface(trail.shape, 0, 32)
        shifts = surf.get_shifts()[:3]   #where red, green and blue sit inside a pixel
        pixels = pygame.surfarray.pixels2d(surf)
        for start in range(0, trail.shape[0], STRIP):
            pixels[start:start + STRIP] = color_strip(trail[start:start + STRIP], shifts)
        del pixels   #unlocks the surface
        if not direct:
            screen.blit(pygame.transform.smoothscale(surf, screen.get_size()), (0, 0))

def trail_drawing(screen, trail):
        #cyan - [120, 180, 255]
        #bright green - [53, 222, 98]
        #pink - [217, 91, 240]
        red = 3
        green = 158
        blue = 255
        def color_strip(strip, shifts):
            red_shift, green_shift, blue_shift = shifts
            #brightness clipped to 0-1 range
            v = strip / 5
            np.clip(v, 0, 1, out=v)
            #square root to enhance contrast
            np.sqrt(v, out=v)
            color = (v * red).astype(np.uint32) << red_shift
            color |= (v * green).astype(np.uint32) << green_shift
            color |= (v * blue).astype(np.uint32) << blue_shift
            return color
        paint(screen, trail, color_strip)

#art mode: a table with the color for 1024 steps of trail strength
_strength = np.linspace(0, 1, 1024)
ART_TABLE = np.stack([np.interp(_strength, [s for s, _ in ART_COLORS], [c[i] for _, c in ART_COLORS])
                      for i in range(3)], axis=1).round().astype(np.uint32)

def art_drawing(screen, trail):
        def color_strip(strip, shifts):
            step = np.minimum(strip * (1023 / TRAIL_CAP), 1023).astype(np.int32)
            table = ART_TABLE[:, 0] << shifts[0] | ART_TABLE[:, 1] << shifts[1] | ART_TABLE[:, 2] << shifts[2]
            return table[step]
        paint(screen, trail, color_strip)
