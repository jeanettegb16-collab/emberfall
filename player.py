"""Player controller: movement (accel, variable jump, coyote time, dash with
i-frames, input buffering) and the data-driven attack state machine.
"""
import math
import pygame
from data import WEAPONS, WEAPON_ORDER, GRAVITY, GROUND_Y
import combat


RUN_SPEED = 340
GROUND_ACCEL, GROUND_BRAKE, GROUND_REVERSE = 6600, 8500, 8500
AIR_ACCEL, AIR_BRAKE = 2400, 950
ARC_RECHARGE_DELAY, ARC_RECHARGE_RATE = 1.10, 20
STEP_LENGTH = 46  # world pixels between foot plants


def approach(value, target, change):
    return min(value + change, target) if value < target else max(value - change, target)


class Player:
    def __init__(self, game):
        self.g = game
        self.x, self.y = 120.0, float(GROUND_Y)
        self.vx = self.vy = 0.0
        self.hw, self.hh = 17, 56
        self.facing = 1
        self.on_ground = True       # the gate spawn already stands on the floor
        self.coyote = 0.0
        self.jump_buf = 0.0
        self.guarding = self.crouching = False
        self.drop_top = None
        self.jumps = 0            # air jumps used since last landing (double jump)
        self.hp = self.max_hp = 100
        self.stamina = self.max_stamina = 100
        self.weapon_idx = 0
        self.refill_energy()
        self.atk = None          # {weapon, stage, air, phase, t, data, hitset}
        self.dash_t = 0.0
        self.dash_cd = 0.0
        self.dash_jump = False    # jump press retained across an active dash
        self.invuln = 0.0
        self.hurt_t = 0.0
        self.hit_flash = 0.0
        self.combo = 0
        self.combo_t = 0.0
        self.sparks = 0
        self.walk_phase = 0.0
        self.land_pose_t = self.hit_pose_t = 0.0
        self.hit_pose = None
        self.death_visual_y = None
        self._was_air = False
        self._trail_on = False

    # ------------------------------------------------------------ stats -----
    def recalc(self):
        u = self.g.upgrades
        relics = self.g.relics
        self.max_hp = 100 + 20 * u.get("vitality", 0) + (25 if "heart" in relics else 0)
        self.hp = min(self.hp, self.max_hp)

    def dmg_mult(self):
        return 1 + .1 * self.g.upgrades.get("edge", 0)

    def stamina_regen(self):
        return 32 * (1 + .25 * self.g.upgrades.get("breath", 0))

    def dash_cost(self):
        return 25 * (.7 if "swift" in self.g.relics else 1.0)

    # ------------------------------------------------------------ shapes ----
    def rect(self):
        return pygame.Rect(int(self.x - self.hw), int(self.y - self.hh), self.hw * 2, self.hh)

    def hurtbox(self):
        h = self.hh - (19 if self.crouching else 6)
        return pygame.Rect(int(self.x - self.hw + 4), int(self.y - h), self.hw * 2 - 8, h)

    # ------------------------------------------------------------- attacks --
    @property
    def wkey(self):
        return WEAPON_ORDER[self.weapon_idx]

    def refill_energy(self):
        self.energy = self.max_energy = 100
        self.energy_delay = self.energy_denied = 0.0

    def arc_aim(self, target):
        if target is None:
            return float(self.facing), 0.0
        ox, oy = self.g.cam.offset()
        dx, dy = target[0] + ox - self.x, target[1] + oy - (self.y - 34)
        length = math.hypot(dx, dy)
        return (dx / length, dy / length) if length > .01 else (float(self.facing), 0.0)

    def start_attack(self, kind, stage=0):
        w = WEAPONS[self.wkey]
        air = not self.on_ground
        arc = self.wkey == "arc"
        d = w["air"] if air and not arc else w["combo"][stage] if kind == "light" else w["heavy"]
        if arc:
            if self.energy < d["energy"]:
                self.energy_denied = .55
                self.g.audio.sfx("switch")
                return False
            self.energy -= d["energy"]
            self.energy_delay = ARC_RECHARGE_DELAY
            self.energy_denied = 0
        else:
            if self.stamina < d["cost"]:
                return False
            self.stamina -= d["cost"]
        self.atk = dict(weapon=self.wkey, kind=kind, stage=stage, air=air, phase="startup", t=0.0,
                        data=d, hitset=set())
        if arc:
            aim = self.arc_aim(self.g.inp.pointer)
            self.atk["aim"] = aim
            if abs(aim[0]) > .06:
                self.facing = 1 if aim[0] > 0 else -1
        if not air:
            self.vx = 0.0
        return True

    def _cancel_to(self, inp, now):
        """Buffered next combo stage / heavy during recovery."""
        a = self.atk
        if a["weapon"] == "arc":
            return False
        W = WEAPONS[a["weapon"]]
        if not a["air"] and self.on_ground:
            nxt = a["stage"] + 1
            if a.get("kind") == "light" and nxt < len(W["combo"]) \
                    and inp.take("light", .2, now) and self.start_attack("light", nxt):
                return True
            if inp.take("heavy", .2, now) and self.start_attack("heavy"):
                return True
        return False

    def _launch(self, air):
        """Apply a jump launch; air=True is the double jump."""
        if air:
            self.vy = -760
            self.jumps += 1
            self.g.audio.sfx("djump")
        else:
            self.vy = -830
            self.jumps = 0
            self.g.audio.sfx("jump")
        self.on_ground = False
        self.coyote = 0.0
        self.jump_buf = 0.0

    # ------------------------------------------------------------- update ---
    def update(self, dt, inp, now):
        g = self.g
        self.coyote -= dt
        self.jump_buf -= dt
        self.dash_cd -= dt
        self.invuln -= dt
        self.hurt_t -= dt
        self.hit_flash -= dt
        self.combo_t -= dt
        self.land_pose_t -= dt
        self.hit_pose_t -= dt
        self.energy_delay -= dt
        self.energy_denied -= dt
        if self.energy_delay <= 0 and not (self.atk and self.atk["weapon"] == "arc"):
            self.energy = min(self.max_energy, self.energy + ARC_RECHARGE_RATE * dt)
        if self.combo_t <= 0:
            self.combo = 0

        guarding = "block" in inp.held
        free = self.atk is None and self.dash_t <= 0 and self.hurt_t <= 0
        self.guarding = guarding and free and self.on_ground and self.stamina > 0
        self.crouching = (not guarding and free and self.on_ground and "crouch" in inp.held)
        if self.crouching and inp.take("crouch", .14, now):
            self.drop_top = g.level.oneway_under(self)
            if self.drop_top is not None:
                self.on_ground = self.crouching = False
                self.coyote = 0
                self.vy = max(self.vy, 110)
        if guarding:
            self.jump_buf = 0
            self.dash_jump = False

        # jump buffering (press event sets jump_buf)
        jump_pressed = not guarding and not (self.atk and self.atk["weapon"] == "arc") and inp.take("jump", .12, now)
        jumped = False
        if self.dash_t > 0:
            # Retain the press until the dash releases vertical movement.
            self.dash_jump |= jump_pressed
        else:
            if jump_pressed:
                self.jump_buf = .12
            grounded = self.on_ground or self.coyote > 0
            if self.jump_buf > 0 and (grounded or self.jumps < 1):
                self._launch(not grounded)
                jumped = True
        if "jump" in inp.just_released and self.vy < -320:
            self.vy = -320                       # variable jump height

        intent = int("right" in inp.held) - int("left" in inp.held)
        if (guarding or self.crouching) and intent and free:
            self.facing = intent
        if self.crouching or (guarding and self.on_ground):
            intent = 0
        walking = False
        atk = self.atk
        if atk is not None:
            d = atk["data"]
            atk["t"] += dt
            lunging = atk["phase"] == "active" and not atk["air"] and d.get("lunge", 0)
            if not lunging and self.hurt_t <= 0:
                self.vx = approach(self.vx, 0, (GROUND_BRAKE if self.on_ground else AIR_BRAKE) * dt)
            if atk["phase"] == "startup":
                if self.wkey == "lance" and not atk["air"] and atk["t"] > d["startup"] * .5:
                    self.invuln = max(self.invuln, .12)   # lance thrust i-frames
                if atk["t"] >= d["startup"]:
                    atk["phase"] = "active"
                    atk["t"] = 0.0
                    if atk["weapon"] == "arc":
                        if self.hurt_t > 0:
                            self.atk = None
                        else:
                            combat.fire_arc(self, g, atk)
                    else:
                        g.audio.sfx("swing_" + atk["weapon"])
            elif atk["phase"] == "active" and atk["weapon"] == "arc":
                if atk["t"] >= d["active"]:
                    atk["phase"], atk["t"] = "recovery", 0.0
            elif atk["phase"] == "active":
                if lunging and self.hurt_t <= 0:
                    self.vx = self.facing * lunging
                combat.resolve_player_hits(self, g)
                # weapon trail
                tipx = self.x + self.facing * (20 + d["box"][0] * .7)
                tipy = self.y - 34 + math.sin(atk["t"] * 40) * 8
                if not self._trail_on:
                    g.fx.trail_start(WEAPONS[self.wkey]["color"])
                    self._trail_on = True
                g.fx.trail_point(tipx, tipy)
                if atk["t"] >= d["active"]:
                    atk["phase"] = "recovery"
                    atk["t"] = 0.0
                    g.fx.trail_end()
                    self._trail_on = False
            else:  # recovery - cancel windows
                if not self._cancel_to(inp, now) and atk["t"] >= d["recovery"]:
                    self.atk = None
        else:
            if self.dash_t > 0:
                self.dash_t -= dt
                self.vx = self.facing * 720
                self.vy = 0.0
                if self.dash_t <= 0 and self.dash_jump:
                    self.dash_jump = False
                    grounded = self.on_ground or self.coyote > 0
                    if grounded or self.jumps < 1:
                        self._launch(not grounded)
                        if 'jump' not in inp.held:
                            self.vy = -320
            elif self.hurt_t <= 0:
                if self.on_ground:
                    rate = GROUND_BRAKE if not intent else GROUND_REVERSE if self.vx * intent < 0 else GROUND_ACCEL
                else:
                    rate = AIR_ACCEL if intent else AIR_BRAKE
                # A completed dash hands back ordinary movement immediately.
                self.vx = approach(max(-RUN_SPEED, min(RUN_SPEED, self.vx)), intent * RUN_SPEED, rate * dt)
                if intent and self.vx * intent > 0:
                    self.facing = intent
                walking = True
                # dash
                if not guarding and inp.take("dash", .15, now) and not jumped and self.dash_cd <= 0 and self.stamina >= self.dash_cost():
                    self.stamina -= self.dash_cost()
                    self.facing = intent or self.facing
                    walking = False
                    self.dash_t = .16
                    self.dash_cd = .45
                    self.dash_jump = False
                    self.invuln = max(self.invuln, .2)
                    g.audio.sfx("dash")
                    g.fx.sparks(self.x - self.facing * 14, self.y - 20, (200, 220, 255), 6)
            if not guarding and self.hurt_t <= 0 and self.dash_t <= 0:
                requested = None
                for i in range(len(WEAPON_ORDER)):
                    if inp.take(f"w{i}", .25, now):
                        requested = i
                cycle = inp.take("switch", .25, now)
                if requested is None and cycle:
                    requested = (self.weapon_idx + 1) % len(WEAPON_ORDER)
                if requested is not None and requested != self.weapon_idx:
                    self.weapon_idx = requested
                    g.audio.sfx("switch")
                    w = WEAPONS[self.wkey]
                    g.fx.damage_number(self.x, self.y - self.hh - 20, w["name"], w["color"])
                strike = "light" if inp.take("light", .18, now) else "heavy" if inp.take("heavy", .18, now) else None
                if strike and self.start_attack(strike):
                    if self.wkey != "arc":
                        self.facing = intent or self.facing
                    walking = False
        # stamina regen (not while dashing)
        if self.dash_t <= 0 and self.atk is None:
            self.stamina = min(self.max_stamina, self.stamina + self.stamina_regen() * dt)

        # integrate
        was_ground = self.on_ground
        start_x = self.x
        self.vy = min(1400, self.vy + GRAVITY * dt) if self.dash_t <= 0 else self.vy
        self.on_ground, _ = g.level.move_entity(self, dt)
        if self.drop_top is not None and self.y > self.drop_top + 2:
            self.drop_top = None
        if not self.on_ground or self.atk or self.dash_t > 0:
            self.guarding = self.crouching = False
        if self.on_ground:
            self.coyote = .09
            self.jumps = 0
            if not was_ground and self._was_air:
                self.land_pose_t = .09
                g.audio.sfx("land")
                g.fx.sparks(self.x, self.y, (150, 140, 160), 5)
        self._was_air = not self.on_ground
        if walking and was_ground and self.on_ground and not (self.guarding or self.crouching):
            old_phase = self.walk_phase
            self.walk_phase += abs(self.x - start_x) / STEP_LENGTH
            if int(self.walk_phase + .75) != int(old_phase + .75):
                g.audio.sfx("step")
            self.walk_phase %= 2
        # fell out of the world
        if self.y > 820:
            self.hp = 0
            g.state = "dying"
            g.die_t = 1.5
            g.audio.sfx("death")

    # -------------------------------------------------------------- drawing --
    def draw(self, surf, cam, time, pixel=False):
        if not pixel and not self.guarding and self.invuln > 0 and int(time * 20) % 2 == 0 and self.hurt_t <= 0:
            return  # original renderer's i-frame blink
        ox, oy = cam.offset()
        x = int(self.x - ox)
        y = int(self.y - oy)
        f = self.facing
        if pixel:
            from game_sprites import knight, knight_pose, place, strike_trail
            import art_assets

            if self.hp <= 0 and self.death_visual_y is not None:
                y = int(self.death_visual_y - oy)
            pose = knight_pose(self, time)
            if self.hp > 0 and self.hurt_t <= 0 and self.hit_pose_t > 0:
                pose = self.hit_pose or pose
            a = self.atk
            if a and self.hp > 0 and a["weapon"] != "arc":
                strike_trail(surf,x,y,f,a)
            direction = None
            if a and a["weapon"] == "arc":
                ax, ay = a["aim"]
                direction = round(math.atan2(ay, ax * f) * 8 / math.tau) % 8
            # The pose always comes from knight_pose; a shipped clip only ever
            # advances inside the phase that is already running. A manifest may
            # author an explicit phase sequence later, but nothing needs one yet.
            clip, progress = pose, None
            if a and self.hp > 0:
                attack_slot = f"{a['weapon']}_{a['phase']}"
                if art_assets.has_clip('knight', attack_slot):
                    clip = attack_slot
                progress = max(0., min(1., a["t"] / max(.001, a["data"][a["phase"]])))
            elif pose in ('stride','plant','pass','lift'):
                # Locomotion is a distance-driven progress clip: the stride cycle
                # advances with ground travelled, never with wall time.
                clip = "locomotion"
                progress = self.walk_phase % 1.0
            image = art_assets.frame("knight", clip, time=time, facing=f, weapon=self.wkey,
                                     direction=direction, progress=progress)
            if image is not None:
                art_assets.place(surf, "knight", clip, x, y, image, facing=f)
            else:
                place(surf, knight(pose, self.wkey, f, direction), x, y)
            return
        crouch_y = y + 12 if self.crouching else y
        walk = math.sin(self.walk_phase * math.pi) * (1 if abs(self.vx) > 30 and self.on_ground else 0)
        air = not self.on_ground
        # legs
        lc = (58, 52, 66)
        if air:
            pygame.draw.rect(surf, lc, (x - 10, y - 22, 8, 16))
            pygame.draw.rect(surf, lc, (x + 3, y - 24, 8, 18))
        else:
            pygame.draw.rect(surf, lc, (x - 10 + int(walk * 5), y - 22, 8, 22))
            pygame.draw.rect(surf, lc, (x + 3 - int(walk * 5), y - 22, 8, 22))
        # torso
        pygame.draw.rect(surf, (92, 78, 96), (x - 11, crouch_y - 46, 22, 26), border_radius=5)
        pygame.draw.rect(surf, (140, 110, 90), (x - 11, crouch_y - 34, 22, 4))  # belt
        # head + visor
        pygame.draw.circle(surf, (110, 96, 116), (x + f * 2, crouch_y - 52), 8)
        pygame.draw.rect(surf, WEAPONS[self.wkey]["color"], (x + f * 2 - 4, crouch_y - 55, 9, 3))
        # weapon arm
        if self.guarding:
            pygame.draw.line(surf, (220, 165, 91), (x + f * 19, y - 16), (x + f * 23, y - 48), 3)
        ang = 0.4
        if self.atk:
            a = self.atk
            d = a["data"]
            if a["phase"] == "startup":
                prog = a["t"] / d["startup"]
                ang = math.radians(-130 * prog)
            elif a["phase"] == "active":
                prog = a["t"] / d["active"]
                ang = math.radians(-130 + 200 * min(1, prog * 1.4))
            else:
                prog = a["t"] / d["recovery"]
                ang = math.radians(70 - 90 * prog)
        # draw weapon rotated around shoulder
        wsurf = _weapon_surf(self.wkey)
        if f < 0:
            wsurf = pygame.transform.flip(wsurf, True, False)
        rot = pygame.transform.rotate(wsurf, -math.degrees(ang) - (90 if self.atk else 20))
        sh = (x + f * 6, y - 40)
        surf.blit(rot, rot.get_rect(center=sh))
        # hit flash
        if self.hit_flash > 0:
            fl = pygame.Surface((40, 60), pygame.SRCALPHA)
            fl.fill((255, 255, 255, 130))
            surf.blit(fl, (x - 20, y - 58))


_cache = {}


def _weapon_surf(wkey):
    if wkey in _cache:
        return _cache[wkey]
    col = WEAPONS[wkey]["color"]
    s = pygame.Surface((16, 92), pygame.SRCALPHA)
    if wkey == "blade":
        pygame.draw.polygon(s, col, [(8, 0), (13, 40), (8, 78), (3, 40)])
        pygame.draw.rect(s, (90, 60, 40), (5, 78, 6, 12))
    elif wkey == "hammer":
        pygame.draw.rect(s, (120, 90, 60), (5, 30, 6, 55))
        pygame.draw.rect(s, col, (0, 0, 16, 34), border_radius=4)
        pygame.draw.circle(s, (70, 70, 80), (8, 17), 5)
    else:
        pygame.draw.rect(s, (90, 140, 170), (6, 8, 4, 74))
        pygame.draw.polygon(s, col, [(8, 0), (12, 16), (8, 30), (4, 16)])
        pygame.draw.circle(s, col, (8, 40), 3)
    _cache[wkey] = s
    return s
