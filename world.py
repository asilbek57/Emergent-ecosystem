import random
import numpy as np
from cell import Cell
from settings import *
class World:
    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.cells = []
        self.food = []
        self.trail = np.zeros((width, height), dtype=np.float32)
        self.hotspots = [(random.randint(10, width - 10), random.randint(10, height - 10)) for _ in range(100)]
    def update_trail(self, decay=0.98, spread=0.2):
        neighbors = (np.roll(self.trail, 1, 0) + np.roll(self.trail, -1, 0) +
                    np.roll(self.trail, 1, 1) + np.roll(self.trail, -1, 1)) / 4
        self.trail = (self.trail * (1 - spread) + neighbors * spread) * decay

    def add_cell(self, cell):
        self.cells.append(cell)


    def random_population(self, num_cells):
        for _ in range(num_cells):
            x = random.randint(0, self.width - 1)
            y = random.randint(0, self.height - 1)
            cell = Cell(x, y, 1000)
            self.cells.append(cell)


    def update_all(self):
        newborns = []
        for cell in self.cells:
            cell.update()
            cell.act(self.food, self.trail)
            kid = cell.reproduce()
            if kid:
                newborns.append(kid)
        self.cells = [c for c in self.cells if c.is_alive] + newborns


    def spawn_food(self):
        hx, hy = random.choice(self.hotspots)
        fx = max(0, min(self.width - 1, int(random.gauss(hx, 4))))
        fy = max(0, min(self.height - 1, int(random.gauss(hy, 4))))
        self.food.append((fx, fy))

    def handle_eating(self):
        for i in range(len(self.food) - 1, -1, -1):
            fx, fy = self.food[i]
            eaten = False
            for cell in self.cells:
                if cell.gx == fx and cell.gy == fy:
                    self.trail[cell.gx, cell.gy] += 10
                    cell.energy += 50
                    eaten = True
                    break
            if eaten:
                self.food.pop(i)