"""Enemy AI: a shared state machine core plus five distinct archetypes and
the multi-phase boss. States: idle, chase, telegraph, attack, recover,
hitstun, dying.
"""
import math
import random
import pygame
from data import ENEMIES, BOSS, GRAVITY, ARENA_START, ARENA_RIGHT
import combat
from export_art import EXPOSED_CORE

_uid = [0]


def _clamp01(v):
    return 0.0 if v < 0 else 1.0 if v > 1 else float(v)


class Enemy:
    def __init__(self, kind, x, y):
        self.def_ = ENEMIES[kind]
        self.kind = kind
        _uid[0] += 1
        self.uid = _uid[0]
        self.x, self.y = float(x), float(y)
        self.vx = self.vy = 0.0
        self.hw = self.def_["w"] // 2
        self.hh = self.def_["h"]
        self.facing = -1
        self.hp = self.max_hp = self.def_["hp"]
        self.state = "idle"
        self.t = random.uniform(0, .4)
        self.cd = random.uniform(.2, .8)
        self.hitstun = 0.0
        self.on_ground = False
        self.death_t = 0.0
        self.base_dmg = 1.0
        self.spawn_x = float(x)
        self.spawn_y = float(y)
        self.bolt_fired = False
        self.hit_set = set()

    def rect(self):
        return pygame.Rect(int(self.x - self.hw), int(self.y - self.hh), self.hw * 2, self.hh)

    # ------------------------------------------------------------ core ------
    def update(self, dt, p, game):
        d = self.def_
        if self.state == "dying":
            self.death_t -= dt
            self.vy = min(900, self.vy + GRAVITY * dt)
            self.x += self.vx * dt
            self.y += self.vy * dt
            return
        dist = abs(p.x - self.x)
        dy = abs(p.y - self.y)
        if self.hitstun > 0:
            self.hitstun -= dt
            self.state = "hitstun"
            self.vx *= (0.86 if self.on_ground else 0.98)
            if self.hitstun <= 0:
                self.state = "idle"
                self.cd = .3
        elif self.state == "idle":
            self.cd -= dt
            if dist < d["engage"] and dy < 90 and self.cd <= 0:
                self.state = "chase"
        elif self.state == "chase":
            self.think_chase(dt, p, game)
        elif self.state == "telegraph":
            self.t -= dt
            self.vx *= .8
            if self.t <= 0:
                self.state = "attack"
                dash = self.kind == "herald" and self._herald_mode == "dash"
                self.t = .30 if dash else d["active"]
                self.bolt_fired = False
                self.hit_set = set()
        elif self.state == "attack":
            self.t -= dt
            self.think_attack(dt, p, game)
            if self.t <= 0:
                self.state = "recover"
                self.t = d["rec"]
                self.vx = 0
        elif self.state == "recover":
            self.t -= dt
            self.vx *= .85
            if self.t <= 0:
                self.state = "idle"
                self.cd = random.uniform(.3, .9)
        # face the player when not committed to an attack
        if self.state == "idle" and p.x != self.x:
            self.facing = 1 if p.x > self.x else -1
        # physics
        self.vy = min(1400, self.vy + GRAVITY * dt)
        self.on_ground, _ = game.level.move_entity(self, dt)

    def _windup(self, game, cue):
        self.state = "telegraph"
        self.t = self.def_["tele"]
        self.vx = 0
        game.audio.sfx("tell_" + cue)

    def think_chase(self, dt, p, game):
        d = self.def_
        dx = p.x - self.x
        dist = abs(dx)
        if dist > d["engage"] + 120 or abs(p.y - self.y) > 160:
            self.state, self.cd, self.vx = "idle", .3, 0
            return
        if dx:
            self.facing = 1 if dx > 0 else -1
        aligned = self.y - 52 < p.y and p.y - p.hh < self.y - 8
        if self.kind == "wick":
            bolt_y = self.y - 34
            clear = (p.y - p.hh < bolt_y < p.y and not any(
                r.clipline((int(self.x), int(bolt_y)), (int(p.x), int(bolt_y)))
                for r in game.level.solids))
            if clear and dist <= d["atk_range"] and dist >= 100:
                self._windup(game, "wick")
                return
            want = -self.facing if dist < 140 else self.facing if dist > 200 else 0
        else:
            reach = 195 if self.kind == "herald" else d["atk_range"]
            if aligned and dist <= reach:
                self._herald_mode = "dash" if self.kind == "herald" and dist > 105 else "burst"
                cue = self._herald_mode if self.kind == "herald" else self.kind
                self._windup(game, cue)
                return
            want = self.facing if dist > self.hw else 0
        self.vx = want * d["speed"]
        if want and self.on_ground:
            ahead = self.x + want * (self.hw + 8)
            has_floor = game.level.point_in_solid(ahead, self.y + 5) or any(
                o.left <= ahead < o.right and abs(o.top - self.y) < 6
                for o in game.level.oneways)
            if not has_floor:
                self.vx = 0
            elif self.kind == "skitter" and dist > 90 and random.random() < dt * 1.4:
                self.vy = -520

    def attack_box(self):
        d = self.def_
        if self.kind == "herald":
            if getattr(self, "_herald_mode", "burst") == "burst":
                return pygame.Rect(int(self.x - 90), int(self.y - 85), 180, 85)
            return self.rect().inflate(20, 0)
        width = d["atk_range"] + 8
        left = self.x - 8 if self.facing > 0 else self.x + 8 - width
        return pygame.Rect(int(left), int(self.y - self.hh), width, self.hh)

    def think_attack(self, dt, p, game):
        d = self.def_
        if self.kind == "wick":
            if not self.bolt_fired:
                self.bolt_fired = True
                game.projectiles.append(dict(x=self.x + self.facing * 20, y=self.y - 34,
                                             vx=self.facing * d["bolt_speed"], vy=0, dmg=d["dmg"],
                                             r=7, color=(150, 230, 160), life=2.2, src=self))
                game.audio.sfx("bolt")
            return
        speed = {"ashling": 210, "skitter": 310}.get(self.kind, 0)
        if self.kind == "herald" and self._herald_mode == "dash":
            speed = 520
        self.vx = self.facing * speed
        if p not in self.hit_set and combat.enemy_hit_player(game, self, d["dmg"], self.attack_box()):
            self.hit_set.add(p)

    # ------------------------------------------------------------ drawing ---
    def draw(self, surf, cam, time, pixel=False):
        ox, oy = cam.offset()
        x = int(self.x - ox)
        y = int(self.y - oy)
        c = self.def_["color"]
        f = self.facing
        if x + 110 < 0 or x - 110 > surf.get_width() or y - self.hh > surf.get_height():
            return
        tele = self.state == "telegraph"
        if self.state == "dying":
            fade = max(0, self.death_t / .8)
        else:
            fade = 1.0
        lean = 0
        if tele:
            lean = -f * (4 if self.kind in ("ashling", "skitter") else 2)
            if self.kind == "wick":
                pygame.draw.circle(surf, (163, 250, 196), (x + f * 19, y - 34), 6, 2)
                pygame.draw.line(surf, (137, 200, 159), (x + f * 26, y - 34), (x + f * 105, y - 34), 2)
            else:
                zone = self.attack_box().move(-int(ox), -int(oy))
                if self.kind == "herald" and self._herald_mode == "dash":
                    end = x + f * 110
                    pygame.draw.line(surf, (255, 138, 161), (x, y - 4), (end, y - 4), 3)
                    pygame.draw.polygon(surf, (255, 138, 161), [(end, y - 4), (end-f*10, y-12), (end-f*10, y-1)])
                elif self.kind == "herald":
                    pygame.draw.ellipse(surf, (255, 138, 161), (zone.x, y-15, zone.w, 14), 2)
                else:
                    pygame.draw.line(surf, (255, 208, 126), (zone.left, y-3), (zone.right, y-3), 2)
        if pixel:
            from game_sprites import enemy, place

            mood = {"telegraph":"tell","attack":"attack","hitstun":"hurt","dying":"collapse"}.get(self.state)
            if mood is None:
                mood = "walk" if abs(self.vx)>25 else "idle"
            beat = int(time*9)%2 if mood in ("walk","attack") else 0
            import art_assets
            duration = {'tell': self.def_['tele'], 'attack': self.def_['active'],
                        'collapse': .8}.get(mood)
            timer = self.death_t if mood == 'collapse' else self.t
            progress = None if duration is None else 1 - _clamp01(timer / duration)
            image = art_assets.frame(self.kind, mood, time=time, facing=f, progress=progress)
            if image is not None:
                art_assets.place(surf, self.kind, mood, x+lean, y, image, facing=f)
            else:
                place(surf, enemy(self.kind,mood,beat,f), x+lean, y)
        else:
            self._body(surf, x + lean, y - self.hh, time, fade, tele)

    def _body(self, s, x, y, time, alpha, tele=False):
        c = tuple(int((v + (255 - v) * (.34 if tele else 0)) * alpha) for v in self.def_["color"])
        k = self.kind
        if k == "ashling":
            pygame.draw.ellipse(s, c, (x - 14, y + self.hh - 52, 28, 46))
            pygame.draw.circle(s, c, (x, y + self.hh - 50), 9)
            pygame.draw.rect(s, (255, 230, 120), (x + (2 if self.facing > 0 else -8), y + self.hh - 54, 6, 2))
        elif k == "skitter":
            pygame.draw.ellipse(s, c, (x - 13, y + self.hh - 30, 26, 22))
            for i in range(3):
                lx = x - 10 + i * 9
                sw = int(math.sin(time * 14 + i) * 3)
                pygame.draw.line(s, c, (lx, y + self.hh - 10), (lx + sw, y + self.hh), 2)
            pygame.draw.rect(s, (60, 30, 10), (x + (4 if self.facing > 0 else -10), y + self.hh - 28, 7, 3))
        elif k == "bulwark":
            pygame.draw.rect(s, c, (x - 22, y + self.hh - 62, 44, 50), border_radius=6)
            pygame.draw.rect(s, (90, 95, 110), (x - 22, y + self.hh - 40, 44, 8))
            pygame.draw.circle(s, c, (x, y + self.hh - 68), 10)
            pygame.draw.rect(s, (255, 120, 60), (x + (3 if self.facing > 0 else -10), y + self.hh - 72, 8, 3))
        elif k == "wick":
            pygame.draw.polygon(s, c, [(x, y + self.hh - 54), (x + 14, y + self.hh), (x - 14, y + self.hh)])
            pygame.draw.circle(s, (200, 255, 210), (x, y + self.hh - 46), 7)
            pygame.draw.rect(s, (80, 40, 20), (x + (4 if self.facing > 0 else -8), y + self.hh - 30, 4, 26))
        elif k == "herald":
            pygame.draw.ellipse(s, c, (x - 17, y + self.hh - 58, 34, 50))
            pygame.draw.circle(s, c, (x, y + self.hh - 62), 10)
            pygame.draw.polygon(s, (255, 220, 230), [(x - 8, y + self.hh - 74), (x - 2, y + self.hh - 62), (x - 12, y + self.hh - 60)])
            pygame.draw.polygon(s, (255, 220, 230), [(x + 8, y + self.hh - 74), (x + 2, y + self.hh - 62), (x + 12, y + self.hh - 60)])
            pygame.draw.rect(s, (255, 240, 250), (x + (3 if self.facing > 0 else -9), y + self.hh - 66, 7, 2))

class Boss(Enemy):
    # Each phase opens with a known move, then combines established tells.
    PATTERNS = (("slam", "sweep"), ("charge", "sweep", "volley", "slam"),
                ("ring", "charge", "slam", "volley", "sweep"))
    # windup, active, recovery, preferred distance
    MOVES = {"slam": (.72, .19, 1.20, 143), "sweep": (.59, .20, 1.05, 146),
             "charge": (.82, .49, 1.55, 260), "volley": (.71, .16, 1.22, 205),
             "ring": (.79, .18, 1.26, 145)}
    CUES = {"slam": (255, 178, 99), "sweep": (255, 231, 153),
            "charge": (255, 116, 90), "volley": (242, 161, 229), "ring": (199, 151, 255)}
    SOUNDS = {"slam": "tell_bulwark", "sweep": "tell_ashling", "charge": "tell_dash",
              "volley": "tell_wick", "ring": "tell_burst"}
    CHARGE_SPEED = 590

    def __init__(self, x, y):
        super().__init__("herald", x, y)
        self.def_ = dict(BOSS)
        self.kind = "boss"
        self.hw, self.hh = BOSS["w"] // 2, BOSS["h"]
        self.hp = self.max_hp = BOSS["hp"]
        self.state, self.t = "intro", 1.4
        self.phase, self.pattern_idx = 1, 0
        self.attack_name = None
        self.invuln_t = self.t

    @property
    def damage_window(self):
        if self.state in ("intro", "phase", "dying"):
            return 0
        return 1.85 if self.state == "recover" else .30

    def _clear_shots(self, game):
        game.projectiles[:] = [pr for pr in game.projectiles if pr["src"] is not self]

    def _bolt(self, game, x, y, vx, vy, dmg, r, life, kind=None):
        game.projectiles.append(dict(x=x, y=y, vx=vx, vy=vy, dmg=dmg, r=r,
                                     color=self.CUES[self.attack_name], life=life, src=self,
                                     style=kind))

    def attack_box(self):
        if self.attack_name == "slam":
            return pygame.Rect(int(self.x - 82), int(self.y - 32), 164, 32)
        if self.attack_name == "sweep":
            left = self.x - 18 if self.facing > 0 else self.x - 151
            return pygame.Rect(int(left), int(self.y - 78), 169, 78)
        if self.attack_name == "charge":
            return self.rect()
        return None

    def _release(self, game):
        a = self.attack_name
        x, y, f = self.x, self.y, self.facing
        if a == "slam":
            for side in (-1, 1):
                self._bolt(game, x + side * 64, y - 13, side * 300, 0, 12, 13, 1.18, "wave")
            game.audio.sfx("heavy_hit")
            game.fx.shake(5, .22)
        elif a == "volley":
            for vy in (-85, 0, 85):
                self._bolt(game, x + f * 48, y - 46, f * 275, vy, 11, 9, 1.2)
            game.audio.sfx("bolt")
        elif a == "ring":
            # Even angles leave a consistent high escape lane near the core.
            for i in range(8):
                angle = (i + .5) * math.tau / 8
                self._bolt(game, x, y - 62, math.cos(angle) * 230,
                           math.sin(angle) * 230, 10, 8, .95)
            game.audio.sfx("boom")
        elif a == "sweep":
            game.audio.sfx("heavy_hit")
        elif a == "charge":
            self.vx = self.facing * self.CHARGE_SPEED
            game.audio.sfx("roar")

    def update(self, dt, p, game):
        if self.state == "dying":
            self._clear_shots(game)
            self.death_t -= dt
            self.vy = min(900, self.vy + GRAVITY * dt)
            self.y += self.vy * dt
            return
        frac = self.hp / self.max_hp
        new_phase = 3 if frac <= .33 else 2 if frac <= .66 else 1
        if new_phase != self.phase:
            self.phase, self.pattern_idx = new_phase, 0
            self.state, self.t = "phase", 1.2
            self.invuln_t = self.t
            self.vx = self.vy = 0
            self.attack_name = None
            self.hit_set.clear()
            self._clear_shots(game)
            game.audio.sfx("roar")
            game.fx.shake(5, .28)
            game.fx.burst(self.x, self.y - 60, (255, 140, 40), 20, 290, 5, .6)
        self.t -= dt
        self.vx = 0
        if self.state in ("intro", "phase"):
            self.invuln_t = max(0, self.t)
            if self.t <= 0:
                self.state, self.t = "approach", .18
        elif self.state == "approach" and self.t <= 0:
            pattern = self.PATTERNS[self.phase - 1]
            a = pattern[self.pattern_idx % len(pattern)]
            dx = p.x - self.x
            self.facing = 1 if dx >= 0 else -1
            if abs(dx) > self.MOVES[a][3]:
                self.vx = self.facing * self.def_["speed"]
            else:
                self.attack_name = a
                self.pattern_idx += 1
                self.state, self.t = "telegraph", self.MOVES[a][0]
                self.hit_set.clear()
                game.audio.sfx(self.SOUNDS[a])
        elif self.state == "telegraph" and self.t <= 0:
            self.state, self.t = "attack", self.MOVES[self.attack_name][1]
            self._release(game)
        elif self.state == "attack" and self.attack_name == "charge":
            self.vx = self.facing * self.CHARGE_SPEED
        elif self.state == "recover" and self.t <= 0:
            self.state, self.t = "approach", .18
            self.attack_name = None

        self.vy = min(1400, self.vy + GRAVITY * dt)
        self.on_ground, _ = game.level.move_entity(self, dt)
        # Keep the Warden inside the sill while allowing the player to retreat.
        clamped = max(ARENA_START + self.hw, min(ARENA_RIGHT - self.hw, self.x))
        at_wall = self.vx == 0 or clamped != self.x
        self.x = clamped
        if self.state == "attack":
            box = self.attack_box()
            dmg = {"slam": 14, "sweep": 14, "charge": 18}.get(self.attack_name)
            if box is not None and p not in self.hit_set:
                if combat.enemy_hit_player(game, self, dmg, box):
                    self.hit_set.add(p)
            if self.t <= 0 or (self.attack_name == "charge" and at_wall):
                self.state, self.t = "recover", self.MOVES[self.attack_name][2]
                self.vx = 0
                if self.attack_name == "charge" and at_wall:
                    game.audio.sfx("heavy_hit")
                    game.fx.shake(5, .22)

    def draw(self, surf, cam, time, pixel=False, *, cues=True):
        ox, oy = cam.offset()
        x = int(self.x - ox)
        y = int(self.y - oy)
        f = self.facing
        tele = self.state == "telegraph"
        core = {1: (255, 140, 40), 2: (255, 90, 60), 3: (255, 60, 120)}[self.phase]
        if tele:
            core = self.CUES[self.attack_name]
        elif self.state == "recover":
            core = (255, 245, 174)
        elif self.state in ("intro", "phase"):
            core = (176, 168, 204)
        if pixel:
            from game_sprites import place, warden

            if not (-150 < x < surf.get_width()+150):
                return
            mood = self.attack_name if tele or self.state == "attack" else self.state
            release = self.state == "attack"
            import art_assets
            index = art_assets.core_index(core)
            clip, progress, beat = None, None, 0
            if index is not None:
                if self.state == "telegraph":
                    clip = f"{mood}_core{index}"
                    progress = 1 - _clamp01(self.t / self.MOVES[mood][0])
                elif self.state == "attack":
                    clip = f"{mood}_core{index}_release"
                    progress = 1 - _clamp01(self.t / self.MOVES[mood][1])
                elif self.state == "recover":
                    clip = f"recover_core{EXPOSED_CORE}"
                    progress = 1 - _clamp01(self.t / self.MOVES[self.attack_name][2])
                elif mood == "approach":
                    clip = f"approach_core{index}"
                    progress = (self.x % 64) / 64
                else:
                    clip = f"{mood}_core{index}"
            image = (art_assets.frame("warden", clip, facing=f, beat=beat,
                                      progress=progress) if clip else None)
            if image is not None:
                art_assets.place(surf, "warden", clip, x, y, image, facing=f)
            else:
                place(surf, warden(mood, f, core, beat, release), x, y)
        else:
            # legs
            pygame.draw.rect(surf, (70, 52, 58), (x - 34, y - 34, 24, 34))
            pygame.draw.rect(surf, (70, 52, 58), (x + 10, y - 34, 24, 34))
            # torso furnace
            pygame.draw.rect(surf, (96, 66, 60), (x - 44, y - 112, 88, 84), border_radius=10)
            pygame.draw.rect(surf, (60, 42, 44), (x - 44, y - 70, 88, 10))
            # glowing core
            r = 20 + int(3 * math.sin(time * 6))
            pygame.draw.circle(surf, core, (x, y - 88), r)
            pygame.draw.circle(surf, (255, 240, 200), (x, y - 88), r // 2)
            # arms
            arm_y = y - 70
            if tele:
                arm_y = y + {"slam": -135, "sweep": -91, "charge": -56,
                             "volley": -109, "ring": -112}[self.attack_name]
            pygame.draw.rect(surf, (84, 58, 54), (x + f * 44 - 8, arm_y, 16, 46))
            pygame.draw.circle(surf, (120, 84, 70), (x + f * 44, arm_y + 52), 13)
            # head
            pygame.draw.rect(surf, (96, 66, 60), (x - 16, y - 128, 32, 20), border_radius=6)
            pygame.draw.rect(surf, core, (x + (4 if f > 0 else -12), y - 122, 9, 4))
        if cues:
            self.draw_cues(surf, cam)

    def draw_cues(self, surf, cam):
        if self.state not in ('telegraph', 'attack', 'recover'):
            return
        ox, oy = cam.offset()
        x, y = int(self.x-ox), int(self.y-oy)
        if not -325 < x < surf.get_width()+325:
            return
        if self.state == 'recover':
            pygame.draw.arc(surf, (255,245,174), (x-26,y-112,52,48), .3, 5.6, 3)
        else:
            color = self.CUES[self.attack_name]
            if self.state == 'attack':
                color = tuple(round(c*.8) for c in color)
            self._draw_tell(surf, ox, oy, x, y, color)

    def _draw_tell(self, surf, ox, oy, x, y, color):
        a, f = self.attack_name, self.facing
        box = self.attack_box()
        if a == "slam":
            pygame.draw.line(surf, color, (x - 108, y - 5), (x + 108, y - 5), 3)
            for side in (-1, 1):
                tip = x + side * 109
                pygame.draw.lines(surf, color, False, ((tip-side*9,y-12),(tip,y-5),(tip-side*9,y)), 2)
        elif a == "sweep":
            pygame.draw.rect(surf, color, box.move(-int(ox), -int(oy)), 2, border_radius=6)
        elif a == "charge" and self.state == "telegraph":
            end = max(ARENA_START, min(ARENA_RIGHT, self.x + f * 290)) - int(ox)
            pygame.draw.line(surf, color, (x, y - 8), (end, y - 8), 3)
            for pos in range(35, int(abs(end - x)), 38):
                tip = x + f * pos
                pygame.draw.lines(surf, color, False, ((tip-f*9,y-16),(tip,y-8),(tip-f*9,y)), 2)
        elif a == "charge":
            pygame.draw.rect(surf, color, box.move(-int(ox), -int(oy)), 2)
        elif a == "volley":
            for offset in (-21, 0, 21):
                pygame.draw.line(surf, color, (x + f*48, y-46), (x + f*125, y-46+offset), 2)
        elif a == "ring":
            pygame.draw.circle(surf, color, (x, y-62), 63, 2)
            for i in range(8):
                angle = (i + .5) * math.tau / 8
                pygame.draw.circle(surf, color, (int(x + 63*math.cos(angle)), int(y-62 + 63*math.sin(angle))), 4)
