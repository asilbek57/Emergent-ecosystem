import pygame
import numpy as np
from settings import WINDOW_WIDTH, WINDOW_HEIGHT, FOOD_SIZE
def food_drawing(screen, food, cell_size):
    offset = (cell_size - FOOD_SIZE) // 2
    for fx, fy in food:
        pixel_x = fx * cell_size + offset
        pixel_y = fy * cell_size + offset
        pygame.draw.rect(screen, (242, 172, 232), (pixel_x, pixel_y, FOOD_SIZE, FOOD_SIZE))

STRIP = 32   # trail columns colored at once, small enough to stay in the CPU cache

def trail_drawing(screen, trail):
        #cyan - [120, 180, 255]
        #bright green - [53, 222, 98]
        #pink - [217, 91, 240]
        red = 3
        green = 158
        blue = 255
        #one trail square per pixel: color the screen directly, no resizing needed
        direct = trail.shape == screen.get_size() and screen.get_bitsize() == 32
        surf = screen if direct else pygame.Surface(trail.shape, 0, 32)
        red_shift, green_shift, blue_shift, _ = surf.get_shifts()
        pixels = pygame.surfarray.pixels2d(surf)
        for start in range(0, trail.shape[0], STRIP):
            #brightness clipped to 0-1 range
            v = trail[start:start + STRIP] / 5
            np.clip(v, 0, 1, out=v)
            #square root to enhance contrast
            np.sqrt(v, out=v)
            color = (v * red).astype(np.uint32) << red_shift
            color |= (v * green).astype(np.uint32) << green_shift
            color |= (v * blue).astype(np.uint32) << blue_shift
            pixels[start:start + STRIP] = color
        del pixels   #unlocks the surface
        if not direct:
            screen.blit(pygame.transform.smoothscale(surf, screen.get_size()), (0, 0))
