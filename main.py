import pygame
import sys

import cell
from settings import *
from world import World
from rendering import food_drawing, trail_drawing

def run_game():
    pygame.init()
    world = World(GRID_WIDTH, GRID_HEIGHT)
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    pygame.display.set_caption("Emergent Ecosystem")

    tick_count = 0
    clock = pygame.time.Clock()

    world.random_population(POPULATION)
    running = True
    if tick_count % 50 == 0 and world.cells:
        print(max(c.x for c in world.cells), max(c.y for c in world.cells),
            min(c.x for c in world.cells), min(c.y for c in world.cells))
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                
        tick_count += 1
        world.update_all()
        world.handle_eating()

        if tick_count % 2 == 0:
            world.spawn_food()

        screen.fill((0, 0, 0)) #background
    
        trail_drawing(screen, world.trail)
        world.update_trail()

        #food_drawing(screen, world.food, CELL_SIZE)
        
        #for cell in world.cells:
            #cell.draw(screen, CELL_SIZE)

        pygame.display.flip()
        clock.tick(FPS)
        clock.get_fps()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    run_game()