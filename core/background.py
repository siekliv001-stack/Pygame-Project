import pygame
from config import SCREEN_W, SCREEN_H, GROUND_Y
from .asset_loader import AssetLoader

class Background:
    """Loads the 3 arena images; each level picks one based on level index."""

    def __init__(self, paths: list):
        self.images = []
        for p in paths:
            try:
                img = AssetLoader.image(p, (SCREEN_W, SCREEN_H))
                fl  = img.copy()
                pygame.draw.rect(fl, (55, 35, 15),
                                 (0, GROUND_Y, SCREEN_W, SCREEN_H - GROUND_Y))
                pygame.draw.line(fl, (200, 170, 90),
                                 (0, GROUND_Y), (SCREEN_W, GROUND_Y), 3)
                self.images.append(fl)
            except Exception as e:
                print(f"[Background] {e}")

        if not self.images:
            s = pygame.Surface((SCREEN_W, SCREEN_H))
            s.fill(DARK)
            self.images.append(s)

    def get(self, level: int) -> pygame.Surface:
        return self.images[(level - 1) % len(self.images)]