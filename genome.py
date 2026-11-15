import random
class Genome:
    def __init__(self, speed=1, vision=6):
        self.speed = speed
        self.vision = vision

    def inheritance(self):
        child_speed = self.speed
        child_speed = child_speed + random.choice([-1, 0, 1])
        child_speed = max(1, child_speed)
        child_vision = self.vision
        child_vision = child_vision + random.choice([-1, 0, 1])
        child_vision = max(1, child_vision)
        return Genome(speed=child_speed, vision=child_vision)