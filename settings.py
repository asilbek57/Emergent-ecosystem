CELL_SIZE = 1
FOOD_SIZE = 0.5
POPULATION = 2000

WINDOW_WIDTH = 1920 #GRID_WIDTH * CELL_SIZE
WINDOW_HEIGHT = 1080 #GRID_HEIGHT * CELL_SIZE
GRID_WIDTH = WINDOW_WIDTH // CELL_SIZE
GRID_HEIGHT = WINDOW_HEIGHT // CELL_SIZE
FPS = 30
STEP = 1       # distance moved per tick, per speed point, 0.4 default
WANDER = 0.25     # random wobble of the heading per tick (radians), 0.25 default
MAX_TURN = 0.35   # fastest a cell can turn toward a target, 0.35 default
DEPOSIT = 1.0     # trail left behind each tick, 1.0 default
SENSOR_ANGLE = 0.6
SENSOR_DIST = 20.0
ROTATION_ANGLE = 0.6

ART_MODE = False         # True: glowing web instead of the ecosystem, uses the settings below
ART_POPULATION = 12000   # becomes about 96,000 within a few ticks
ART_START = "random"     # "random", or "circle": a disc of cells facing the center
TRAIL_CAP = 3            # strongest scent a square can hold
ART_COLORS = [(0.0, (0, 0, 0)), (0.35, (60, 14, 70)), (0.75, (255, 130, 50)), (1.0, (255, 243, 170))]   # trail strength (1 = cap) and color
SCREENSHOT_DIR = "screenshots"   # S key in art mode saves here

INK_MAP = ""              # "" is off; a picture such as "maps/map1.jpg" turns its ink into walls
INK_THRESHOLD = 0.6       # ink is darker than this share of the paper around it; higher catches fainter lines
