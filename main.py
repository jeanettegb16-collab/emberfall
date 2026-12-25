"""EMBERFALL - a 2D side-scrolling hack & slash.

Own engine: fixed-timestep game loop, hand-rolled physics/combat/AI,
procedural graphics and audio. Run:  python main.py
"""
import os
import sys
import random
import pygame
import combat
import art_assets
import scene_art

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data import (VIEW_W, VIEW_H, WORLD_W, WEAPONS, GROUND_Y, BOSS_X, ARENA_START,
                  LEGACY_CHECKPOINTS, TUTORIAL_BAYS, ROOM_GUIDANCE, WEAPON_ORDER, ENCOUNTERS)
from level import Level, make_camera
from fx import FX
from audio import Audio
from player import Player
from enemies import Enemy, Boss
import hud
import savegame

KEYMAP = {
    pygame.K_a: "left", pygame.K_LEFT: "left",
    pygame.K_d: "right", pygame.K_RIGHT: "right",
    pygame.K_w: "jump", pygame.K_SPACE: "jump", pygame.K_UP: "jump",
    pygame.K_s: "crouch",
    pygame.K_LSHIFT: "dash", pygame.K_RSHIFT: "dash",
    pygame.K_e: "switch",
    pygame.K_1: "w0", pygame.K_2: "w1", pygame.K_3: "w2", pygame.K_4: "w3",
    pygame.K_f: "interact",
}


GUARD_LOCKED = frozenset({"jump", "light", "heavy", "dash", "switch", "interact", "crouch", *(f"w{i}" for i in range(len(WEAPON_ORDER)))})


class Input:
    def __init__(self):
        self.pointer = None
        self.held = set()
        self.just_pressed = set()
        self.just_released = set()
        self.buf = {}
        self._n = 0
        self.consumed = set()

    def press(self, a, now):
        if a in self.held:
            return
        self.held.add(a)
        self.just_pressed.add(a)
        self.buf[a] = (now, self._n)
        self._n += 1

    def release(self, a):
        if a in self.held:
            self.held.discard(a)
            self.just_released.add(a)

    def take(self, a, window, now):
        b = self.buf.get(a)
        if b and now - b[0] <= window and b[1] not in self.consumed:
            self.consumed.add(b[1])
            if len(self.consumed) > 4096:
                self.consumed = set(list(self.consumed)[-2048:])
            return True
        return False

    def clear(self):
        self.held.clear()
        self.just_pressed.clear()
        self.just_released.clear()
        self.buf.clear()
        self.consumed.clear()

    def end_frame(self):
        self.just_pressed.clear()
        self.just_released.clear()


class Game:
    """Holds all gameplay state; scenes are its states:
    menu, play, pause (+sub-screens), dying, gameover, victory_seq, victory."""

    def __init__(self, audio, fonts):
        self.audio = audio
        self.fonts = fonts
        self.inp = Input()
        self.level = Level()
        self.cam = make_camera()
        self.fx = FX(self.cam)
        self.fx.init_fonts()
        self.state = "menu"
        self.time = 0.0            # play time (seconds, excludes menus)
        self.clock = 0.0           # logical game clock for input buffering
        self.menu_sel = 0
        self.sub = None            # pause sub-screen object
        self.upgrades = {"vitality": 0, "edge": 0, "breath": 0, "guard": 0}
        self.relics = set()
        self.sparks_earned = 0
        self.damage_dealt = 0
        self.deaths = 0
        self.checkpoint_idx = 0
        self.claimed_rewards = set()
        self.boss = None
        self.boss_active = False
        self.die_t = 0.0
        self.victory_t = 0.0
        self.prompts = []
        self.player = None
        self.enemies = []
        self.projectiles = []
        self._pause_notice = None
        self._save_warning_until = 0
        self._pixel_world = None
        self._art_notice = None
        self._art_reload_event = False
        from presentation import CRT, preset
        self.crt_style = preset('EMBERFALL_CRT', None, CRT, savegame.load_crt())

    # ---------------------------------------------------------- lifecycle --
    def new_game(self):
        self.inp.clear()
        self.tutorial_done = set()
        self.objective = None
        self.objective_feedback = None
        self._boss_done = False
        self.level = Level()
        self.player = Player(self)
        self.upgrades = {"vitality": 0, "edge": 0, "breath": 0, "guard": 0}
        self.relics = set()
        self.sparks_earned = 0
        self.damage_dealt = 0
        self.deaths = 0
        self.time = 0.0
        self.checkpoint_idx = 0
        self.claimed_rewards = set()
        self.boss = None
        self.boss_active = False
        self.projectiles = []
        self.player.recalc()
        self.reset_enemies()
        self.reset_view()
        self.state = "play"
        self.audio.play_music(restart=True)

    def load_game(self, d):
        self.new_game()
        self.upgrades = dict(d.get("upgrades", self.upgrades))
        self.relics = set(d.get("relics", []))
        self.player.sparks = d.get("sparks", 0)
        self.sparks_earned = d.get("sparks_earned", 0)
        self.deaths = d.get("deaths", 0)
        legacy = d.get("checkpoint", 0)
        old_id = LEGACY_CHECKPOINTS[legacy] if type(legacy) is int and 0 <= legacy < len(LEGACY_CHECKPOINTS) else "gate"
        checkpoint_id = d.get("checkpoint_id", old_id)
        self.checkpoint_idx = next((i for i, c in enumerate(self.level.checkpoints)
                                    if c["id"] == checkpoint_id), 0)
        self.claimed_rewards = set(d.get("encounter_rewards", []))
        completed = set(d.get("cleared_rooms", []))
        checkpoint_x = self.level.checkpoints[self.checkpoint_idx]["x"]
        for key, gate in self.level.bulkheads.items():
            if key in completed or checkpoint_x >= gate["x"]:
                gate.update(cleared=True, open=1.0)
        self.reset_enemies()
        self.player.recalc()
        self.player.hp = min(d.get("hp", self.player.max_hp), self.player.max_hp)
        cp = self.level.checkpoints[self.checkpoint_idx]
        self.player.x = float(cp["x"] + 40)
        self.player.y = float(cp["y"])
        for c in self.level.checkpoints[:self.checkpoint_idx + 1]:
            c["active"] = True
        taken = set(d.get("taken", []))
        for lst in (self.level.coins, self.level.heals, self.level.relics):
            for it in lst:
                if it["id"] in taken:
                    it["taken"] = True
        # relics already collected are equipped
        self.relics = {r["key"] for r in self.level.relics if r["taken"]}
        if d.get("boss_dead"):
            self.boss = None
            self._boss_done = True
        self.reset_view()
        self.state = "play"
        self.audio.play_music(restart=True)

    def reset_enemies(self):
        from data import SPAWNERS
        self.enemies = []
        for kind, x, y, *reward in SPAWNERS:
            e = Enemy(kind, x, y)
            if reward:
                e.encounter_reward = reward[0]
            self.enemies.append(e)
        for key, _, roster in ENCOUNTERS:
            if not self.level.bulkheads[key]["cleared"]:
                for kind, x in roster:
                    e = Enemy(kind, x, GROUND_Y)
                    e.gate_room, e.home_x = key, x
                    self.enemies.append(e)
        self.projectiles = []
        if not getattr(self, "_boss_done", False):
            self.boss = Boss(BOSS_X, GROUND_Y)
        else:
            self.boss = None

    def spawn_enemy(self, kind, x):
        e = Enemy(kind, x, GROUND_Y)
        self.enemies.append(e)

    # -------------------------------------------------------------- view ---
    def reset_view(self):
        """Snap the camera to the player and drop transient visuals.

        New game, load and retry all open on a stale camera or a mid-swing
        trail otherwise; a fresh run must never inherit the last one's frame.
        """
        p = self.player
        self.cam.x = max(0.0, min(WORLD_W - VIEW_W, p.x - VIEW_W / 2 + p.facing * 70))
        self.cam.y = 0.0
        self.cam.settle()
        self.fx.parts.clear()
        self.fx.texts.clear()
        self.fx.impacts.clear()
        self.fx.trails.clear()
        p._trail_on = False
        self.projectiles = []
        self._pause_notice = None
        self._save_warning_until = 0

    def prepare_pixel(self):
        """Build the pixel renderer's surfaces once, then reuse them.

        The title calls this while it is on screen so the first
        player-controlled frame never pays for the build.
        """
        from pixel_world import PixelWorld, SIZE
        if self._pixel_world is not None:
            return False
        self._pixel_world = PixelWorld(self.level)
        self._actor_layer = pygame.Surface((VIEW_W, VIEW_H), pygame.SRCALPHA)
        self._pixel_actors = pygame.Surface(SIZE, pygame.SRCALPHA)
        from presentation import crt_mask
        for selected in ('subtle', 'strong'):
            crt_mask(selected)
        return True

    def reload_art(self):
        """Replace both art sets and the baked world together, without touching the run."""
        from pixel_world import PixelWorld

        actors = art_assets.prepare_reload()
        scenes = scene_art.prepare_reload()
        previous = scene_art.library()
        scene_art.activate(scenes)
        try:
            world = PixelWorld(self.level) if self._pixel_world is not None else None
        except Exception:
            scene_art.activate(previous)
            raise
        art_assets.activate(actors)
        self._pixel_world = world
        hud.instrument_plate.cache_clear()

    # ------------------------------------------------------------- saving --
    def collect_save(self):
        p = self.player
        taken = [c["id"] for c in self.level.coins if c["taken"]]
        taken += [h["id"] for h in self.level.heals if h["taken"]]
        taken += [r["id"] for r in self.level.relics if r["taken"]]
        return dict(sparks=p.sparks, hp=int(p.hp), upgrades=self.upgrades,
                    relics=sorted(self.relics), sparks_earned=self.sparks_earned,
                    deaths=self.deaths, checkpoint=self.checkpoint_idx,
                    checkpoint_id=self.level.checkpoints[self.checkpoint_idx]["id"],
                    encounter_rewards=sorted(self.claimed_rewards),
                    cleared_rooms=[key for key, gate in self.level.bulkheads.items() if gate["cleared"]],
                    taken=taken, boss_dead=getattr(self, "_boss_done", False),
                    vol_music=self.audio.vol_music, vol_sfx=self.audio.vol_sfx)

    def save_now(self):
        saved = savegame.save(self.collect_save())
        self._save_warning_until = 0 if saved else self.clock + 4
        return saved

    # ------------------------------------------------------------- update --
    def update(self, dt):
        self.time += dt if self.state == "play" else 0.0
        self.clock += dt
        now = self.clock
        if self.state == "play":
            p = self.player
            self.prompts = []
            # checkpoint prompt + rest
            for i, c in enumerate(self.level.checkpoints):
                if abs(p.x - c["x"]) < 56 and abs(p.y - c["y"]) < 40:
                    self.prompts.append("F  Rest: refill supplies and save your checkpoint")
                    if self.inp.take("interact", .3, now) and p.on_ground and p.atk is None:
                        p.hp = p.max_hp
                        p.stamina = p.max_stamina
                        p.refill_energy()
                        for j in range(i + 1):
                            self.level.checkpoints[j]["active"] = True
                        self.checkpoint_idx = i
                        self.save_now()
                        self.audio.sfx("checkpoint")
                        self.fx.burst(c["x"], c["y"] - 60, (255, 190, 80), 14, 200, 4, .6)
            # player
            prior_x, prior_y, prior_attack, prior_dash = p.x, p.y, p.atk, p.dash_t
            p.update(dt, self.inp, now)
            self.track_tutorial(prior_x, prior_y, prior_attack, prior_dash)
            # pickups
            c = self.level.coin_at(p.x, p.y - 20)
            if c:
                c["taken"] = True
                p.sparks += c["v"]
                self.sparks_earned += c["v"]
                self.audio.sfx("coin")
                self.fx.damage_number(c["x"], c["y"] - 10, f"+{c['v']}", (255, 200, 90))
            h = self.level.heal_at(p.x, p.y - 20)
            if h:
                h["taken"] = True
                p.hp = min(p.max_hp, p.hp + 30)
                self.audio.sfx("heal")
                self.fx.damage_number(h["x"], h["y"] - 10, "+30 HP", (120, 255, 140))
            r = self.level.relic_at(p.x, p.y - 20)
            if r:
                r["taken"] = True
                self.relics.add(r["key"])
                p.recalc()
                from data import RELICS
                self.audio.sfx("checkpoint")
                self.fx.damage_number(r["x"], r["y"] - 14, RELICS[r["key"]]["name"], (200, 170, 255), True)
            # hazards
            hz = self.level.hazard_hit(p.rect())
            if hz == "spike" and p.invuln <= 0:
                p.hp -= max(1, int(15 * (1 - .12 * self.upgrades.get("guard", 0))))
                p.invuln = .9
                p.hit_flash = .15
                p.vy = -560
                self.fx.damage_number(p.x, p.y - 70, "SPIKES", (255, 120, 80))
                self.audio.sfx("hurt")
                if p.hp <= 0:
                    p.hp = 0
                    self.state = "dying"
                    self.die_t = 1.5
            elif hz == "lava":
                p.hp = 0
                self.state = "dying"
                self.die_t = 1.5
                self.audio.sfx("death")
            # boss activation
            if self.boss is not None and not self.boss_active and p.x > ARENA_START:
                self.boss_active = True
                self.audio.sfx("roar")
                self.fx.shake(8, .6)
            if (self.boss_active and self.boss is not None and self.boss.state != "dying"
                    and p.x < ARENA_START - 115):
                self.boss._clear_shots(self)
                self.boss = Boss(BOSS_X, GROUND_Y)
                self.boss_active = False
            # enemies
            for e in list(self.enemies):
                e.update(dt, p, self)
                if e.state == "dying" and e.death_t <= 0:
                    self.enemies.remove(e)
            if self.boss is not None and self.boss_active:
                self.boss.update(dt, p, self)
                if self.boss.state == "dying" and self.boss.death_t <= 0 and self.state == "play":
                    self._boss_done = True
                    self.state = "victory_seq"
                    self.victory_t = 2.6
                    self.audio.sfx("victory")
            self.update_bulkheads(dt)
            # projectiles
            for pr in list(self.projectiles):
                if pr.get("style") == "arc":
                    if combat.advance_arc(self, pr, dt):
                        self.projectiles.remove(pr)
                        self.fx.sparks(pr["x"], pr["y"], pr["color"], 6)
                    continue
                pr["life"] -= dt
                pr["x"] += pr["vx"] * dt
                pr["y"] += pr["vy"] * dt
                dead = pr["life"] <= 0 or self.level.point_in_solid(pr["x"], pr["y"])
                if not dead:
                    hb = pygame.Rect(int(pr["x"] - pr["r"]), int(pr["y"] - pr["r"]), pr["r"] * 2, pr["r"] * 2)
                    if hb.colliderect(p.hurtbox()):
                        combat.enemy_hit_player(self, pr["src"], pr["dmg"], hb, incoming=-pr["vx"])
                        dead = True
                if dead:
                    self.projectiles.remove(pr)
                    self.fx.sparks(pr["x"], pr["y"], pr["color"], 4)
            self.update_objective()
            # camera + fx
            look = p.facing * 70
            self.cam.update(p.x - VIEW_W / 2 + look, dt)
            self.fx.update(dt, self.cam.x)
        elif self.state == "dying":
            if self.player.death_visual_y is None:
                self.player.death_visual_y = self.player.y
            self.die_t -= dt
            self.player.vy = min(1400, self.player.vy + 2300 * dt)
            self.player.y += self.player.vy * dt
            self.fx.update(dt, self.cam.x)
            if self.die_t <= 0:
                self.deaths += 1
                self.state = "gameover"
        elif self.state == "victory_seq":
            sdt = dt * .35          # slow-mo presentation
            for e in list(self.enemies):
                e.update(sdt, self.player, self)
            if self.boss is not None:
                self.boss.update(sdt, self.player, self)
            self.fx.update(dt, self.cam.x)
            self.victory_t -= dt
            if random.random() < .4:
                self.fx.burst(self.boss.x if self.boss else self.player.x,
                              (self.boss.y - 60) if self.boss else self.player.y - 30,
                              (255, 170, 60), 8, 300, 5, .7)
            if self.victory_t <= 0:
                self.state = "victory"
                self.save_now()
        # menus: no world update

    def track_tutorial(self, prior_x, prior_y, prior_attack, prior_dash):
        p = self.player
        action = next((key for left, right, key, _ in TUTORIAL_BAYS if left <= prior_x < right), None)
        if not action or action in self.tutorial_done:
            return
        fresh_attack = p.atk is not None and p.atk is not prior_attack
        actions = {
            'move': abs(p.x - prior_x) > 3,
            'jump': p.y < prior_y and p.vy < -320 and 'jump' in self.inp.just_pressed,
            'guard': p.guarding,
            'dash': p.dash_t > 0 and prior_dash <= 0,
            'light': fresh_attack and p.atk['kind'] == 'light',
            'heavy': fresh_attack and p.atk['kind'] == 'heavy',
            'arc': fresh_attack and p.atk['weapon'] == 'arc',
        }
        if actions[action]:
            self.tutorial_done.add(action)
            self.objective_feedback = ('Technique practiced', self.clock + 1.1)

    def update_objective(self):
        key = self.level.room_at(self.player.x)[0]
        gate = self.level.bulkheads.get(key)
        if gate is not None:
            total = next(len(roster) for name, _, roster in ENCOUNTERS if name == key)
            if gate['cleared']:
                self.objective = ('Exit unlocked' if gate['open'] >= 1 else 'Bulkhead opening',
                                  'Proceed through the bulkhead', gate['x'])
            else:
                remaining = sum(getattr(e, 'gate_room', None) == key and e.state != 'dying' for e in self.enemies)
                self.objective = (f'Eliminate remaining enemies: {total - remaining}/{total}',
                                  'Bulkhead locked', None)
            return
        x = self.player.x
        tutorial = next((text for left, right, action, text in TUTORIAL_BAYS
                         if left <= x < right and action not in self.tutorial_done), None)
        self.objective = (tutorial, None, None) if tutorial else (
            (ROOM_GUIDANCE[key], None, None) if key in ROOM_GUIDANCE else None)

    def update_bulkheads(self, dt):
        for key, gate in self.level.bulkheads.items():
            if not gate['cleared']:
                remaining = [e for e in self.enemies if getattr(e, 'gate_room', None) == key and e.state != 'dying']
                if not remaining:
                    gate['cleared'] = True
                    self.objective_feedback = ('Encounter cleared', self.clock + 1.4)
                    self.audio.sfx('checkpoint')
                    self.fx.shake(4, .33)
                else:
                    room = self.level.room_at(remaining[0].home_x)
                    for e in remaining:
                        # Enemies knocked out of reach return home rather than soft-locking the room.
                        if e.y > 710 or e.x < room[1] - 230 or e.x > gate['x'] + 30:
                            e.x, e.y = e.home_x, GROUND_Y
                            e.vx = e.vy = 0
            if gate['cleared']:
                gate['open'] = min(1.0, gate['open'] + dt * 1.55)

    def respawn(self):
        self.inp.clear()
        self.objective = self.objective_feedback = None
        self.boss_active = False
        p = self.player
        cp = self.level.checkpoints[self.checkpoint_idx]
        p.x = float(cp["x"] + 40)
        p.y = float(cp["y"])
        p.vx = p.vy = 0
        p.jumps = 0
        p.hp = p.max_hp
        p.stamina = p.max_stamina
        p.refill_energy()
        p.invuln = 1.2
        p.atk = None
        p.dash_t = p.dash_cd = p.coyote = p.jump_buf = p.hurt_t = 0.0
        p.on_ground = False
        p._trail_on = False
        p.dash_jump = False
        p.guarding = p.crouching = False
        p.drop_top = None
        p.walk_phase = 0.0
        p.land_pose_t = p.hit_pose_t = 0.0
        p.death_visual_y = None
        self.level.respawn_heals()
        self.reset_view()
        self.reset_enemies()
        if getattr(self, "_boss_done", False):
            self.boss = None
        self.state = "play"

    # ------------------------------------------------------------ events ---
    def handle_key(self, keyname, is_down):
        """keyname from KEYMAP or 'esc'. Returns nothing; mutates state."""
        if not is_down:
            self.inp.release(keyname)
            return
        if self.state in ("menu",):
            self._menu_key(keyname, is_down)
        elif self.state == "play":
            if keyname == "esc" and is_down:
                self.inp.clear()
                self.state = "pause"
                self.sub = None
                self.audio.sfx("ui")
            else:
                if keyname == "block":
                    for action in GUARD_LOCKED:
                        self.inp.buf.pop(action, None)
                elif "block" in self.inp.held and keyname in GUARD_LOCKED:
                    return
                self.inp.press(keyname, self.clock)
        elif self.state == "pause":
            self._pause_key(keyname, is_down)
        elif self.state in ("gameover", "victory"):
            if not is_down:
                return
            if keyname == "confirm" or keyname == "interact":
                # Victory starts a fresh run; the finished save stays put until
                # the next brazier, so "play again" never revives a dead Warden.
                if self.state == "victory":
                    self.new_game()
                else:
                    self.respawn()
            elif keyname == "esc":
                self._to_menu()
        elif self.state == "controls":
            if is_down and keyname in ("esc", "confirm", "interact"):
                self.state = "menu"
                self.audio.sfx("ui")
        elif self.state == "settings":
            if not is_down:
                return
            if keyname == "esc":
                self.state = "menu"
            else:
                r = self.settings.handle(keyname)
                if r:
                    self.audio.sfx("ui")
        elif self.state == "dying":
            pass

    def _menu_key(self, k, down):
        if not down:
            return
        items = ["New Game", ("Continue", savegame.exists()), "Controls", "Settings", "Test Sound", "Quit"]
        n = len(items)
        if k == "up":
            self.menu_sel = (self.menu_sel - 1) % n
            self.audio.sfx("ui")
        elif k == "down":
            self.menu_sel = (self.menu_sel + 1) % n
            self.audio.sfx("ui")
        elif k in ("confirm", "interact"):
            it = items[self.menu_sel]
            if isinstance(it, tuple) and not it[1]:
                return
            name = it[0] if isinstance(it, tuple) else it
            self.audio.sfx("sel")
            if name == "New Game":
                self.new_game()
            elif name == "Continue":
                d = savegame.load()
                if d:
                    self.load_game(d)
            elif name == "Controls":
                self.state = "controls"
            elif name == "Settings":
                self.settings = hud.SettingsScreen(self.audio, self)
                self.state = "settings"
            elif name == "Test Sound":
                self.audio.test_sound()
            elif name == "Quit":
                pygame.event.post(pygame.Event(pygame.QUIT))

    def _pause_key(self, k, down):
        if not down:
            return
        self._pause_notice = None
        sub = self.sub
        if isinstance(sub, (hud.ForgeScreen, hud.SettingsScreen, hud.InventoryScreen, hud.ControlsScreen)):
            r = sub.handle(k)
            if r == "buy":
                self.audio.sfx("sel")
            elif r:
                self.audio.sfx("ui")
            if k == "esc" or (r is None and k in ("confirm",)) and isinstance(sub, hud.ControlsScreen):
                self.sub = None
            return
        items = [("Resume", True), ("The Forge (upgrades)", True), ("Inventory", True),
                 ("Controls", True), ("Settings", True), ("Save & Quit to Title", True)]
        if k == "esc":
            self.state = "play"
            self.audio.sfx("ui")
            return
        m = getattr(self, "_pause_menu", None)
        if m is None:
            self._pause_menu = hud.Menu("Paused", items, None)
            m = self._pause_menu
        if k in ("up", "down"):
            r = m.handle(k, self.fonts)
            if r:
                self.audio.sfx("ui")
            return
        if k in ("confirm", "interact"):
            name = items[m.sel][0] if isinstance(items[m.sel], tuple) else items[m.sel]
            self.audio.sfx("sel")
            if name == "Resume":
                self.state = "play"
            elif name.startswith("The Forge"):
                self.sub = hud.ForgeScreen(self)
            elif name == "Inventory":
                self.sub = hud.InventoryScreen(self)
            elif name == "Controls":
                self.sub = hud.ControlsScreen()
            elif name == "Settings":
                self.sub = hud.SettingsScreen(self.audio, self)
            elif name.startswith("Save"):
                if self.save_now():
                    self._to_menu()
                else:
                    self._pause_notice = "Save failed - this run is still in memory"

    def _to_menu(self):
        self.inp.clear()
        self.state = "menu"
        self.sub = None
        self._pause_notice = None
        getattr(self, "_pause_menu", None) and setattr(self, "_pause_menu", None)
        self.menu_sel = 0

    # ------------------------------------------------------------ render ---
    def render(self, surf, *, lighting=None, crt=None, scene_time=None):
        if self.state == "menu":
            self._draw_title(surf)
            self._draw_art_notice(surf)
            return
        if self.player is None:          # settings/controls from title menu - no world yet
            surf.fill((10, 8, 14))
            if self.state == "controls":
                hud.ControlsScreen().draw(surf, self.fonts)
            else:
                self.settings.draw(surf, self.fonts)
            self._draw_art_notice(surf)
            return
        output = surf
        t = pygame.time.get_ticks() / 1000.0 if scene_time is None else scene_time
        from presentation import CRT, LIGHTING, finish, preset
        from pixel_world import SIZE
        lighting = preset('EMBERFALL_LIGHTING', lighting, LIGHTING, 'atmospheric')
        crt = preset('EMBERFALL_CRT', self.crt_style if crt is None else crt, CRT, 'subtle')
        self.prepare_pixel()
        surf = self._actor_layer
        surf.fill((0, 0, 0, 0))
        self.level.draw_pickups(surf, self.cam, t)
        ents = [e for e in self.enemies]
        if self.boss is not None:
            ents.append(self.boss)
        ents.sort(key=lambda e: e.y)
        ox, oy = self.cam.offset()
        for pr in self.projectiles:
            center = (int(pr["x"] - ox), int(pr["y"] - oy))
            if not (-pr["r"] < center[0] < VIEW_W+pr["r"] and -pr["r"] < center[1] < VIEW_H+pr["r"]):
                continue
            style = pr.get("style", "bolt")
            key = 'arc_heavy' if style == 'arc' and pr['r'] >= 10 else style
            image = scene_art.frame(f"fx/projectile/{key}", time=t)
            if image is not None:
                import math
                if style in ('arc', 'wave'):
                    angle = (-math.degrees(math.atan2(pr['vy'], pr['vx'])) if style == 'arc'
                             else 0 if pr['vx'] > 0 else 180)
                    image = pygame.transform.rotate(image, angle)
                surf.blit(image, image.get_rect(center=center))
                continue
            if style == "arc":
                length = .04 if pr["r"] >= 10 else .027
                tail = (center[0] - pr["vx"] * length, center[1] - pr["vy"] * length)
                pygame.draw.line(surf, pr["color"], tail, center, pr["r"])
                pygame.draw.circle(surf, pr["color"], center, pr["r"])
                pygame.draw.line(surf, (215, 255, 244), tail, center, 2)
                pygame.draw.circle(surf, (236, 255, 249), center, pr["r"] // 2)
            elif pr.get("style") == "wave":
                x, y = center
                side = 1 if pr["vx"] > 0 else -1
                r = pr["r"]
                pygame.draw.polygon(surf, pr["color"], ((x-side*r,y+r),(x+side*r,y+r),(x+side*5,y-r)))
                pygame.draw.line(surf, (255, 240, 198), (x-r,y+r-2), (x+r,y+r-2), 2)
            else:
                pygame.draw.circle(surf, pr["color"], center, pr["r"])
                pygame.draw.circle(surf, (255, 250, 230), center, max(1, pr["r"] // 2))
        for e in ents:
            if e is self.boss:
                e.draw(surf, self.cam, t, pixel=True, cues=False)
            else:
                e.draw(surf, self.cam, t, pixel=True)
        self.player.draw(surf, self.cam, t, pixel=True)
        self.fx.draw(surf, pixel=True)
        self.level.draw_bulkheads(surf, self.cam, t)
        world = self._pixel_world
        native = world.draw(self.level, self.cam, t, (*ents, self.player), self.projectiles,
                            self.fx.impacts, lighting=lighting)
        pygame.transform.scale(surf, SIZE, self._pixel_actors)
        if lighting != 'original':
            self._pixel_actors.blit(world.actor_field, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        native.blit(self._pixel_actors, (0, 0))
        if self.boss_active and self.boss is not None and self.boss.state in ('telegraph', 'attack', 'recover'):
            surf.fill((0, 0, 0, 0))
            self.boss.draw_cues(surf, self.cam)
            pygame.transform.scale(surf, SIZE, self._pixel_actors)
            native.blit(self._pixel_actors, (0, 0))
        world.cover_unseen_exit(native, self.cam, self.player.x)
        pygame.transform.scale(native, (VIEW_W, VIEW_H), output)
        finish(output, crt, native)
        surf = output
        hud.draw_hud(surf, self, self.fonts, pixel=True)
        if self.state == "play" and self.clock < self._save_warning_until:
            hud.notice(surf, self.fonts, "Could not write save - checkpoint kept for this run")
        if self.state == "pause":
            dark = pygame.Surface((VIEW_W, VIEW_H), pygame.SRCALPHA)
            dark.fill((8, 6, 12, 170))
            surf.blit(dark, (0, 0))
            sub = self.sub
            if isinstance(sub, hud.ControlsScreen):
                sub.draw(surf, self.fonts)
            elif isinstance(sub, hud.SettingsScreen):
                sub.draw(surf, self.fonts)
            elif isinstance(sub, hud.ForgeScreen):
                sub.draw(surf, self.fonts)
            elif isinstance(sub, hud.InventoryScreen):
                sub.draw(surf, self.fonts)
            else:
                m = getattr(self, "_pause_menu", None)
                if m is None:
                    items = [("Resume", True), ("The Forge (upgrades)", True), ("Inventory", True),
                             ("Controls", True), ("Settings", True), ("Save & Quit to Title", True)]
                    self._pause_menu = hud.Menu("Paused", items, None)
                    m = self._pause_menu
                m.draw(surf, self.fonts)
                if self._pause_notice:
                    hud.notice(surf, self.fonts, self._pause_notice)
        elif self.state in ("gameover",):
            dark = pygame.Surface((VIEW_W, VIEW_H), pygame.SRCALPHA)
            dark.fill((20, 4, 6, 190))
            surf.blit(dark, (0, 0))
            self._center_text(surf, "You fell to ash", (255, 110, 80), 76)
            self._center_text(surf, f"Sparks earned: {self.sparks_earned}   Damage dealt: {self.damage_dealt}",
                              (230, 225, 240), 30, dy=70)
            self._center_text(surf, "Enter - rise again at the brazier      Esc - title", (180, 175, 190), 26, dy=120)
        elif self.state in ("victory_seq", "victory"):
            dark = pygame.Surface((VIEW_W, VIEW_H), pygame.SRCALPHA)
            dark.fill((10, 8, 4, min(190, int(190 * (1 - self.victory_t / 2.6)) if self.state == "victory_seq" else 150)))
            surf.blit(dark, (0, 0))
            if self.state == "victory":
                self._center_text(surf, "THE FURNACE WARDEN FALLS", (255, 200, 90), 64)
                self._center_text(surf, f"Time {int(self.time // 60):02d}:{int(self.time % 60):02d}    "
                                        f"Sparks {self.sparks_earned}    Damage {self.damage_dealt}    Deaths {self.deaths}",
                                  (230, 225, 240), 28, dy=60)
                self._center_text(surf, "The ember road is clear. EMBERFALL ends - for now.", (200, 190, 210), 26, dy=105)
                self._center_text(surf, "Enter - play again      Esc - title", (180, 175, 190), 24, dy=150)
                if self._save_warning_until:
                    hud.notice(surf, self.fonts, "Victory could not be saved")
        elif self.state in ("controls", "settings"):
            dark = pygame.Surface((VIEW_W, VIEW_H), pygame.SRCALPHA)
            dark.fill((8, 6, 12, 200))
            surf.blit(dark, (0, 0))
            if self.state == "controls":
                hud.ControlsScreen().draw(surf, self.fonts)
            else:
                self.settings.draw(surf, self.fonts)

        self._draw_art_notice(surf)

    def _draw_art_notice(self, surf):
        if self._art_notice and self.clock < self._art_notice[1]:
            hud.notice(surf, self.fonts, self._art_notice[0], dy=-18)

    def _center_text(self, surf, txt, col, size, dy=0):
        f = self.fonts.xl if size >= 60 else (self.fonts.l if size >= 40 else (self.fonts.m if size >= 28 else self.fonts.s))
        img = f.render(txt, True, col)
        surf.blit(img, (VIEW_W // 2 - img.get_width() // 2, VIEW_H // 2 + dy - img.get_height() // 2))

    def _draw_title(self, surf):
        t = pygame.time.get_ticks() / 1000.0
        sky = scene_art.frame("hud/title_background", time=t)
        if sky is None:
            sky = _title_sky()
        surf.blit(sky, (0, 0))
        spark = scene_art.frame("hud/title_ember", time=t)
        for i in range(40):
            x = int((i * 173 + t * 20) % VIEW_W)
            y = int(VIEW_H - ((i * 97 + t * 40) % VIEW_H))
            if spark is not None:
                surf.blit(spark, (x,y))
            else:
                pygame.draw.rect(surf, (255, 130, 40), (x, y, 2, 2))
        logo = scene_art.frame("hud/title_logo", time=t)
        if logo is None:
            logo = _title_logo(self.fonts)
        surf.blit(logo, logo.get_rect(midtop=(VIEW_W//2,120)))
        sub = self.fonts.m.render("a side-scrolling hack & slash through the ash", True, (200, 180, 190))
        surf.blit(sub, (VIEW_W // 2 - sub.get_width() // 2, 205))
        items = ["New Game", "Continue" if savegame.exists() else "Continue (no save)",
                 "Controls", "Settings", "Test Sound", "Quit"]
        for i, name in enumerate(items):
            en = not (i == 1 and not savegame.exists())
            col = (255, 230, 180) if i == self.menu_sel else ((190, 185, 200) if en else (90, 86, 100))
            img = self.fonts.l.render(("> " if i == self.menu_sel else "   ") + name, True, col)
            surf.blit(img, (VIEW_W // 2 - 100, 300 + i * 52))
        dev = self.audio.device_name()
        status = f"audio: {'OK' if self.audio.ok else 'OFF'} -> {dev}" if dev else f"audio: {'OK' if self.audio.ok else 'OFF'}"
        st = self.fonts.s.render(status, True, (110, 160, 120) if self.audio.ok else (200, 110, 110))
        surf.blit(st, (VIEW_W // 2 - st.get_width() // 2, 300 + len(items) * 52 + 6))
        ver = self.fonts.s.render("v1.0 - built from scratch: own loop, physics, combat, AI, procedural audio",
                                  True, (120, 114, 130))
        surf.blit(ver, (VIEW_W // 2 - ver.get_width() // 2, VIEW_H - 36))

    # --------------------------------------------------------------- test --
    def script_frame(self, frame):
        """Headless scripted input for automated testing."""
        now = self.clock
        i = self.inp
        for a in getattr(self, "_pend_rel", set()):
            i.release(a)
        self._pend_rel = set()
        if frame == 160:                      # stand and fight the first ashlings
            self.player.x = 700.0
        if frame < 160 or frame >= 430:
            if frame % 30 < 20:
                i.held.add("right")
            else:
                i.held.discard("right")
        else:
            i.held.discard("right")
        presses = ((60, "jump"), (150, "light"))
        presses += tuple((f, "light") for f in range(170, 420, 25))
        presses += ((300, "heavy"), (340, "jump"), (440, "switch"), (460, "light"),
                    (480, "light"), (520, "heavy"), (560, "w2"), (590, "light"),
                    (610, "light"), (640, "jump"), (700, "dash"))
        for f, a in presses:
            if frame == f:
                i.press(a, now)
                if a != "jump":
                    self._pend_rel.add(a)      # release next frame
        if frame == 341 or frame == 641:
            i.release("jump")


def _title_sky():
    sky = pygame.Surface((VIEW_W, VIEW_H))
    for y in range(VIEW_H):
        color = tuple(int(a + (b-a)*y/VIEW_H) for a,b in zip((12,9,24),(58,26,28)))
        pygame.draw.line(sky, color, (0,y), (VIEW_W,y))
    return sky


def _title_logo(fonts):
    title = fonts.xl.render("EMBERFALL", True, (255,150,60))
    glow = pygame.transform.smoothscale(title, (title.get_width()+8,title.get_height()+8))
    glow.blit(title, (4,4))
    return glow


def _settings_screen(game):
    """Active SettingsScreen (title menu or pause sub-screen), else None."""
    if game.state == "settings":
        return getattr(game, "settings", None)
    if game.state == "pause" and isinstance(game.sub, hud.SettingsScreen):
        return game.sub
    return None


def _prewarm(game, screen):
    """Show the title with a short Preparing note, then build the pixel assets.

    The build runs while the title is already on screen, so the first
    player-controlled frame never pays for it.
    """
    game.render(screen)
    hud.notice(screen, game.fonts, "Preparing the ash road")
    pygame.display.flip()
    art_assets.library()
    scene_art.library()
    game.prepare_pixel()


def _shutdown():
    """Tear down every subsystem the SDL loop opened."""
    if pygame.mixer.get_init():
        pygame.mixer.music.stop()
        pygame.mixer.stop()
        pygame.mixer.quit()
    pygame.display.quit()
    pygame.quit()


def dispatch_input(game, ev, down_keys, down_buttons):
    """Route SDL events; capture the click's action until physical release."""
    if ev.type == pygame.WINDOWFOCUSLOST:
        down_keys.clear()
        down_buttons.clear()
        game.inp.clear()
        settings = _settings_screen(game)
        if settings is not None:
            settings.mouse_up()
    elif ev.type == pygame.KEYDOWN:
        if ev.key in down_keys:
            return
        down_keys.add(ev.key)
        if ev.key == pygame.K_F5:
            # Reload art only: the run, input buffers and camera are untouched.
            # A broken manifest keeps the previous library instead of killing the loop.
            try:
                game.reload_art()
                note = "Art library reloaded"
            except (OSError, ValueError, KeyError, TypeError, IndexError, OverflowError, pygame.error) as exc:
                print(f"Art reload rejected: {exc}", file=sys.stderr)
                note = "Art reload failed - previous artwork kept; see console"
            game._art_notice = (note, game.clock + 3.0)
            game._art_reload_event = True
            return
        k = KEYMAP.get(ev.key)
        if game.state != "play" and ev.key in (pygame.K_UP, pygame.K_DOWN):
            k = "up" if ev.key == pygame.K_UP else "down"
        if ev.key == pygame.K_ESCAPE:
            k = "esc"
        elif ev.key == pygame.K_RETURN:
            k = "confirm"
        if k:
            game.handle_key(k, True)
    elif ev.type == pygame.KEYUP:
        down_keys.discard(ev.key)
        k = KEYMAP.get(ev.key)
        if k and not any(KEYMAP.get(key) == k for key in down_keys):
            game.handle_key(k, False)
    elif ev.type == pygame.MOUSEBUTTONDOWN:
        game.inp.pointer = ev.pos
        if game.state == "play" and ev.button in (1, 3) and ev.button not in down_buttons:
            ctrl = (pygame.K_LCTRL in down_keys or pygame.K_RCTRL in down_keys
                    or pygame.key.get_mods() & pygame.KMOD_CTRL)
            action = "block" if ev.button == 3 else "heavy" if ctrl else "light"
            down_buttons[ev.button] = action
            game.handle_key(action, True)
        elif ev.button == 1:
            settings = _settings_screen(game)
            if settings is not None and settings.mouse_down(*ev.pos):
                game.audio.sfx("ui")
    elif ev.type == pygame.MOUSEMOTION:
        game.inp.pointer = ev.pos
        settings = _settings_screen(game)
        if settings is not None and settings.mouse_move(*ev.pos) == "tick":
            game.audio.sfx("ui")
    elif ev.type == pygame.MOUSEBUTTONUP:
        action = down_buttons.pop(ev.button, None)
        if action is not None:
            game.handle_key(action, False)
        if ev.button == 1:
            settings = _settings_screen(game)
            if settings is not None:
                settings.mouse_up()


def main():
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    # Prefer the real Windows display driver. SDL otherwise may silently use the
    # offscreen "dummy" driver (unset, or inherited as dummy), so set_mode
    # succeeds, the loop runs forever and no window ever appears. main() is the
    # interactive entry point and always wants a real window; the headless test
    # path sets its own driver and never calls main(). An explicit non-dummy
    # override (e.g. opengl) is still respected.
    if os.name == "nt" and os.environ.get("SDL_VIDEODRIVER", "").lower() in ("", "dummy"):
        os.environ["SDL_VIDEODRIVER"] = "windows"
    pygame.mixer.pre_init(22050, -16, 1, 512, allowedchanges=0)
    pygame.init()
    try:
        screen = pygame.display.set_mode((VIEW_W, VIEW_H))
    except pygame.error:
        # Real driver unavailable; drop the override and let SDL auto-detect.
        os.environ.pop("SDL_VIDEODRIVER", None)
        pygame.quit()
        pygame.init()
        screen = pygame.display.set_mode((VIEW_W, VIEW_H))
    pygame.display.set_caption("EMBERFALL")
    audio = Audio()
    fonts = hud.Fonts()
    game = Game(audio, fonts)
    _prewarm(game, screen)
    clock = pygame.time.Clock()
    running = True
    down_keys, down_buttons = set(), {}
    try:
        while running:
            dt = min(.1, clock.tick(60) / 1000.0)
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    running = False
                else:
                    dispatch_input(game, ev, down_keys, down_buttons)
            if not running:
                break                          # never simulate or draw after quit
            # settings/controls screens (from menu) handle keys directly
            if game.state in ("settings",):
                pass
            if game._art_reload_event:
                clock.tick()  # disk decoding isn't gameplay time
                game._art_reload_event = False
            game.update(dt)
            audio.update_ambience(game.player.x if game.state == 'play' else None)
            game.render(screen)
            pygame.display.flip()
            game.inp.end_frame()
    except Exception:
        # Surface startup/loop crashes instead of leaving a silent frozen window.
        import traceback
        traceback.print_exc()
        raise
    finally:
        _shutdown()
    return 0


def run_test():
    from pathlib import Path
    from tempfile import TemporaryDirectory

    previous_save = savegame.SAVE_PATH
    previous_dir = os.getcwd()
    with TemporaryDirectory(prefix="emberfall-test-") as tmp:
        try:
            os.chdir(tmp)
            savegame.SAVE_PATH = Path(tmp) / "savegame.json"
            return _run_test()
        finally:
            if pygame.mixer.get_init():
                pygame.mixer.music.stop()
                pygame.mixer.stop()
            pygame.quit()
            savegame.SAVE_PATH = previous_save
            os.chdir(previous_dir)


def _run_test():
    """Headless scripted playthrough: exercises movement, combat, weapons,
enemies, boss, damage, death/respawn and save/load. Prints PASS/FAIL."""
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    pygame.mixer.pre_init(22050, -16, 1, 512, allowedchanges=0)
    pygame.init()
    screen = pygame.display.set_mode((VIEW_W, VIEW_H))
    audio = Audio()
    fonts = hud.Fonts()
    game = Game(audio, fonts)
    errors = []

    def shot(name):
        try:
            pygame.image.save(screen, name)
        except Exception as e:
            errors.append(f"screenshot {name}: {e}")

    # menu render
    game.render(screen)
    shot("shot_menu.png")
    # start new game
    game.new_game()
    p = game.player
    frames_hit = 0
    prev_combo = 0
    for frame in range(1500):
        try:
            game.script_frame(frame)
            game.update(1 / 60)
            game.render(screen)
            pygame.display.flip()
            game.inp.end_frame()
            frames_hit += p.combo - prev_combo if p.combo > prev_combo else 0
            prev_combo = p.combo
            if frame == 400:
                shot("shot_play.png")
            # teleport to boss arena for the fight test
            if frame == 800:
                if game.state != "play":      # died on the way: respawn (tested)
                    game.respawn()
                p.x, p.y = BOSS_X - 260.0, float(GROUND_Y)
                game.boss_active = True
            if frame == 1100:
                shot("shot_boss.png")
        except Exception as e:
            errors.append(f"frame {frame}: {type(e).__name__}: {e}")
            break
    # force a death + respawn
    try:
        p.hp = 1
        p.invuln = 0                  # clear i-frames left by the scripted fight
        import combat
        fake = Enemy("ashling", p.x + 30, GROUND_Y)
        box = pygame.Rect(int(p.x - 20), int(p.y - 40), 40, 40)
        combat.enemy_hit_player(game, fake, 50, box)
        if game.state == "dying":
            for _ in range(120):
                game.update(1 / 60)
        assert game.state == "gameover", f"expected gameover, got {game.state}"
        game.respawn()
        assert game.state == "play" and p.hp == p.max_hp
    except Exception as e:
        errors.append(f"death/respawn: {type(e).__name__}: {e}")
    # save/load roundtrip
    try:
        p.sparks = 421
        game.save_now()
        d = savegame.load()
        assert d and d["sparks"] == 421, f"save roundtrip failed: {d}"
        game.load_game(d)
        assert game.player.sparks == 421
    except Exception as e:
        errors.append(f"save/load: {type(e).__name__}: {e}")
    # settings volume slider (mouse grab/drag)
    try:
        prev_state = game.state
        game.settings = hud.SettingsScreen(game.audio)
        game.state = "settings"
        s = game.settings
        track, _ = s._slider_rects()[0]
        assert s.mouse_down(track.x + 150, track.centery) is True, "grab mid-track failed"
        assert abs(game.audio.vol_music - .5) < .02, f"mid grab: {game.audio.vol_music}"
        assert s.mouse_move(track.right, track.centery), "drag to right end failed"
        assert game.audio.vol_music == 1.0, f"drag to right end: {game.audio.vol_music}"
        s.mouse_up()
        assert s.mouse_down(track.x + 30, track.centery) is True
        assert abs(game.audio.vol_music - .1) < .02, f"drag to left: {game.audio.vol_music}"
        s.mouse_up()
        t2, _ = s._slider_rects()[1]
        assert s.mouse_down(t2.x + 100, t2.centery) is True, "grab SFX row failed"
        assert abs(game.audio.vol_sfx - round(100 / 300, 3)) < .02, f"sfx drag: {game.audio.vol_sfx}"
        s.mouse_up()
        game.render(screen)
        shot("shot_settings.png")
        game.state = prev_state
    except Exception as e:
        errors.append(f"volume slider: {type(e).__name__}: {e}")
    # boss kill -> victory
    try:
        game.boss = Boss(BOSS_X, GROUND_Y)
        game.boss_active = True
        game.player.x = BOSS_X - 100.0
        game.boss.hp = 1
        game.boss.state = "recover"
        game.boss.invuln_t = 0
        import combat as ct
        hb = pygame.Rect(int(game.boss.x - 60), int(game.boss.y - 100), 120, 100)
        game.player.atk = dict(data=dict(dmg=50, box=(120, 100), kb=(0, -100), stun=.3),
                               hitset=set(), weapon="blade")
        ct._apply_hit(game.player, game.boss, game)
        game.player.atk = None
        assert game.boss.state == "dying", f"boss not dying: {game.boss.state}"
        for _ in range(300):
            game.update(1 / 60)
        assert game.state == "victory", f"expected victory, got {game.state}"
        game.render(screen)
        shot("shot_victory.png")
    except Exception as e:
        errors.append(f"boss/victory: {type(e).__name__}: {e}")
    print(f"play frames ok, combo hits landed: {frames_hit}, sparks: {p.sparks}, "
          f"damage dealt: {game.damage_dealt}, enemies alive: {len(game.enemies)}")
    if errors:
        print("TEST FAILURES:")
        for e in errors[:10]:
            print("  -", e)
        return 1
    print("ALL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(run_test() if os.environ.get("EMBERFALL_TEST") else main())
