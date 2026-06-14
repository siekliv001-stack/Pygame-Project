import pygame
from config import *

from game.level_data import LEVEL_DATA
from core.asset_loader import AssetLoader

class LevelSelectScreen:
    #Shown at startup.  Player clicks a level button (1-20) to begin.


    COLS, ROWS = 5, 4
    BTN_W, BTN_H = 140, 60
    PAD = 20

    def __init__(self, max_unlocked: int = 1):
        self.max_unlocked = max_unlocked
        self.font_title   = AssetLoader.font(52, bold=True)
        self.font_btn     = AssetLoader.font(22, bold=True)
        self.font_sub     = AssetLoader.font(16)
        self.hovered      = -1

    def _btn_rect(self, i: int) -> pygame.Rect:
        col = i % self.COLS
        row = i // self.COLS
        total_w = self.COLS * self.BTN_W + (self.COLS - 1) * self.PAD
        total_h = self.ROWS * self.BTN_H + (self.ROWS - 1) * self.PAD
        ox = (SCREEN_W - total_w) // 2
        oy = 160
        x  = ox + col * (self.BTN_W + self.PAD)
        y  = oy + row * (self.BTN_H + self.PAD)
        return pygame.Rect(x, y, self.BTN_W, self.BTN_H)

    def handle_event(self, ev) -> int:
        """Return level number (1-20) when clicked, else 0."""
        if ev.type == pygame.MOUSEMOTION:
            mx, my = ev.pos
            self.hovered = -1
            for i in range(MAX_LEVEL):
                if self._btn_rect(i).collidepoint(mx, my):
                    self.hovered = i
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            mx, my = ev.pos
            for i in range(MAX_LEVEL):
                if i + 1 <= self.max_unlocked and self._btn_rect(i).collidepoint(mx, my):
                    return i + 1
        return 0

    def draw(self, surface: pygame.Surface):
        surface.fill(DARK)

        # Title
        title = self.font_title.render("VIKING FIGHTER", True, GOLD)
        surface.blit(title, (SCREEN_W // 2 - title.get_width() // 2, 40))

        sub = self.font_sub.render("Click a level to begin  —  locked levels unlock as you progress",
                                   True, GRAY)
        surface.blit(sub, (SCREEN_W // 2 - sub.get_width() // 2, 110))

        for i in range(MAX_LEVEL):
            rect    = self._btn_rect(i)
            lvl     = i + 1
            locked  = lvl > self.max_unlocked
            _, name, spr, hp_m, spd_m, dmg_m, *_ = LEVEL_DATA[i]

            # Boss level highlight
            is_boss = (lvl == MAX_LEVEL)
            if locked:
                col_bg, col_txt = (50, 50, 60), (90, 90, 100)
            elif is_boss:
                col_bg = (120, 20, 20) if i != self.hovered else (180, 40, 40)
                col_txt = GOLD
            elif i == self.hovered:
                col_bg, col_txt = (80, 100, 180), WHITE
            else:
                col_bg, col_txt = (50, 60, 100), WHITE

            pygame.draw.rect(surface, col_bg, rect, border_radius=8)
            pygame.draw.rect(surface, WHITE if not locked else GRAY, rect, 2, border_radius=8)

            # Level number
            ln = self.font_btn.render(str(lvl), True, col_txt)
            surface.blit(ln, (rect.centerx - ln.get_width() // 2, rect.y + 6))

            # Enemy name (small)
            en = self.font_sub.render(name, True, col_txt)
            surface.blit(en, (rect.centerx - en.get_width() // 2, rect.y + 34))

            # Lock icon
            if locked:
                lk = self.font_sub.render("", True, (90, 90, 100))
                surface.blit(lk, (rect.right - 22, rect.y + 4))

            # Boss crown
            if is_boss and not locked:
                cr = self.font_sub.render("", True, GOLD)
                surface.blit(cr, (rect.right - 24, rect.y + 4))

        pygame.display.flip()