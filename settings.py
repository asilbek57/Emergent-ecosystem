CELL_SIZE = 1
FOOD_SIZE = 0.5
POPULATION = 2000

WINDOW_WIDTH = 1920 #GRID_WIDTH * CELL_SIZE
WINDOW_HEIGHT = 1080 #GRID_HEIGHT * CELL_SIZE
GRID_WIDTH = WINDOW_WIDTH // CELL_SIZE
GRID_HEIGHT = WINDOW_HEIGHT // CELL_SIZE
FPS = 10
STEP = 3       # distance moved per tick, per speed point, 0.4 default
WANDER = 0.25     # random wobble of the heading per tick (radians), 0.25 default
MAX_TURN = 0.35   # fastest a cell can turn toward a target, 0.35 default
DEPOSIT = 1.0     # trail left behind each tick, 1.0 default
SENSOR_ANGLE = 0.6
SENSOR_DIST = 4.0
ROTATION_ANGLE = 0.2
