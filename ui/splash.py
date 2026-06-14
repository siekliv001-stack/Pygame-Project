import pygame
import math
from core.asset_loader import AssetLoader
from config import *

class Splash:
    """Animated splash shown between levels or on defeat."""

    def __init__(self, title: str, subtitle: str,
                 title_col: tuple = YELLOW, duration: int = FPS * 3):
        self.title     = title
        self.subtitle  = subtitle
        self.title_col = title_col
        self.duration  = duration
        self.timer     = 0
        self.ft        = AssetLoader.font(72, bold=True)
        self.fs        = AssetLoader.font(28)
        self.fhint     = AssetLoader.font(18)

    def update(self) -> bool:
        """Returns True when splash has expired."""
        self.timer += 1
        return self.timer >= self.duration

    def draw(self, surface: pygame.Surface):
        ov = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        ov.fill((0, 0, 0, 170))
        surface.blit(ov, (0, 0))

        # Pulsing title
        scale = 1.0 + 0.04 * math.sin(self.timer * 0.15)
        ts    = self.ft.render(self.title, True, self.title_col)
        w2    = int(ts.get_width()  * scale)
        h2    = int(ts.get_height() * scale)
        ts    = pygame.transform.smoothscale(ts, (w2, h2))
        surface.blit(ts, (SCREEN_W // 2 - w2 // 2, SCREEN_H // 2 - 80))

        ss = self.fs.render(self.subtitle, True, WHITE)
        surface.blit(ss, (SCREEN_W // 2 - ss.get_width() // 2, SCREEN_H // 2 + 40))

        hint = self.fhint.render("Press  R  to continue", True, GRAY)
        surface.blit(hint, (SCREEN_W // 2 - hint.get_width() // 2, SCREEN_H // 2 + 80))