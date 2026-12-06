import random
import math
import pygame
from settings import *
from genome import Genome
class Cell:
    def __init__(self, x, y, energy, age=0, is_alive=True):
        if not isinstance(age, int) or not isinstance(is_alive, bool) or not isinstance(x, int) or not isinstance(y, int):
            raise ValueError("Invalid inputs for the Cell attributes")
        self.x = x
        self.y = y
        self.energy = energy
        self.age = age
        self.is_alive = is_alive
        self.genome = Genome()
        self.x = float(x)                                   
        self.y = float(y)
        self.heading = random.uniform(0, 2 * math.pi)

    @property
    def gx(self):
        return int(self.x)

    @property
    def gy(self):
        return int(self.y)

    def steer_toward(self, angle):
    # shortest signed angle difference, limited to MAX_TURN
        diff = (angle - self.heading + math.pi) % (2 * math.pi) - math.pi
        self.heading += max(-MAX_TURN, min(MAX_TURN, diff))

    def nearest_food(self, food_list):
        best, best_d = None, self.genome.vision
        for fx, fy in food_list:
            d = math.hypot(fx - self.x, fy - self.y)
            if d <= best_d:
                best, best_d = (fx, fy), d
        return best

    def move_forward(self):
        step = STEP * self.genome.speed
        self.x += math.cos(self.heading) * step
        self.y += math.sin(self.heading) * step
        if self.x < 0 or self.x > GRID_WIDTH - 1: # bounce off walls
            self.heading = math.pi - self.heading
            self.x = max(0.0, min(GRID_WIDTH - 1.0, self.x))
        if self.y < 0 or self.y > GRID_HEIGHT - 1:
            self.heading = -self.heading
            self.y = max(0.0, min(GRID_HEIGHT - 1.0, self.y))

    def sense(self, trail, offset): #offset is angle
        a = self.heading + offset
        sx = int(self.x + math.cos(a) * SENSOR_DIST)
        sy = int(self.y + math.sin(a) * SENSOR_DIST)
        if 0 <sx < GRID_WIDTH and 0 < sy < GRID_HEIGHT:
            return trail[sx, sy]
        return 0.0 # meaning nothing there

    def follow_trail(self, trail):
        f = self.sense(trail, 0)
        fl = self.sense(trail, -SENSOR_ANGLE)
        fr = self.sense(trail, SENSOR_ANGLE)

        if f > fl and f > fr:
            return #keeps going straight
        elif f < fl and f < fr:
            if fl > fr:
                self.heading -= ROTATION_ANGLE
            elif fr > fl:
                self.heading += ROTATION_ANGLE
            else:
                self.heading += random.choice([-ROTATION_ANGLE, ROTATION_ANGLE])
        elif fl > fr:
            self.heading -= ROTATION_ANGLE
        elif fr > fl:
            self.heading += ROTATION_ANGLE
        

    def act(self, food_list, trail):
        if not self.is_alive:
            return
        self.heading += random.uniform(-WANDER, WANDER)
        target = self.nearest_food(food_list)
        if target:
            self.steer_toward(math.atan2(target[1] + 0.5 - self.y, target[0] + 0.5 - self.x))
        else:
            self.follow_trail(trail)
        self.move_forward()
        trail[self.gx, self.gy] += DEPOSIT

    def update(self):
        if self.is_alive:
            self.age += 1
            self.energy -= 0.1
            if self.energy <= 0:
                self.is_alive = False
            elif self.age > 100000:
                self.is_alive = False

    def change_color(self):
        max_energy = 150
        ratio = max(0, min(1, self.energy / max_energy))
        r = int(ratio * 56)
        g = int(ratio * 207)
        b = int(ratio * 194)
        return (r, g, b)

    def draw(self, screen, cell_size):
        if self.is_alive:
            pixel_x = self.x * cell_size
            pixel_y = self.y * cell_size
            color = self.change_color()
            pygame.draw.rect(screen, color, (pixel_x, pixel_y, cell_size, cell_size))

    def reproduce(self):
        if self.is_alive and self.energy >= 150:
            self.energy //= 2
            
            kid = Cell(
                max(0, min(GRID_WIDTH - 1, self.gx + random.choice([-1, 0, 1]))),
                max(0, min(GRID_HEIGHT - 1, self.gy + random.choice([-1, 0, 1]))),
                self.energy
            )
            kid.genome = self.genome.inheritance()
            return kid
        return None

    def __str__(self):
        return f"Cell({self.x}, {self.y}, energy={self.energy}, age={self.age}, alive={self.is_alive})"
