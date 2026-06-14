import pygame
import random

class Particle:
    def __init__(self, x: int, y: int, col: tuple):
        self.x   = float(x)
        self.y   = float(y)
        self.vx  = random.uniform(-4, 4)
        self.vy  = random.uniform(-6, -1)
        self.col = col
        self.life = random.randint(15, 30)
        self.r   = random.randint(3, 7)

    def update(self):
        self.x   += self.vx
        self.vy  += 0.4
        self.y   += self.vy
        self.life -= 1
        self.r    = max(1, self.r - 1)

    def draw(self, surface: pygame.Surface):
        alpha = max(0, int(255 * self.life / 30))
        s = pygame.Surface((self.r * 2, self.r * 2), pygame.SRCALPHA)
        pygame.draw.circle(s, (*self.col, alpha), (self.r, self.r), self.r)
        surface.blit(s, (int(self.x) - self.r, int(self.y) - self.r))