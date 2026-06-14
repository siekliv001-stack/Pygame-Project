import pygame
from config import SCREEN_W

class Entity:
    """Base game-object. Provides position, velocity, and screen clamping."""

    def __init__(self, x: float, y: float, w: int, h: int):
        self.x, self.y   = float(x), float(y)
        self.w, self.h   = w, h
        self.vx, self.vy = 0.0, 0.0
        self.alive       = True

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), self.w, self.h)

    def clamp(self):
        self.x = max(0, min(self.x, SCREEN_W - self.w))

    def draw(self, surface: pygame.Surface):
        pass