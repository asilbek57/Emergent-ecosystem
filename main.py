import os
import pygame
import sys
import time

import cell
from settings import *
from world import World
from rendering import food_drawing, trail_drawing, art_drawing, ink_picture

def save_screenshot(screen):
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), SCREENSHOT_DIR)
    os.makedirs(folder, exist_ok=True)
    name = time.strftime("art_%Y-%m-%d_%H-%M-%S") + f"_{time.time_ns() // 1_000_000 % 1000:03}.png"
    path = os.path.join(folder, name)
    pygame.image.save(screen, path)
    print("saved", path)

def load_walls():
    """Reads INK_MAP and saves a preview. Returns the walls, and the ink alone for drawing."""
    from ink_map import load_ink_map, save_preview      # needs Pillow, so only loaded when used
    here = os.path.dirname(os.path.abspath(__file__))
    walls, ink = load_ink_map(os.path.join(here, INK_MAP), GRID_WIDTH, GRID_HEIGHT, INK_THRESHOLD)
    name = os.path.splitext(os.path.basename(INK_MAP))[0]
    preview = os.path.join(here, SCREENSHOT_DIR, name + "_walls.png")
    save_preview(walls, preview)
    print("walls preview (black is wall):", preview)
    return walls, ink

def run_game():
    pygame.init()
    if ART_START not in ("random", "circle"):
        raise ValueError('ART_START must be "random" or "circle"')
    walls, ink = load_walls() if INK_MAP else (None, None)
    world = World(GRID_WIDTH, GRID_HEIGHT, art=ART_MODE, walls=walls)
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    pygame.display.set_caption("Emergent Ecosystem")

    ink_layer = ink_picture(ink, screen.get_size()) if INK_MAP else None

    tick_count = 0
    clock = pygame.time.Clock()

    if not ART_MODE:
        world.random_population(POPULATION)
    elif ART_START == "circle":
        world.circle_population(ART_POPULATION)
    else:
        world.random_population(ART_POPULATION)
    running = True
    if tick_count % 50 == 0 and world.count:
        print(world.x.max(), world.y.max(), world.x.min(), world.y.min())
    while running:
        screenshot = False
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif ART_MODE and event.type == pygame.KEYDOWN and event.key == pygame.K_s:
                screenshot = True

        tick_count += 1
        world.update_all()
        world.handle_eating()
        if ART_MODE:
            world.cap_trail()

        if tick_count % 2 == 0:
            world.spawn_food()

        screen.fill((0, 0, 0)) #background
    
        if ART_MODE:
            art_drawing(screen, world.trail)
        else:
            trail_drawing(screen, world.trail)
        if ink_layer:
            screen.blit(ink_layer, (0, 0))
        world.update_trail()

        #food_drawing(screen, world.food, CELL_SIZE)
        
        #for cell in world.cells:
            #cell.draw(screen, CELL_SIZE)

        if screenshot:
            save_screenshot(screen)
        pygame.display.flip()
        clock.tick(FPS)
        clock.get_fps()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    run_game()