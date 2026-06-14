import os

#  CONSTANTS
SCREEN_W, SCREEN_H = 1000, 580
FPS           = 60
GRAVITY       = 0.75
GROUND_Y      = 440
MAX_LEVEL     = 20

BASE_HP       = 100
BASE_PUNCH    = 9
BASE_KICK     = 15
BLOCK_FACTOR  = 0.2
JUMP_VEL      = -17
MOVE_SPD      = 5
ATTACK_RANGE  = 120
ATK_FRAMES    = 22

#  COLOURS  (WCAG AA contrast on dark backgrounds)
WHITE   = (255, 255, 255)
BLACK   = (0,   0,   0)
RED     = (220, 50,  50)
GREEN   = (60,  200, 80)
BLUE    = (80,  140, 240)
YELLOW  = (255, 215, 0)
ORANGE  = (255, 140, 0)
PURPLE  = (170, 80,  240)
CYAN    = (0,   220, 220)
GRAY    = (120, 120, 120)
DARK    = (25,  25,  45)
GOLD    = (255, 200, 50)

#  PATHS
HERE   = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")