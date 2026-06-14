import pygame
from config import *
from core.asset_loader import AssetLoader

class HUD:
    BAR_W = 330
    BAR_H = 26

    def __init__(self, level: int, round_secs: int = 90):
        self.level  = level
        self.timer  = FPS * round_secs
        self.big    = AssetLoader.font(30, bold=True)
        self.med    = AssetLoader.font(20)
        self.small  = AssetLoader.font(14)
        self.tiny   = AssetLoader.font(12)

    def update(self):
        self.timer = max(0, self.timer - 1)

    @property
    def seconds(self) -> int:
        return self.timer // FPS

    @property
    def time_up(self) -> bool:
        return self.timer == 0

    def _bar(self, surface, x, y, hp, max_hp, name, right_align=False):
        pct = max(0, hp / max_hp)
        bx  = x - self.BAR_W if right_align else x

        # BG + fill
        pygame.draw.rect(surface, DARK, (bx, y, self.BAR_W, self.BAR_H), border_radius=5)
        fill = int(self.BAR_W * pct)
        col  = GREEN if pct > 0.5 else (YELLOW if pct > 0.25 else RED)
        if fill > 0:
            pygame.draw.rect(surface, col, (bx, y, fill, self.BAR_H), border_radius=5)
        pygame.draw.rect(surface, WHITE, (bx, y, self.BAR_W, self.BAR_H), 2, border_radius=5)

        # HP text — accessibility: colour + numbers
        hp_txt = self.small.render(f"{hp} / {max_hp}", True, WHITE)
        surface.blit(hp_txt, (bx + 6, y + 5))

        # Name
        n  = self.med.render(name, True, WHITE)
        nx = bx - n.get_width() - 8 if right_align else bx + self.BAR_W + 8
        surface.blit(n, (nx, y + 2))

    def draw(self, surface, player: Fighter, enemy: Fighter):
        pad = 18
        self._bar(surface, pad, pad, player.hp, player.max_hp, player.name)
        self._bar(surface, SCREEN_W - pad, pad,
                  enemy.hp, enemy.max_hp, enemy.name, right_align=True)

        # Timer (centre top)
        t_col = RED if self.seconds <= 10 else WHITE
        t = self.big.render(str(self.seconds), True, t_col)
        surface.blit(t, (SCREEN_W // 2 - t.get_width() // 2, pad))

        # Level badge
        lv = self.big.render(f"LV {self.level}", True, GOLD)
        surface.blit(lv, (SCREEN_W // 2 - lv.get_width() // 2, pad + 38))

        # Controls hint bar — accessibility
        hint = "A/D Move  W Jump  F Punch  G Kick  S Block  |  ESC Pause  R Next/Retry"
        hs   = self.small.render(hint, True, GRAY)
        surface.blit(hs, (SCREEN_W // 2 - hs.get_width() // 2, SCREEN_H - 22))
