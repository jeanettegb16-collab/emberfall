"""Level: hand-built geometry, entity collision integration, checkpoints,
pickups and all environment rendering (parallax included)."""
import math
import pygame
import extra_art
import scene_art
from data import (SOLIDS, ONEWAYS, SPIKES, LAVA, CHECKPOINTS, COINS, HEALS,
                  RELIC_PICKUPS, GROUND_Y, VIEW_W, VIEW_H, WORLD_W, ARENA_START, ROOMS, ENCOUNTERS)


# Legacy mirror of the active camera's shake, kept for any existing reader.
camera_shake = [0.0, 0.0]


camera_offset = [0, 0]


def make_camera():
    class Cam:
        def __init__(self):
            self.x = 0.0
            self.y = 0.0
            self._mag = 0.0
            self._t = 0.0
            self._dur = .25
            self.shake_xy = [0.0, 0.0]

        def shake(self, mag, dur=.25):
            self._mag = max(self._mag, mag)
            self._t = max(self._t, dur)
            self._dur = self._t          # decay is normalised by the active duration

        def settle(self):
            """Zero the shake; used on new game, load and retry."""
            self._mag = self._t = 0.0
            self._dur = .25
            self.shake_xy = [0.0, 0.0]
            camera_shake[0] = camera_shake[1] = 0.0

        def update(self, target_x, dt):
            # smooth follow with slight look-ahead handled by caller
            self.x += (target_x - self.x) * min(1.0, dt * 8)
            self.x = max(0.0, min(WORLD_W - VIEW_W, self.x))
            if self._t > 0:
                self._t -= dt
                k = self._mag * max(0.0, self._t / self._dur)
                self.shake_xy[0] = (random.uniform(-1, 1) * k)
                self.shake_xy[1] = (random.uniform(-1, 1) * k)
            else:
                self._mag = 0.0
                self.shake_xy[0] = self.shake_xy[1] = 0.0
            camera_shake[0], camera_shake[1] = self.shake_xy

        def offset(self):
            return (self.x + self.shake_xy[0], self.y + self.shake_xy[1])

    import random
    return Cam()


class Level:
    def __init__(self):
        from environment_art import PASSAGES

        self.solids = [pygame.Rect(*s) for s in SOLIDS]
        self.passage_lintels = tuple(pygame.Rect((x-half)*2,0,4*half,lintel*2)
                                     for x, half, lintel in PASSAGES)
        self.solids.extend(self.passage_lintels)
        self.oneways = [pygame.Rect(*o) for o in ONEWAYS]
        self.spikes = [pygame.Rect(*s) for s in SPIKES]
        self.lava = [pygame.Rect(*l) for l in LAVA]
        self.checkpoints = [dict(c, active=False) for c in CHECKPOINTS]
        self.coins = [dict(id=c[0], x=c[1], y=c[2], v=c[3], taken=False) for c in COINS]
        self.heals = [dict(id=h[0], x=h[1], y=h[2], taken=False) for h in HEALS]
        self.relics = [dict(id=r[0], key=r[1], x=r[2], y=r[3], taken=False) for r in RELIC_PICKUPS]
        self._pre = None
        self.bulkheads = {key: dict(x=x, open=0.0, cleared=False,
                                   collider=pygame.Rect(x - 13, 0, 26, GROUND_Y))
                          for key, x, _ in ENCOUNTERS}

    def room_at(self, x):
        return next((r for r in ROOMS if r[1] <= x < r[2]), ROOMS[-1] if x > 0 else ROOMS[0])

    def collision_solids(self):
        yield from self.solids
        for gate in self.bulkheads.values():
            if gate['open'] < 1:
                yield gate['collider']

    def draw_bulkheads(self, surf, cam, t):
        ox, oy = cam.offset()
        for gate in self.bulkheads.values():
            x, floor = round(gate['x'] - ox), round(GROUND_Y - oy)
            if not -130 < x < VIEW_W + 130:
                continue
            opened = gate['open']
            steel, brass = (66, 57, 54), (146, 111, 73)
            jamb_art = scene_art.frame(extra_art.BULKHEAD_JAMB)
            for side in (-1, 1):
                jamb = x + 48 * side
                if jamb_art is not None:
                    surf.blit(jamb_art, jamb_art.get_rect(midbottom=(jamb, floor)))
                    continue
                pygame.draw.rect(surf, (27,26,30), (jamb-15, floor-645, 30, 641))
                pygame.draw.rect(surf, steel, (jamb-10, floor-625, 20, 625))
                pygame.draw.line(surf, brass, (jamb-9, floor-615), (jamb-9, floor-2), 2)
                for y in range(floor-276, floor-15, 38):
                    pygame.draw.circle(surf, brass, (jamb, y), 3)
            if opened < 1:
                # The panel never leaves a Knight-sized gap until collision clears.
                bottom = floor - round(50 * opened)
                panel = scene_art.frame(extra_art.BULKHEAD_PANEL)
                if panel is not None:
                    visible = max(0, bottom - (floor - 640))
                    surf.blit(panel, (x - panel.get_width() // 2, floor - 640),
                              (0, 0, panel.get_width(), min(visible, panel.get_height())))
                else:
                    pygame.draw.rect(surf, (38,33,35), (x-36, floor-640, 72, bottom-floor+640))
                    for y in range(bottom-10, floor-642, -20):
                        pygame.draw.rect(surf, steel, (x-34, y-12, 68, 12))
                        pygame.draw.line(surf, brass, (x-32,y-12),(x+31,y-12),2)
            lamp = (139, 248, 188) if opened == 1 else (255, 198, 112) if gate['cleared'] else (245, 95, 60)
            lamp_art = scene_art.frame(extra_art.bulkhead_lamp(gate['cleared'], opened))
            if lamp_art is not None:
                surf.blit(lamp_art, lamp_art.get_rect(center=(x, floor - 241)))
            else:
                pygame.draw.rect(surf, (32,28,28), (x-26,floor-250,52,19))
                for dx in (-14,0,14):
                    pygame.draw.circle(surf, lamp, (x+dx,floor-241), 4)


    # -------------------------------------------------------------- physics --
    def oneway_under(self, e):
        r = e.rect()
        return next((o.top for o in self.oneways if abs(e.y - o.top) <= 2
                     and r.right > o.left and r.left < o.right), None)

    def move_entity(self, e, dt):
        """Integrate e (x=feet center, y=feet bottom, hw/hh half-width/height,
        vx/vy) against gravity-free geometry. Returns (on_ground, hit_head)."""
        on_ground = False
        hit_head = False
        # X axis
        e.x += e.vx * dt
        r = e.rect()
        for s in self.collision_solids():
            if r.colliderect(s):
                if e.vx > 0:
                    e.x = s.left - e.hw - .01
                elif e.vx < 0:
                    e.x = s.right + e.hw + .01
                else:
                    continue
                e.vx = 0
                r = e.rect()
        # Y axis
        prev_bottom = e.y
        e.y += e.vy * dt
        r = e.rect()
        for s in self.collision_solids():
            if e.vy > 0:
                # extend a few px down so the sub-pixel gap left by int() rect
                # truncation + the -0.01 snap can't break grounding (floor grind)
                r2 = r.inflate(0, 4)
                if r2.colliderect(s):
                    e.y = s.top - .01
                    on_ground = True
                    e.vy = 0
                    r = e.rect()
            elif e.vy == 0:
                # resting/zero-velocity (e.g. mid-dash): stay grounded if the
                # tolerance rect touches the solid, so grounding doesn't drop
                r2 = r.inflate(0, 4)
                if r2.colliderect(s):
                    on_ground = True
            elif e.vy < 0 and r.colliderect(s):
                e.y = s.bottom + e.hh + .01
                hit_head = True
                e.vy = 0
                r = e.rect()
        if e.vy >= 0 and not on_ground:
            drop_top = getattr(e, "drop_top", None)
            for o in self.oneways:
                if o.top == drop_top:
                    continue
                # Use the float feet: the integer rect can miss both a
                # subpixel landing and the snapped height during a dash.
                if prev_bottom <= o.top + 2 and e.y >= o.top - .01 and r.right > o.left and r.left < o.right:
                    e.y = o.top - .01
                    e.vy = 0
                    on_ground = True
                    break
        return on_ground, hit_head

    def point_in_solid(self, x, y):
        for s in self.collision_solids():
            if s.collidepoint(x, y):
                return True
        return False

    # ------------------------------------------------------------- hazards --
    def hazard_hit(self, rect):
        """Returns 'spike', 'lava' or None."""
        for s in self.spikes:
            if rect.colliderect(s):
                return "spike"
        for l in self.lava:
            if rect.colliderect(l.inflate(0, -6)):
                return "lava"
        return None

    # -------------------------------------------------------------- pickups --
    def coin_at(self, x, y):
        for c in self.coins:
            if not c["taken"] and abs(c["x"] - x) < 26 and abs(c["y"] - y) < 30:
                return c
        return None

    def heal_at(self, x, y):
        for h in self.heals:
            if not h["taken"] and abs(h["x"] - x) < 28 and abs(h["y"] - y) < 34:
                return h
        return None

    def relic_at(self, x, y):
        for r in self.relics:
            if not r["taken"] and abs(r["x"] - x) < 28 and abs(r["y"] - y) < 34:
                return r
        return None

    def respawn_heals(self):
        for h in self.heals:
            h["taken"] = False

    # -------------------------------------------------------------- drawing --
    def _prep(self):
        if self._pre is not None:
            return
        sky = pygame.Surface((VIEW_W, VIEW_H))
        top = (14, 10, 26)
        bot = (52, 26, 30)
        for y in range(VIEW_H):
            f = y / VIEW_H
            c = tuple(int(top[i] + (bot[i] - top[i]) * f) for i in range(3))
            pygame.draw.line(sky, c, (0, y), (VIEW_W, y))
        # far mountains layer (tiled)
        far = pygame.Surface((1600, VIEW_H), pygame.SRCALPHA)
        pts = []
        x = 0
        import random
        rnd = random.Random(3)
        while x < 1600:
            w = rnd.randint(140, 260)
            h = rnd.randint(180, 380)
            pts.append((x, VIEW_H - 140))
            pts.append((x + w // 2, VIEW_H - 140 - h))
            x += w
            pts.append((x, VIEW_H - 140))
        pygame.draw.polygon(far, (30, 22, 44, 255), pts)
        # mid ruins layer
        mid = pygame.Surface((1600, VIEW_H), pygame.SRCALPHA)
        rnd = random.Random(9)
        x = 40
        while x < 1560:
            w = rnd.randint(50, 110)
            h = rnd.randint(120, 300)
            y0 = VIEW_H - 60 - h
            pygame.draw.rect(mid, (44, 30, 40, 255), (x, y0, w, h))
            for wy in range(y0 + 18, VIEW_H - 80, 34):
                if rnd.random() < .35:
                    pygame.draw.rect(mid, (255, 120, 40, 90), (x + w // 2 - 3, wy, 6, 8))
            x += w + rnd.randint(30, 90)
        self._pre = (sky, far, mid)

    def draw(self, surf, cam, time):
        self._prep()
        sky, far, mid = self._pre
        surf.blit(sky, (0, 0))
        ox_far = int(-cam.x * .2) % 1600
        surf.blit(far, (-ox_far, 0))
        surf.blit(far, (-ox_far + 1600, 0))
        ox_mid = int(-cam.x * .5) % 1600
        surf.blit(mid, (-ox_mid, 0))
        surf.blit(mid, (-ox_mid + 1600, 0))

        ox, oy = cam.offset()
        view = pygame.Rect(int(ox), 0, VIEW_W, VIEW_H)

        # lava (animated glow)
        for l in self.lava:
            if not l.colliderect(view) and not l.inflate(40, 40).colliderect(view):
                continue
            s = pygame.Rect(l.x - ox, l.y - oy, l.w, l.h)
            glow = int(30 * math.sin(time * 5 + l.x))
            pygame.draw.rect(surf, (120 + glow, 40, 10), s)
            pygame.draw.rect(surf, (255, 120 + glow, 40), (s.x, s.y, s.w, 4))

        # The sill marks the encounter boundary without obstructing retreat.
        sx = int(ARENA_START - ox)
        if -36 < sx < VIEW_W + 36:
            floor = int(640 - oy)
            for side in (-1, 1):
                x = sx + side * 20
                pygame.draw.rect(surf, (91, 64, 64), (x - 3, floor - 74, 6, 74))
                pygame.draw.circle(surf, (252, 160, 87), (x, floor - 74), 4)
            pygame.draw.line(surf, (194, 122, 90), (sx - 24, floor - 3), (sx + 24, floor - 3), 3)

        # solids
        for s in self.solids:
            if not s.colliderect(view):
                continue
            r = pygame.Rect(s.x - ox, s.y - oy, s.w, s.h)
            arena = s.x >= ARENA_START
            base = (52, 40, 48) if not arena else (58, 36, 40)
            pygame.draw.rect(surf, base, r)
            pygame.draw.rect(surf, (96, 82, 92), (r.x, r.y, r.w, 3))
            for gx in range(r.x + 14, r.right - 8, 46):
                pygame.draw.line(surf, (40, 32, 40), (gx, r.y + 8), (gx - 6, r.bottom))

        # one-way beams
        for o in self.oneways:
            if not o.colliderect(view):
                continue
            r = pygame.Rect(o.x - ox, o.y - oy, o.w, o.h)
            pygame.draw.rect(surf, (86, 74, 92), r)
            pygame.draw.rect(surf, (150, 130, 150), (r.x, r.y, r.w, 3))
            pygame.draw.line(surf, (120, 60, 50), (r.x + 4, r.bottom), (r.x + 4, r.bottom + 8))
            pygame.draw.line(surf, (120, 60, 50), (r.right - 4, r.bottom), (r.right - 4, r.bottom + 8))

        # spikes
        for s in self.spikes:
            if not s.colliderect(view):
                continue
            x0 = int(s.x - ox)
            y0 = int(s.y - oy)
            for i in range(0, s.w, 12):
                pygame.draw.polygon(surf, (170, 160, 180),
                                    [(x0 + i, y0 + s.h), (x0 + i + 6, y0), (x0 + i + 12, y0 + s.h)])

        self.draw_pickups(surf, cam, time)

    def draw_pickups(self, surf, cam, time):
        ox, oy = cam.offset()
        view = pygame.Rect(int(ox), 0, VIEW_W, VIEW_H)
        # checkpoints / braziers
        for c in self.checkpoints:
            if not pygame.Rect(c["x"] - 30, c["y"] - 90, 60, 90).colliderect(view):
                continue
            x = int(c["x"] - ox)
            y = int(c["y"] - oy)
            name = extra_art.BRAZIER_LIT if c["active"] else extra_art.BRAZIER
            if scene_art.place(surf, name, x, y, time=time) is not None:
                continue
            pygame.draw.rect(surf, (70, 60, 74), (x - 4, y - 52, 8, 52))
            pygame.draw.polygon(surf, (90, 78, 94), [(x - 16, y - 52), (x + 16, y - 52), (x, y - 34)])
            if c["active"]:
                fl = int(6 * math.sin(time * 9 + x))
                pygame.draw.polygon(surf, (255, 170, 60), [(x - 8, y - 52), (x + 8, y - 52), (x + fl, y - 78)])
                pygame.draw.polygon(surf, (255, 230, 140), [(x - 4, y - 52), (x + 4, y - 52), (x + fl // 2, y - 66)])
            else:
                pygame.draw.rect(surf, (60, 50, 60), (x - 6, y - 58, 12, 6))

        # coins
        for c in self.coins:
            if c["taken"]:
                continue
            x = int(c["x"] - ox)
            y = int(c["y"] - oy + 4 * math.sin(time * 3 + c["x"]))
            if scene_art.place(surf, extra_art.PICKUPS['coin'], x, y, time=time) is not None:
                continue
            w = max(2, int(abs(math.sin(time * 4 + c["x"])) * (16 if c["v"] > 5 else 10)))
            col = (255, 190, 60) if c["v"] <= 5 else (255, 120, 40)
            pygame.draw.ellipse(surf, col, (x - w // 2, y - 8, w, 16))
            pygame.draw.ellipse(surf, (255, 240, 180), (x - w // 4, y - 5, max(1, w // 2), 10))

        # heal fruits
        for h in self.heals:
            if h["taken"]:
                continue
            x = int(h["x"] - ox)
            y = int(h["y"] - oy + 4 * math.sin(time * 3 + h["x"]))
            if scene_art.place(surf, extra_art.PICKUPS['heal'], x, y, time=time) is not None:
                continue
            pygame.draw.circle(surf, (255, 80, 90), (x, y), 10)
            pygame.draw.circle(surf, (255, 160, 170), (x - 3, y - 3), 3)
            pygame.draw.ellipse(surf, (120, 200, 90), (x - 2, y - 18, 10, 8))

        # relics
        for r in self.relics:
            if r["taken"]:
                continue
            x = int(r["x"] - ox)
            y = int(r["y"] - oy + 5 * math.sin(time * 2.4 + r["x"]))
            if scene_art.place(surf, extra_art.PICKUPS['relic'], x, y, time=time) is not None:
                continue
            col = {"swift": (160, 220, 255), "heart": (255, 90, 80), "ward": (170, 130, 255)}.get(r["key"], (200, 200, 200))
            pygame.draw.polygon(surf, col, [(x, y - 14), (x + 11, y), (x, y + 14), (x - 11, y)])
            pygame.draw.polygon(surf, (255, 255, 255), [(x, y - 6), (x + 5, y), (x, y + 6), (x - 5, y)], 2)
