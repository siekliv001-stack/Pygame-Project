import pygame

from config import *
from .entity import Entity
from .asset_loader import AssetLoader

class Fighter(Entity):
    """
    Core fighter.  Demonstrates:
      class · def · OOP inheritance · try/except · accessibility
    """
    IDLE  = "idle"
    WALK  = "walk"
    JUMP  = "jump"
    PUNCH = "punch"
    KICK  = "kick"
    DEAD  = "dead"
    BLOCK = "block"

    def __init__(self, x, y, name: str, facing_right: bool = True,
                 max_hp: int = BASE_HP,
                 punch_dmg: int = BASE_PUNCH,
                 kick_dmg:  int = BASE_KICK,
                 move_spd:  float = MOVE_SPD):
        super().__init__(x, y, w=100, h=130)
        self.name          = name
        self.facing_right  = facing_right
        self.max_hp        = max_hp
        self.hp            = max_hp
        self.punch_dmg     = punch_dmg
        self.kick_dmg      = kick_dmg
        self.move_spd      = move_spd

        self.state         = self.IDLE
        self.atk_timer     = 0
        self.last_hit      = -9999
        self.is_blocking   = False
        self.on_ground     = True

        self.frames: dict  = {}
        self.frame_idx     = 0
        self.anim_tick     = 0

        self.outline_col   = WHITE
        self.hp_bar_col    = BLUE

    # ── SPRITES ──────────────────────────────────────────────
    def load_sprites(self, sprite_map: dict, size: tuple):
        """Load frames from {state: [path,...]} dict. Fails gracefully."""
        try:
            for state, paths in sprite_map.items():
                self.frames[state] = [AssetLoader.image(p, size) for p in paths]
        except Exception as e:
            print(f"[{self.name}] load_sprites: {e}")

    def _frame(self) -> pygame.Surface:
        sf = self.frames.get(self.state)
        if not sf:
            surf = pygame.Surface((self.w, self.h), pygame.SRCALPHA)
            surf.fill((*self.hp_bar_col, 200))
            return surf
        return sf[self.frame_idx % len(sf)]

    def _advance_anim(self, speed: int = 8):
        self.anim_tick += 1
        if self.anim_tick >= speed:
            self.anim_tick = 0
            self.frame_idx += 1

    # ── MOVEMENT ─────────────────────────────────────────────
    def move_left(self):
        if self.state not in (self.PUNCH, self.KICK, self.DEAD):
            self.vx = -self.move_spd
            self.facing_right = False
            if self.on_ground:
                self.state = self.WALK

    def move_right(self):
        if self.state not in (self.PUNCH, self.KICK, self.DEAD):
            self.vx = self.move_spd
            self.facing_right = True
            if self.on_ground:
                self.state = self.WALK

    def stop_move(self):
        self.vx = 0
        if self.state == self.WALK:
            self.state = self.IDLE

    def jump(self):
        if self.on_ground and self.state not in (self.PUNCH, self.KICK, self.DEAD):
            self.vy        = JUMP_VEL
            self.on_ground = False
            self.state     = self.JUMP

    def block(self, active: bool):
        if self.state not in (self.PUNCH, self.KICK, self.DEAD):
            self.is_blocking = active
            if active and self.on_ground:
                self.state = self.BLOCK
            elif not active and self.state == self.BLOCK:
                self.state = self.IDLE

    # ── COMBAT ───────────────────────────────────────────────
    def punch(self):
        if self.state not in (self.PUNCH, self.KICK, self.DEAD):
            self.state = self.PUNCH
            self.atk_timer = ATK_FRAMES
            self.frame_idx = 0

    def kick(self):
        if self.state not in (self.PUNCH, self.KICK, self.DEAD):
            self.state = self.KICK
            self.atk_timer = ATK_FRAMES
            self.frame_idx = 0

    def take_damage(self, amount: int, frame_num: int) -> int:
        try:
            if frame_num - self.last_hit < ATK_FRAMES:
                return 0

            if self.is_blocking:
                amount = max(1, int(amount * BLOCK_FACTOR))

            self.hp = max(0, self.hp - amount)
            self.last_hit = frame_num

            if self.hp == 0:
                self.alive = False
                self.state = self.DEAD

            return amount

        except Exception as e:
            print(f"[take_damage] {e}")
            return 0

    def in_range(self, other: "Fighter") -> bool:
        return abs(self.x - other.x) < ATTACK_RANGE

    def check_hit(self, other: "Fighter", frame_num: int) -> int:
        """Deal damage on the active hit-frame of an attack. Returns dmg."""
        if self.state in (self.PUNCH, self.KICK) and self.atk_timer == ATK_FRAMES - 3:
            if self.in_range(other):
                dmg = self.punch_dmg if self.state == self.PUNCH else self.kick_dmg
                return other.take_damage(dmg, frame_num)
        return 0

    # ── UPDATE ───────────────────────────────────────────────
    def update(self):
        if self.state == self.DEAD:
            self._advance_anim(10)
            return

        self.x += self.vx
        self.clamp()

        self.vy += GRAVITY
        self.y  += self.vy
        if self.y >= GROUND_Y - self.h:
            just_landed = not self.on_ground
            self.y         = GROUND_Y - self.h
            self.vy        = 0
            self.on_ground = True
            if self.state == self.JUMP:
                self.state = self.IDLE

        if self.state in (self.PUNCH, self.KICK):
            self.atk_timer -= 1
            if self.atk_timer <= 0:
                self.state = self.IDLE

        self.vx *= 0.7

        speed = {self.IDLE: 10, self.WALK: 6, self.JUMP: 8,
                 self.PUNCH: 5, self.KICK: 5, self.BLOCK: 12}.get(self.state, 8)
        self._advance_anim(speed)

    # ── DRAW ─────────────────────────────────────────────────
    def draw(self, surface: pygame.Surface):
        frame = self._frame()
        if not self.facing_right:
            frame = pygame.transform.flip(frame, True, False)

        fx, fy = int(self.x), int(self.y)

        # Shadow
        sh = pygame.Surface((self.w, 12), pygame.SRCALPHA)
        sh.fill((0, 0, 0, 55))
        surface.blit(sh, (fx + 5, GROUND_Y - 6))



        surface.blit(frame, (fx, fy))

        # Attack flash
        if self.state in (self.PUNCH, self.KICK):
            fl = pygame.Surface((self.w, self.h), pygame.SRCALPHA)
            fl.fill((255, 255, 80, 55))
            surface.blit(fl, (fx, fy))

        # Block shield
        if self.is_blocking:
            sx = fx + self.w + 4 if self.facing_right else fx - 14
            pygame.draw.rect(surface, YELLOW, (sx, fy + 20, 10, 70))
            pygame.draw.rect(surface, WHITE,  (sx, fy + 20, 10, 70), 1)

        # Name tag (accessibility — always readable)
        font  = AssetLoader.font(15, bold=True)
        label = font.render(self.name, True, WHITE)
        surface.blit(label, (fx + self.w // 2 - label.get_width() // 2, fy - 20))