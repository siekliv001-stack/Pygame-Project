import pygame
from .asset_loader import AssetLoader
from config import YELLOW

class DamagePopup:
    def __init__(self, x: int, y: int, amount: int, col: tuple = YELLOW):
        self.x, self.y = float(x), float(y)
        self.amount    = amount
        self.col       = col
        self.life      = 50
        self._font     = AssetLoader.font(24, bold=True)

    def update(self):
        self.y    -= 1.4
        self.life -= 1

    def draw(self, surface: pygame.Surface):
        alpha = max(0, int(255 * self.life / 50))
        surf  = self._font.render(f"−{self.amount}", True, self.col)
        surf.set_alpha(alpha)
        surface.blit(surf, (int(self.x), int(self.y)))