import pygame
import sys
import os
import random
import math

from config import *
from .level_data import LEVEL_DATA

from core.asset_loader import AssetLoader
from core.ai_fighter import screen_shake
from core.fighter import Fighter
from core.ai_fighter import AIFighter
from core.damage_popup import DamagePopup
from core.particle import Particle
from core.background import Background

from ui.hub import HUD
from ui.level_select import LevelSelectScreen
from ui.splash import Splash

class Game:

    # ── game-flow states
    S_SELECT   = "select"
    S_PLAYING  = "playing"
    S_PAUSED   = "paused"
    S_WIN      = "win"        
    S_LOSE     = "lose"       
    S_VICTORY  = "victory"    

    def __init__(self):
        try:
            pygame.init()
        except pygame.error as e:
            print(f"[Game.__init__] {e}")

        self.screen       = pygame.display.set_mode((SCREEN_W, SCREEN_H))
        pygame.display.set_caption("Viking Fighter  —  20 Levels")
        self.clock        = pygame.time.Clock()
        self.running      = True

        self.current_level  = 1
        self.max_unlocked   = 1     # starts locked at 1; unlocks as player wins
        self.total_score    = 0

        # Pre-load backgrounds (shared across levels)
        bg_dir  = os.path.join(ASSETS, "backgrounds")
        self.bg = Background([
            os.path.join(bg_dir, "bg1.jpg"),
            os.path.join(bg_dir, "bg2.jpg"),
            os.path.join(bg_dir, "bg3.jpg"),
        ])

        self.state        = self.S_SELECT
        self.level_select = LevelSelectScreen(self.max_unlocked)
        self._level_objects_loaded = False
        self.splash       = None

    # ── LEVEL LOADER ────────────────────────────────────────
    def _load_level(self, level: int):
        """Build player, enemy, HUD, and effect lists for `level`."""
        self.frame   = 0
        self.popups: list[DamagePopup] = []
        self.particles: list[Particle] = []
        self._player_combo       = 0
        self._player_combo_timer = 0

        lv_idx, name, spr_idx, hp_m, spd_m, dmg_m, cd_min, cd_max = LEVEL_DATA[level - 1]

        # ── Player — stats stay constant; HP refills each level
        PSIZE = (100, 130)
        pd    = os.path.join(ASSETS, "player")
        self.player = Fighter(
            x=140, y=GROUND_Y - 130,
            name="VIKING", facing_right=True
        )
        self.player.load_sprites({
            Fighter.IDLE:  [f"{pd}/idle_0.png", f"{pd}/idle_1.png", f"{pd}/idle_2.png"],
            Fighter.WALK:  [f"{pd}/walk_0.png", f"{pd}/walk_1.png"],
            Fighter.JUMP:  [f"{pd}/jump_0.png", f"{pd}/jump_1.png"],
            Fighter.PUNCH: [f"{pd}/punch_0.png", f"{pd}/punch_1.png"],
            Fighter.KICK:  [f"{pd}/punch_1.png"],
            Fighter.DEAD:  [f"{pd}/dead.png"],
            Fighter.BLOCK: [f"{pd}/idle_0.png"],
        }, size=PSIZE)

        # ── Enemy — scaled per level
        enemy_hp    = int(BASE_HP    * hp_m)
        enemy_punch = int(BASE_PUNCH * dmg_m)
        enemy_kick  = int(BASE_KICK  * dmg_m)
        enemy_spd   = MOVE_SPD * spd_m

        # Boss gets bigger sprite
        is_boss = (level == MAX_LEVEL)
        esize   = (140, 175) if is_boss else (110, 140)

        ed  = os.path.join(ASSETS, "enemy")
        ep  = f"{ed}/enemy_{spr_idx}.png"

        self.enemy = AIFighter(
            x=SCREEN_W - 260, y=GROUND_Y - (175 if is_boss else 140),
            name=name,
            max_hp=enemy_hp, punch_dmg=enemy_punch,
            kick_dmg=enemy_kick, move_spd=enemy_spd,
            cd_min=cd_min, cd_max=cd_max,
            sprite_index=spr_idx,
        )
        from core.ai_fighter import AIFighter as _AI
        self.enemy.load_sprites({k: [ep] for k in
            [Fighter.IDLE, Fighter.WALK, Fighter.JUMP,
             Fighter.PUNCH, Fighter.KICK, Fighter.DEAD, Fighter.BLOCK,
             _AI.HURT, _AI.TAUNT, _AI.RAGE, _AI.STAGGER]},
            size=esize)

        # Boss extra visual
        if is_boss:
            self.enemy.outline_col = GOLD
            self.enemy.hp_bar_col  = PURPLE

        self.hud = HUD(level=level, round_secs=max(45, 90 - (level - 1) * 2))
        self._level_objects_loaded = True

    # ── INPUT ────────────────────────────────────────────────
    def _events(self):
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                self.running = False

            # ── Level select screen
            elif self.state == self.S_SELECT:
                chosen = self.level_select.handle_event(ev)
                if chosen:
                    self.current_level = chosen
                    self._load_level(chosen)
                    self.state = self.S_PLAYING

            elif ev.type == pygame.KEYDOWN:
                k = ev.key

                if k == pygame.K_ESCAPE:
                    if self.state == self.S_PLAYING:
                        self.state = self.S_PAUSED
                    elif self.state == self.S_PAUSED:
                        self.state = self.S_PLAYING
                    else:
                        self.running = False

                if k == pygame.K_r:
                    if self.state == self.S_WIN:
                        # Advance to next level
                        if self.current_level < MAX_LEVEL:
                            self.current_level += 1
                            self._load_level(self.current_level)
                            self.state = self.S_PLAYING
                        else:
                            self.state = self.S_VICTORY
                    elif self.state == self.S_LOSE:
                        # Retry same level
                        self._load_level(self.current_level)
                        self.state = self.S_PLAYING
                    elif self.state == self.S_VICTORY:
                        # Return to level select
                        self.level_select = LevelSelectScreen(self.max_unlocked)
                        self.state = self.S_SELECT
                    elif self.state == self.S_PAUSED:
                        # Return to level select from pause
                        self.level_select = LevelSelectScreen(self.max_unlocked)
                        self.state = self.S_SELECT

                if self.state == self.S_PLAYING:
                    if k == pygame.K_f:  self.player.punch()
                    if k == pygame.K_g:  self.player.kick()

    def _held_keys(self):
        if self.state != self.S_PLAYING:
            return
        k     = pygame.key.get_pressed()
        moved = False
        if k[pygame.K_a]:
            self.player.move_left();  moved = True
        if k[pygame.K_d]:
            self.player.move_right(); moved = True
        if not moved:
            self.player.stop_move()
        if k[pygame.K_w]:
            self.player.jump()
        self.player.block(k[pygame.K_s])

    # ── UPDATE ───────────────────────────────────────────────
    def _update(self):
        if self.state != self.S_PLAYING:
            return

        self.frame += 1
        self.hud.update()

        # Countdown tick in last 10 seconds (once per second)
        secs = self.hud.seconds
        self.enemy.update_ai(self.player, self.frame)
        self.player.update()
        self.enemy.update()

        # Hit checks + effects
        for attacker, defender, col in [
            (self.player, self.enemy,  YELLOW),
            (self.enemy,  self.player, ORANGE),
        ]:
            dmg = attacker.check_hit(defender, self.frame)
            if dmg:
                # Combo click for player hits
                if attacker is self.player:
                    self._player_combo += 1
                    self._player_combo_timer = FPS  # reset 1-sec window
                px = int(defender.x) + defender.w // 2
                py = int(defender.y) + 30
                self.popups.append(DamagePopup(px, py - 20, dmg, col))
                for _ in range(8):
                    self.particles.append(Particle(px, py, col))

        for o in self.popups:   o.update()
        for p in self.particles: p.update()
        self.popups    = [o for o in self.popups    if o.life > 0]
        self.particles = [p for p in self.particles if p.life > 0]

        # Decay player combo window
        if self._player_combo_timer > 0:
            self._player_combo_timer -= 1
            if self._player_combo_timer == 0:
                self._player_combo = 0

        self._check_round_end()

    def _check_round_end(self):
        try:
            player_won = not self.enemy.alive
            enemy_won  = not self.player.alive
            time_up    = self.hud.time_up

            if not (player_won or enemy_won or time_up):
                return

            if time_up and not (player_won or enemy_won):
                player_won = self.player.hp >= self.enemy.hp
                enemy_won  = not player_won

            if player_won:
                # Unlock next level
                if self.current_level + 1 <= MAX_LEVEL:
                    self.max_unlocked = max(self.max_unlocked, self.current_level + 1)
                is_last = self.current_level == MAX_LEVEL
                title   = "YOU WIN!" if not is_last else "BOSS DEFEATED!"
                sub     = (f"Level {self.current_level} Complete  ·  Press R for Level {self.current_level + 1}"
                           if not is_last else "ALL 20 LEVELS CLEARED!  Press R")
                self.splash = Splash(title, sub, title_col=GOLD)
                self.state  = self.S_WIN
            else:
                self.splash = Splash("DEFEATED!",
                                     f"Level {self.current_level}  ·  Press R to Retry",
                                     title_col=RED)
                self.state = self.S_LOSE

        except Exception as e:
            print(f"[_check_round_end] {e}")

    # ── DRAW ─────────────────────────────────────────────────
    def _draw(self):
        if self.state == self.S_SELECT:
            self.level_select.draw(self.screen)
            return

        # Arena background + screen shake
        sx, sy = screen_shake.get_offset()
        self.screen.blit(self.bg.get(self.current_level), (sx, sy))

        # Particles (behind fighters)
        for p in self.particles:
            p.draw(self.screen)

        self.enemy.draw(self.screen)
        self.player.draw(self.screen)

        for o in self.popups:
            o.draw(self.screen)

        self.hud.draw(self.screen, self.player, self.enemy)

        # Pause overlay
        if self.state == self.S_PAUSED:
            self._simple_overlay("PAUSED",
                                  "ESC resume  ·  R = Level Select")

        # Win / lose splash
        elif self.state in (self.S_WIN, self.S_LOSE) and self.splash:
            self.splash.draw(self.screen)

        # All-clear victory
        elif self.state == self.S_VICTORY:
            self._victory_screen()

        pygame.display.flip()

    def _simple_overlay(self, title: str, sub: str):
        ov = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        ov.fill((0, 0, 0, 155))
        self.screen.blit(ov, (0, 0))
        ft = AssetLoader.font(72, bold=True)
        fs = AssetLoader.font(26)
        ts = ft.render(title, True, YELLOW)
        ss = fs.render(sub,   True, WHITE)
        self.screen.blit(ts, (SCREEN_W // 2 - ts.get_width() // 2, SCREEN_H // 2 - 70))
        self.screen.blit(ss, (SCREEN_W // 2 - ss.get_width() // 2, SCREEN_H // 2 + 20))

    def _victory_screen(self):
        ov = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        ov.fill((0, 0, 0, 200))
        self.screen.blit(ov, (0, 0))

        t  = AssetLoader.font(64, bold=True)
        s1 = AssetLoader.font(30)
        s2 = AssetLoader.font(22)

        lines = [
            (t,  "ALL 20 LEVELS CLEARED!", GOLD,   SCREEN_H // 2 - 100),
            (s1, "You have defeated every enemy.",  WHITE,  SCREEN_H // 2 - 20),
            (s1, "The Viking realm is at peace.",   WHITE,  SCREEN_H // 2 + 20),
            (s2, "Press  R  to return to the level select", GRAY, SCREEN_H // 2 + 80),
        ]
        for font, text, col, y in lines:
            surf = font.render(text, True, col)
            self.screen.blit(surf, (SCREEN_W // 2 - surf.get_width() // 2, y))

    # ── MAIN LOOP ────────────────────────────────────────────
    def run(self):
        print("=== VIKING FIGHTER — 20 LEVELS ===")
        print("Click a level on the select screen to begin.")
        print("Controls: A/D Move  W Jump  F Punch  G Kick  S Block  ESC Pause  R Next/Retry")
        try:
            while self.running:
                self._events()
                self._held_keys()
                self._update()
                self._draw()
                self.clock.tick(FPS)
        except Exception as e:
            print(f"[Game.run] Fatal: {e}")
            raise
        finally:
            pygame.quit()
            sys.exit()