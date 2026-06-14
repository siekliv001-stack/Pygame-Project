import random, math
import pygame

from config import *
from .fighter import Fighter

# ── tiny helpers ─────────────────────────────────────────────

def _lerp(a, b, t):
    return a + (b - a) * t

def _clamp(v, lo, hi):
    return max(lo, min(v, hi))

def _ease_out(t):          # quadratic ease-out
    t = _clamp(t, 0, 1)
    return 1 - (1 - t) ** 2

def _ease_in_out(t):
    t = _clamp(t, 0, 1)
    return t * t * (3 - 2 * t)


# ── hit-stop (freeze-frame) shared registry ──────────────────

class _HitStop:
    frames = 0                 # countdown; when >0 both fighters freeze

_hitstop = _HitStop()


# ── screen-shake ─────────────────────────────────────────────

class ScreenShake:
    """Attach to Game.  Call .shake(trauma) then .get_offset()."""
    def __init__(self):
        self.trauma = 0.0

    def shake(self, trauma: float):
        self.trauma = _clamp(self.trauma + trauma, 0, 1)

    def get_offset(self) -> tuple:
        mag = self.trauma ** 2 * 12
        ox = random.uniform(-mag, mag)
        oy = random.uniform(-mag, mag)
        self.trauma = max(0, self.trauma - 0.07)
        return int(ox), int(oy)

screen_shake = ScreenShake()          # singleton used by Game


# ── motion trail node ────────────────────────────────────────

class _TrailNode:
    def __init__(self, x, y, w, h, alpha):
        self.x, self.y, self.w, self.h = x, y, w, h
        self.alpha = alpha


# ─────────────────────────────────────────────────────────────
#  AIFighter
# ─────────────────────────────────────────────────────────────

class AIFighter(Fighter):

    # ── extra states
    WINDUP  = "windup"
    RECOVER = "recover"
    HURT    = "hurt"
    STAGGER = "stagger"
    TAUNT   = "taunt"
    RAGE    = "rage_idle"
    DASH    = "dash"

    # ── animation speeds per state (ticks per frame-advance)
    _ANIM_SPEED = {
        "idle":       10,
        "walk":        5,
        "jump":        8,
        "punch":       4,
        "kick":        4,
        "block":      14,
        "dead":       10,
        "windup":      6,
        "recover":     7,
        "hurt":        5,
        "stagger":     6,
        "taunt":       7,
        "rage_idle":   8,
        "dash":        4,
    }

    def __init__(self, x, y, name, max_hp, punch_dmg, kick_dmg,
                 move_spd, cd_min, cd_max, sprite_index=0):
        super().__init__(x, y, name=name, facing_right=False,
                         max_hp=max_hp, punch_dmg=punch_dmg,
                         kick_dmg=kick_dmg, move_spd=move_spd)

        self.hp_bar_col   = RED
        self.outline_col  = ORANGE
        self.cd_min       = cd_min
        self.cd_max       = cd_max
        self.ai_cd        = cd_max
        self.sprite_index = sprite_index

        # ── timers
        self.hurt_timer    = 0
        self.stagger_timer = 0
        self.taunt_timer   = 0
        self.recover_timer = 0
        self.windup_timer  = 0
        self.dash_timer    = 0

        # ── pending attack after windup
        self._pending_atk  = None   # "punch" | "kick" | None

        # ── motion
        self.squash_y      = 1.0    # < 1 = squash, > 1 = stretch
        self.squash_x      = 1.0
        self.lean_angle    = 0.0    # degrees, forward lean
        self.walk_bob      = 0.0    # head-bob sine counter
        self.idle_sway     = 0.0    # breathing sway counter
        self.rage_pulse    = 0.0
        self.death_angle   = 0.0    # rotation during death-fall
        self.death_opacity = 255

        # ── footstep timing
        self._step_cd      = 0

        # ── landing
        self.was_on_ground = True
        self._land_squash  = 0      # frames of landing squash left

        # ── motion trail
        self._trail: list[_TrailNode] = []
        self._trail_cd = 0

        # ── rage
        self.rage_mode     = False
        self._taunt_cd     = random.randint(200, 400)

        # ── dust puffs (list of (x,y,life,vx,vy,alpha) tuples)
        self._dust: list   = []

        # ── combo tracking (consecutive hits)
        self._combo        = 0
        self._combo_timer  = 0

        # ── dash state
        self._dash_dir     = 0      # -1 or +1

    # ─────────────────────────────────────────────────────────
    #  OVERRIDES: take_damage, punch, kick, jump
    # ─────────────────────────────────────────────────────────

    def take_damage(self, amount: int, frame_num: int) -> int:
        dealt = super().take_damage(amount, frame_num)
        if dealt <= 0:
            return 0
            
        is_heavy = dealt >= 10

        screen_shake.shake(0.45 if is_heavy else 0.22)
        _hitstop.frames = 5 if is_heavy else 3

        if self.state == self.DEAD:
            self._spawn_dust(int(self.x) + self.w // 2,
                             GROUND_Y, 18, violent=True)
        else:
            # knockback impulse
            if dealt >= 10:
                self.vx = 6 * (1 if self.facing_right else -1)
            self.hurt_timer = 14 if is_heavy else 8
            self.state      = self.HURT
            self.frame_idx  = 0

            # squash on impact
            self.squash_y   = 0.82
            self.squash_x   = 1.18

            # RAGE at 50 % HP
            if not self.rage_mode and self.hp < self.max_hp * 0.5:
                self._enter_rage()

        return dealt

    def _enter_rage(self):
        self.rage_mode    = True
        self.outline_col  = RED
        self.hp_bar_col   = (255, 80, 0)
        self.cd_min       = max(1, self.cd_min - 3)
        self.cd_max       = max(self.cd_min + 2, self.cd_max - 5)
        self.punch_dmg    = int(self.punch_dmg * 1.25)
        self.kick_dmg     = int(self.kick_dmg  * 1.25)
        screen_shake.shake(0.7)
        self._spawn_dust(int(self.x) + self.w // 2, GROUND_Y, 24, violent=True)

    def punch(self):
        if self.state not in (self.PUNCH, self.KICK, self.DEAD,
                              self.HURT, self.STAGGER, self.WINDUP):
            self._pending_atk = "punch"
            self.state        = self.WINDUP
            self.windup_timer = 8
            self.frame_idx    = 0
            self.lean_angle   = -18       # lean back

    def kick(self):
        if self.state not in (self.PUNCH, self.KICK, self.DEAD,
                              self.HURT, self.STAGGER, self.WINDUP):
            self._pending_atk = "kick"
            self.state        = self.WINDUP
            self.windup_timer = 10
            self.frame_idx    = 0
            self.lean_angle   = -22

    def _fire_attack(self):
        """Called when windup completes."""
        if self._pending_atk == "punch":
            super(Fighter, self)   # don't call Fighter.punch (avoids double sound)
            self.state     = self.PUNCH
            self.atk_timer = ATK_FRAMES
            self.frame_idx = 0
            self.lean_angle = 20     # forward lean on strike
            self.squash_x  = 1.25
            self.squash_y  = 0.88
        elif self._pending_atk == "kick":
            self.state     = self.KICK
            self.atk_timer = ATK_FRAMES
            self.frame_idx = 0
            self.lean_angle = 28
            self.squash_x  = 1.30
            self.squash_y  = 0.85
        self._pending_atk = None

    def jump(self):
        if self.on_ground and self.state not in (self.PUNCH, self.KICK,
                                                  self.DEAD, self.HURT):
            super().jump()
            self.squash_y  = 1.25    # stretch on launch
            self.squash_x  = 0.85

    def block(self, active: bool):
        was = self.is_blocking
        # Don't call super().block while in hurt/stagger
        if self.state in (self.HURT, self.STAGGER):
            return
        super().block(active)

    # ─────────────────────────────────────────────────────────
    #  AI LOGIC
    # ─────────────────────────────────────────────────────────

    def update_ai(self, target: Fighter, frame_num: int):
        try:
            if self.state == self.DEAD:
                return
            if self.state in (self.HURT, self.STAGGER, self.WINDUP,
                               self.RECOVER, self.TAUNT, self.DASH):
                return

            self.ai_cd -= 1
            if self.ai_cd > 0:
                return
            self.ai_cd = random.randint(self.cd_min, self.cd_max)

            dx = target.x - self.x
            self.facing_right = dx > 0
            dist = abs(dx)

            # taunt when far
            self._taunt_cd -= 1
            if (self._taunt_cd <= 0 and dist > ATTACK_RANGE * 2.8
                    and not self.rage_mode and self.state == self.IDLE):
                self._do_taunt()
                self._taunt_cd = random.randint(280, 520)
                return

            # block if player attacking
            if target.state in (target.PUNCH, target.KICK) and dist < ATTACK_RANGE + 40:
                self.block(True)
                return
            self.block(False)

            rage_factor = 1.4 if self.rage_mode else 1.0

            # dash in from far away (rage only, or 20 % chance)
            if dist > ATTACK_RANGE * 2 and (self.rage_mode or random.random() < 0.20):
                self._do_dash(1 if dx > 0 else -1)
                return

            # approach or retreat
            if dist > ATTACK_RANGE * 0.75 / rage_factor:
                if dx > 0: self.move_right()
                else:       self.move_left()
            elif dist < 38:
                if dx > 0: self.move_left()
                else:       self.move_right()
            else:
                self.stop_move()
                r = random.random()
                if self.rage_mode:
                    if   r < 0.50: self.punch()
                    elif r < 0.88: self.kick()
                else:
                    if   r < 0.42: self.punch()
                    elif r < 0.75: self.kick()

            # sporadic jump
            jump_p = 0.22 if self.rage_mode else 0.10
            if random.random() < jump_p and self.on_ground:
                self.jump()

        except Exception as e:
            print(f"[AIFighter.update_ai] {e}")

    def _do_taunt(self):
        self.taunt_timer = 50
        self.state       = self.TAUNT
        self.frame_idx   = 0

    def _do_dash(self, direction: int):
        self._dash_dir   = direction
        self.dash_timer  = 14
        self.state       = self.DASH
        self.frame_idx   = 0
        # add trail
        self._trail_cd = 0

    # ─────────────────────────────────────────────────────────
    #  UPDATE
    # ─────────────────────────────────────────────────────────

    def update(self):
        # ── hit-stop freeze (handled globally; both fighters pause)
        if _hitstop.frames > 0:
            _hitstop.frames -= 1
            return          # skip all motion while frozen

        # ── landing detection
        just_landed = not self.was_on_ground and self.on_ground
        self.was_on_ground = self.on_ground

        if just_landed:
            heavy = abs(self.vy) > 10 if not self.on_ground else False
            self.squash_y = 0.78
            self.squash_x = 1.22
            self._land_squash = 10
            self._spawn_dust(int(self.x) + self.w // 2, GROUND_Y, 10)
            screen_shake.shake(0.2)

        # ── squash/stretch recovery (spring toward 1.0)
        self.squash_y = _lerp(self.squash_y, 1.0, 0.18)
        self.squash_x = _lerp(self.squash_x, 1.0, 0.18)

        # ── lean recovery
        target_lean = 0.0
        if self.state == self.WALK:
            target_lean = 8.0 * (1 if self.facing_right else -1)
        self.lean_angle = _lerp(self.lean_angle, target_lean, 0.14)

        # ── sway / bob counters
        self.idle_sway += 0.055
        self.walk_bob  += 0.18
        self.rage_pulse += 0.11

        # ── timers
        if self.hurt_timer > 0:
            self.hurt_timer -= 1
            if self.hurt_timer == 0 and self.state == self.HURT:
                self.state = self.RECOVER
                self.recover_timer = 12

        if self.stagger_timer > 0:
            self.stagger_timer -= 1
            if self.stagger_timer == 0 and self.state == self.STAGGER:
                self.state = self.RECOVER
                self.recover_timer = 10

        if self.recover_timer > 0:
            self.recover_timer -= 1
            if self.recover_timer == 0 and self.state == self.RECOVER:
                self.state = self.IDLE

        if self.taunt_timer > 0:
            self.taunt_timer -= 1
            if self.taunt_timer == 0 and self.state == self.TAUNT:
                self.state = self.IDLE

        if self.windup_timer > 0:
            self.windup_timer -= 1
            if self.windup_timer == 0 and self.state == self.WINDUP:
                self._fire_attack()

        if self.dash_timer > 0:
            # apply fast movement
            self.x += self._dash_dir * self.move_spd * 3.2
            self.x  = _clamp(self.x, 0, SCREEN_W - self.w)
            self.dash_timer -= 1
            if self.dash_timer == 0 and self.state == self.DASH:
                self.state = self.IDLE
            # spawn trail every other frame
            if self.dash_timer % 2 == 0:
                self._trail.append(
                    _TrailNode(int(self.x), int(self.y),
                               self.w, self.h, 120))

        # ── combo decay
        if self._combo_timer > 0:
            self._combo_timer -= 1
            if self._combo_timer == 0:
                self._combo = 0

        # ── footstep sounds while walking
        if self.state == self.WALK and self.on_ground:
            self._step_cd -= 1
            if self._step_cd <= 0:
                self._step_cd = 16

        # ── death fall
        if self.state == self.DEAD:
            if self.death_angle < 90:
                self.death_angle = min(90.0,
                    self.death_angle + 4.5 * _ease_out(self.death_angle / 90))
            if self.death_opacity > 0:
                self.death_opacity = max(0, self.death_opacity - 1)
            self._advance_anim(10)
            self._update_dust()
            return

        # ── trail fade
        for tn in self._trail:
            tn.alpha = max(0, tn.alpha - 12)
        self._trail = [tn for tn in self._trail if tn.alpha > 0]

        # ── dust update
        self._update_dust()

        # ── parent physics & animation
        super().update()

    def _update_dust(self):
        new = []
        for d in self._dust:
            d[0] += d[2]        # x += vx
            d[1] += d[3]        # y += vy
            d[3] += 0.12        # vy += gravity
            d[4] = max(0, d[4] - 4)    # alpha
            if d[4] > 0:
                new.append(d)
        self._dust = new

    def _spawn_dust(self, cx, y, count, violent=False):
        for _ in range(count):
            vx  = random.uniform(-2.5, 2.5) * (2 if violent else 1)
            vy  = random.uniform(-4, -1) * (1.6 if violent else 1)
            alp = random.randint(120, 210)
            self._dust.append([cx + random.randint(-12,12),
                                y - random.randint(0, 8),
                                vx, vy, alp])

    # ─────────────────────────────────────────────────────────
    #  DRAW
    # ─────────────────────────────────────────────────────────

    def draw(self, surface: pygame.Surface):
        # ── dash motion trail (behind everything)
        for tn in self._trail:
            tsurf = pygame.Surface((tn.w, tn.h), pygame.SRCALPHA)
            tsurf.fill((255, 120, 0, tn.alpha))
            surface.blit(tsurf, (tn.x, tn.y))

        # ── rage aura
        if self.rage_mode and self.state != self.DEAD:
            self._draw_rage_aura(surface)

        # ── death fall
        if self.state == self.DEAD:
            self._draw_death(surface)
            self._draw_dust(surface)
            return

        # ── taunt ring
        if self.state == self.TAUNT:
            self._draw_taunt_ring(surface)

        # ── build transformed frame
        frame   = self._get_transformed_frame()
        fx, fy  = self._draw_pos(frame)

        # shadow (dynamic — stretches on jump)
        sh_w = int(self.w * self.squash_x * 0.9)
        sh_h = max(4, int(12 * (1 - max(0, GROUND_Y - self.h - int(self.y)) / 180)))
        sh   = pygame.Surface((sh_w, sh_h), pygame.SRCALPHA)
        sh.fill((0, 0, 0, 55))
        surface.blit(sh, (int(self.x) + (self.w - sh_w)//2, GROUND_Y - sh_h))

        surface.blit(frame, (fx, fy))

        # attack flash + swing arc
        if self.state in (self.PUNCH, self.KICK):
            self._draw_attack_effects(surface, fx, fy, frame)

        # hit-flash overlay
        if self.hurt_timer > 0:
            frac = self.hurt_timer / 14
            fl   = pygame.Surface((frame.get_width(), frame.get_height()),
                                   pygame.SRCALPHA)
            fl.fill((255, 60, 60, int(160 * frac)))
            surface.blit(fl, (fx, fy))

        # block shield
        if self.is_blocking:
            sx = fx + frame.get_width() + 4 if self.facing_right else fx - 14
            pygame.draw.rect(surface, YELLOW, (sx, fy + 20, 10, 70))
            pygame.draw.rect(surface, WHITE,  (sx, fy + 20, 10, 70), 1)

        # rage sparks
        if self.rage_mode:
            self._draw_rage_sparks(surface, fx, fy, frame)

        # name tag
        from .asset_loader import AssetLoader
        font  = AssetLoader.font(15, bold=True)
        label = font.render(self.name, True, WHITE)
        surface.blit(label, (int(self.x) + self.w//2 - label.get_width()//2,
                              fy - 22))

        # dust
        self._draw_dust(surface)

    def _get_transformed_frame(self) -> pygame.Surface:
        """Return sprite with squash/stretch + lean applied."""
        base  = self._frame()

        # squash/stretch: scale width and height
        sw = _clamp(int(self.w  * self.squash_x), 60, 180)
        sh = _clamp(int(self.h  * self.squash_y), 80, 200)
        if sw != base.get_width() or sh != base.get_height():
            base = pygame.transform.smoothscale(base, (sw, sh))

        if not self.facing_right:
            base = pygame.transform.flip(base, True, False)

        # lean (rotate around bottom centre)
        if abs(self.lean_angle) > 1.0:
            lean = self.lean_angle if self.facing_right else -self.lean_angle
            base = pygame.transform.rotate(base, -lean)

        # idle breathing bob — slight vertical scale oscillation
        if self.state == self.IDLE:
            bob  = 1.0 + math.sin(self.idle_sway) * 0.012
            bw   = int(base.get_width() * bob)
            bh   = int(base.get_height() / bob)
            base = pygame.transform.smoothscale(base, (max(20, bw), max(20, bh)))

        return base

    def _draw_pos(self, frame: pygame.Surface) -> tuple:
        """Return (fx, fy) so the frame is grounded at GROUND_Y."""
        fw, fh = frame.get_width(), frame.get_height()
        fx = int(self.x) + self.w//2 - fw//2
        # walk head-bob
        bob_y = 0
        if self.state == self.WALK and self.on_ground:
            bob_y = int(math.sin(self.walk_bob * 2) * 2.5)
        fy = GROUND_Y - fh + bob_y
        return fx, fy

    def _draw_attack_effects(self, surface, fx, fy, frame):
        """Yellow flash + arc blur lines on attack."""
        fl = pygame.Surface((frame.get_width(), frame.get_height()), pygame.SRCALPHA)
        fl.fill((255, 230, 60, 70))
        surface.blit(fl, (fx, fy))

        # swing arc
        cx = fx + frame.get_width() + (10 if self.facing_right else -10)
        cy = fy + frame.get_height()//2
        frac = 1 - self.atk_timer / ATK_FRAMES
        for i in range(5):
            angle = math.pi * (0.2 + frac * 0.6 + i * 0.08)
            r     = int(45 + i * 8)
            alpha = max(0, 180 - i * 35)
            end_x = cx + int(math.cos(angle) * r * (1 if self.facing_right else -1))
            end_y = cy + int(math.sin(angle) * r * 0.5)
            col   = (255, 200, 60, alpha)
            pygame.draw.aaline(surface, col[:3], (cx, cy), (end_x, end_y))

    def _draw_rage_aura(self, surface):
        pulse  = 0.5 + 0.5 * math.sin(self.rage_pulse)
        radius = int(65 + pulse * 22)
        alpha  = int(50 + pulse * 65)
        aura   = pygame.Surface((radius*2, radius*2), pygame.SRCALPHA)
        pygame.draw.circle(aura, (255, 45, 0, alpha),
                           (radius, radius), radius)
        cx = int(self.x) + self.w//2
        cy = int(self.y) + self.h//2
        surface.blit(aura, (cx - radius, cy - radius),
                     special_flags=pygame.BLEND_RGBA_ADD)

    def _draw_rage_sparks(self, surface, fx, fy, frame):
        cx = fx + frame.get_width()  // 2
        cy = fy + frame.get_height() // 2
        for _ in range(4):
            angle = random.uniform(0, 2*math.pi)
            dist  = random.randint(frame.get_width()//2, frame.get_width())
            px    = cx + int(math.cos(angle) * dist)
            py    = cy + int(math.sin(angle) * dist * 0.55)
            sz    = random.randint(2, 5)
            col   = (255, random.randint(60, 180), 0)
            s     = pygame.Surface((sz*2, sz*2), pygame.SRCALPHA)
            pygame.draw.circle(s, (*col, 210), (sz, sz), sz)
            surface.blit(s, (px - sz, py - sz))

    def _draw_taunt_ring(self, surface):
        pulse = 0.5 + 0.5 * math.sin(self.rage_pulse * 2.5)
        r     = int(50 + pulse * 18)
        ring  = pygame.Surface((r*2, r*2), pygame.SRCALPHA)
        pygame.draw.circle(ring, (255, 215, 0, int(70 + pulse * 90)),
                           (r, r), r, 5)
        cx = int(self.x) + self.w//2
        cy = GROUND_Y - self.h//2
        surface.blit(ring, (cx - r, cy - r))

    def _draw_death(self, surface):
        frame = self._frame()
        if not self.facing_right:
            frame = pygame.transform.flip(frame, True, False)

        # tilt and fade
        rotated = pygame.transform.rotate(frame, -self.death_angle)
        rotated.set_alpha(self.death_opacity)

        rx = int(self.x) + self.w//2 - rotated.get_width()//2
        ry = GROUND_Y - rotated.get_height()

        # shadow shrinks as body falls
        sh_alpha = max(0, int(55 * (1 - self.death_angle / 90)))
        sh = pygame.Surface((self.w + 20, 10), pygame.SRCALPHA)
        sh.fill((0, 0, 0, sh_alpha))
        surface.blit(sh, (int(self.x), GROUND_Y - 8))

        surface.blit(rotated, (rx, ry))

        # name tag fades too
        from .asset_loader import AssetLoader
        font  = AssetLoader.font(15, bold=True)
        label = font.render(self.name, True, WHITE)
        label.set_alpha(self.death_opacity)
        surface.blit(label, (int(self.x) + self.w//2 - label.get_width()//2, ry - 20))

    def _draw_dust(self, surface):
        for d in self._dust:
            sz = random.randint(3, 7)
            s  = pygame.Surface((sz*2, sz*2), pygame.SRCALPHA)
            pygame.draw.circle(s, (210, 190, 150, int(d[4])), (sz, sz), sz)
            surface.blit(s, (int(d[0]) - sz, int(d[1]) - sz))
