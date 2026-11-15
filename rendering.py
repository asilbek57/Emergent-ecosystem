import random
import math
import pygame
import numpy as np
from settings import WINDOW_WIDTH, WINDOW_HEIGHT
def food_drawing(screen, food, cell_size):
    food_size = 8 
    offset = (cell_size - food_size) // 2
    for fx, fy in food:
        pixel_x = fx * cell_size + offset
        pixel_y = fy * cell_size + offset
        pygame.draw.rect(screen, (242, 172, 232), (pixel_x, pixel_y, food_size, food_size))

def trail_drawing(screen, trail):
        #brightness clipped to 0-1 range
        v = np.clip(trail / 5, 0, 1)
        #square root to enhance contrast
        v = np.sqrt(v)        
        rgb = np.zeros((trail.shape[0], trail.shape[1], 3), dtype=np.uint8)
        #cyan - [120, 180, 255]
        #bright green - [53, 222, 98]
        #pink - [217, 91, 240]
        red = 217
        green = 91
        blue = 240
        #[...] is short for [:,:,:], all dimensions
        rgb[..., 0] = (v * red).astype(np.uint8)
        rgb[..., 1] = (v * green).astype(np.uint8)
        rgb[..., 2] = (v * blue).astype(np.uint8)
        surf = pygame.surfarray.make_surface(rgb)
        surf = pygame.transform.smoothscale(surf, (WINDOW_WIDTH, WINDOW_HEIGHT))
        screen.blit(surf, (0, 0))