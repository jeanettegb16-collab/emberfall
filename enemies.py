"""Enemy AI: a shared state machine core plus five distinct archetypes and
the multi-phase boss. States: idle, chase, telegraph, attack, recover,
hitstun, dying.
"""
import math
import random
import pygame
from data import ENEMIES, BOSS, GRAVITY
import combat

_uid = [0]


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
    def draw(self, surf, cam, time):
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
    def __init__(self, x, y):
        super().__init__("herald", x, y)   # reuse core fields
        self.def_ = dict(BOSS)
        self.kind = "boss"
        self.hw, self.hh = BOSS["w"] // 2, BOSS["h"]
        self.hp = self.max_hp = BOSS["hp"]
        self.base_dmg = 1.6
        self.state = "intro"
        self.t = 1.4
        self.phase = 1
        self.attack_name = None
        self.charge_vx = 0
        self.spawned = False

    @property
    def phase_mult(self):
        return {1: 1.0, 2: .85, 3: .7}[self.phase]

    def update(self, dt, p, game):
        if self.state == "dying":
            self.death_t -= dt
            self.vy = min(900, self.vy + GRAVITY * dt)
            self.x += self.vx * dt
            self.y += self.vy * dt
            if random.random() < .3:
                game.fx.burst(self.x, self.y - 60, (255, 120, 40), 4, 200, 5, .5)
            return
        # phase transitions
        frac = self.hp / self.max_hp
        new_phase = 1 if frac > .66 else (2 if frac > .33 else 3)
        if new_phase != self.phase:
            self.phase = new_phase
            self.state = "phase"
            self.t = 1.2
            self.invuln_t = 1.2
            self.vx = self.vy = self.hitstun = 0.0
            self.attack_name = None
            self.hit_set.clear()
            game.audio.sfx("roar")
            game.fx.shake(10, .5)
            game.fx.burst(self.x, self.y - 60, (255, 140, 40), 30, 400, 6, .8)
        if getattr(self, "invuln_t", 0) > 0:
            self.invuln_t -= dt
        if self.state == "hitstun" and self.hitstun <= 0:
            self.state = "idle"
            self.cd = .4
        dist = abs(p.x - self.x)
        if self.hitstun > 0 and self.state != "charge":
            self.hitstun -= dt
            self.vx *= .9
        elif self.state in ("intro", "phase"):
            self.t -= dt
            if self.t <= 0:
                self.state = "idle"
                self.cd = .5
        elif self.state == "idle":
            self.cd -= dt
            self.facing = 1 if p.x > self.x else -1
            if self.cd <= 0:
                self._pick_attack(p, game)
        elif self.state == "chase":
            self.facing = 1 if p.x > self.x else -1
            self.vx = self.facing * self.def_["speed"]
            if dist < 130:
                self._pick_attack(p, game)
        elif self.state == "telegraph":
            self.t -= dt
            self.vx *= .85
            if self.attack_name == "charge":
                pass
            if self.t <= 0:
                self.state = "attack"
                a = self.attack_name
                if a == "slam":
                    self.t = .25
                    game.audio.sfx("heavy_hit")
                    game.fx.shake(12, .35)
                    for dx in (-1, 1):
                        game.projectiles.append(dict(x=self.x + dx * 40, y=self.y - 14,
                                                     vx=dx * 280, vy=0, dmg=12, r=16,
                                                     color=(255, 140, 50), life=1.1, src=self))
                elif a == "charge":
                    self.t = .9
                    self.charge_vx = self.facing * 780
                    game.audio.sfx("roar")
                    game.fx.shake(6, .3)
                else:
                    self.t = self.def_["dmg"] and .3
        elif self.state == "attack":
            self.t -= dt
            a = self.attack_name
            if a == "slam":
                box = pygame.Rect(int(self.x - 120), int(self.y - 110), 240, 110)
                if p not in self.hit_set and combat.enemy_hit_player(game, self, 16, box):
                    self.hit_set.add(p)
            elif a == "sweep":
                left = self.x - 20 if self.facing > 0 else self.x - 160
                box = pygame.Rect(int(left), int(self.y - 100), 180, 100)
                if p not in self.hit_set and combat.enemy_hit_player(game, self, 14, box):
                    self.hit_set.add(p)
            elif a == "volley":
                if not self.bolt_fired:
                    self.bolt_fired = True
                    for i in range(5):
                        game.projectiles.append(dict(x=self.x + self.facing * 30, y=self.y - 80,
                                                     vx=self.facing * (240 + i * 60), vy=-60 - i * 30,
                                                     dmg=10, r=9, color=(255, 120, 40), life=2.0, src=self))
                    game.audio.sfx("bolt")
            elif a == "charge":
                if self.charge_vx != 0:
                    self.vx = self.charge_vx
                box = self.rect()
                if p not in self.hit_set and combat.enemy_hit_player(game, self, 20, box):
                    self.hit_set.add(p)
            elif a == "ring":
                if not self.bolt_fired:
                    self.bolt_fired = True
                    for i in range(12):
                        ang = i / 12 * 6.283
                        game.projectiles.append(dict(x=self.x, y=self.y - 60,
                                                     vx=math.cos(ang) * 300, vy=math.sin(ang) * 300,
                                                     dmg=9, r=8, color=(255, 170, 60), life=1.6, src=self))
                    game.audio.sfx("boom")
            if self.t <= 0:
                self.state = "recover"
                self.t = .5 * self.phase_mult
        elif self.state == "recover":
            self.t -= dt
            self.vx *= .85
            if self.t <= 0:
                self.state = "chase" if dist > 130 else "idle"
                self.cd = random.uniform(.4, .9) * self.phase_mult
        # gravity + move; charge ends on wall impact or timeout
        if self.attack_name == "charge" and self.state == "attack":
            self.vy = 0
        else:
            self.vy = min(1400, self.vy + GRAVITY * dt)
        self.on_ground, _ = game.level.move_entity(self, dt)
        if self.state == "attack" and self.attack_name == "charge" \
                and (self.t <= 0 or self.vx == 0):
            self.state = "recover"
            self.t = .6
            game.fx.shake(8, .3)

    def _pick_attack(self, p, game):
        opts = {1: ["slam", "sweep", "summon"],
                2: ["slam", "sweep", "volley", "charge"],
                3: ["slam", "sweep", "volley", "charge", "ring"]}[self.phase]
        a = random.choice(opts)
        if a == "summon":
            if not self.spawned:
                self.spawned = True
                for dx in (-160, 160):
                    game.spawn_enemy("ashling", self.x + dx)
                self.state = "recover"
                self.t = .8
                game.audio.sfx("roar")
                return
            a = random.choice([o for o in opts if o != "summon"])
        self.attack_name = a
        self.bolt_fired = False
        self.hit_set = set()
        tele = {"slam": .6, "sweep": .45, "volley": .7, "charge": .8, "ring": .6}[a] * self.phase_mult
        self.state = "telegraph"
        self.t = tele
        if a == "charge":
            game.fx.shake(4, .3)

    def draw(self, surf, cam, time):
        ox, oy = cam.offset()
        x = int(self.x - ox)
        y = int(self.y - oy)
        f = self.facing
        tele = self.state == "telegraph"
        core = {1: (255, 140, 40), 2: (255, 90, 60), 3: (255, 60, 120)}[self.phase]
        if tele and int(time * 16) % 2 == 0:
            core = (255, 240, 180)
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
        arm_y = y - 96 if self.state == "telegraph" and self.attack_name in ("slam", "sweep") else y - 70
        pygame.draw.rect(surf, (84, 58, 54), (x + f * 44 - 8, arm_y, 16, 46))
        pygame.draw.circle(surf, (120, 84, 70), (x + f * 44, arm_y + 52), 13)
        # head
        pygame.draw.rect(surf, (96, 66, 60), (x - 16, y - 128, 32, 20), border_radius=6)
        pygame.draw.rect(surf, core, (x + (4 if f > 0 else -12), y - 122, 9, 4))
        if tele:
            pygame.draw.circle(surf, (255, 220, 80, 255), (x, y - 60), int(50 + 10 * math.sin(time * 10)), 3)
