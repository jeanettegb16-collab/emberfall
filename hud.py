"""HUD and all menu screens. Every value shown is read live from game state."""
from functools import lru_cache
import pygame
import extra_art
import scene_art
from data import VIEW_W, VIEW_H, WEAPONS, WEAPON_ORDER, UPGRADES, RELICS


class Fonts:
    def __init__(self):
        self.s = pygame.font.Font(None, 24)
        self.m = pygame.font.Font(None, 30)
        self.l = pygame.font.Font(None, 44)
        self.xl = pygame.font.Font(None, 76)


def bar(surf, x, y, w, h, frac, col, bg=(30, 26, 34)):
    pygame.draw.rect(surf, bg, (x, y, w, h), border_radius=4)
    if frac > 0:
        pygame.draw.rect(surf, col, (x + 2, y + 2, max(2, int((w - 4) * max(0, min(1, frac)))), h - 4), border_radius=3)
    pygame.draw.rect(surf, (90, 84, 100), (x, y, w, h), 1, border_radius=4)


@lru_cache(maxsize=32)
def instrument_plate(w, h):
    baked = scene_art.frame(extra_art.plate(w, h))
    if baked is not None:
        return baked
    template = scene_art.frame('hud/plate/default')
    if template is not None:
        return pygame.transform.scale(template, (w,h))
    plate = pygame.Surface((w, h), pygame.SRCALPHA)
    shape = ((0,8),(8,0),(w-9,0),(w-1,8),(w-1,h-9),(w-9,h-1),(8,h-1),(0,h-9))
    pygame.draw.polygon(plate, (33, 32, 34, 255), shape)
    pygame.draw.lines(plate, (119, 98, 68), True, shape, 2)
    pygame.draw.line(plate, (70, 66, 60), (9, 3), (w-10,3))
    pygame.draw.line(plate, (17, 17, 20), (9,h-4), (w-10,h-4))
    for x, y in ((8,8),(w-9,8),(8,h-9),(w-9,h-9)):
        pygame.draw.circle(plate, (14, 14, 16), (x,y), 3)
        pygame.draw.line(plate, (158,132,88), (x-1,y-1),(x+1,y-1))
    return plate


def segmented(surf, x, y, value, maximum, color):
    socket = scene_art.frame(extra_art.SLOT)
    for i in range(12):
        slot = pygame.Rect(x + i * 13, y, 11, 9)
        if socket is not None:
            surf.blit(socket, slot.topleft)
        else:
            pygame.draw.rect(surf, (17,18,21), slot)
        portion = max(0, min(1, 12 * value / maximum - i))
        fill = round(portion * 11)
        if fill:
            pygame.draw.rect(surf, color, (slot.x, slot.y+1, fill, 7))
            pygame.draw.line(surf, tuple(min(255, c+25) for c in color),
                             (slot.x,slot.y+1),(slot.x+fill-1,slot.y+1))


def weapon_glyph(surf, key, x, y, color):
    image = scene_art.frame(extra_art.glyph(key))
    if image is not None:
        surf.blit(image, image.get_rect(center=(x, y)))
        return
    pygame.draw.circle(surf, (19,20,22), (x,y), 13)
    pygame.draw.circle(surf, (112,95,71), (x,y), 13, 1)
    if key == 'blade':
        pygame.draw.polygon(surf, color, ((x-6,y+6),(x-4,y+1),(x+6,y-7),(x+3,y-1)))
        pygame.draw.line(surf, color, (x-7,y),(x-2,y+5), 2)
    elif key == 'hammer':
        pygame.draw.line(surf, color, (x-6,y+6),(x+2,y-2), 3)
        pygame.draw.polygon(surf, color, ((x-4,y-4),(x+1,y-9),(x+8,y-3),(x+3,y+2)))
    elif key == 'lance':
        for offset in (-3,3):
            pygame.draw.line(surf, color, (x-8,y-offset+3),(x+6,y-offset-3), 2)
    else:
        pygame.draw.rect(surf, (167,124,70), (x-8,y-4,12,9))
        pygame.draw.lines(surf, color, False, ((x+1,y+2),(x+8,y+2),(x+8,y-3),(x+1,y-3)), 2)
        pygame.draw.line(surf, (202,254,233), (x-5,y),(x+3,y), 2)


def draw_hud(surf, g, fonts, pixel=False):
    p = g.player
    ink, amber = (225,211,182), (247,185,94)
    surf.blit(instrument_plate(312, 78), (14,14))
    resources = (('VIT', p.hp, p.max_hp, (203,81,62)),
                 ('STA', p.stamina, p.max_stamina, (201,157,83)),
                 ('ARC', p.energy, p.max_energy, (93,199,171)))
    for index, (label, value, maximum, color) in enumerate(resources):
        y = 24 + index * 21
        surf.blit(fonts.s.render(label, True, ink), (32,y))
        segmented(surf, 80, y+4, value, maximum, color)
        number = fonts.s.render(f'{int(value)}/{maximum}', True, ink)
        surf.blit(number, number.get_rect(topright=(302,y)))
    if p.guarding:
        pygame.draw.circle(surf, amber, (315,53), 3)

    surf.blit(instrument_plate(312, 43), (14,97))
    w = WEAPONS[p.wkey]
    weapon_glyph(surf, p.wkey, 36, 118, w['color'])
    surf.blit(fonts.m.render(w['name'], True, ink), (56,107))
    for i in range(len(WEAPON_ORDER)):
        pygame.draw.rect(surf, amber if i == p.weapon_idx else (83,76,66), (191+i*8,127,5,3))
    surf.blit(fonts.s.render('E', True, (162,143,109)), (224,108))
    pygame.draw.circle(surf, amber, (254,118), 4)
    count = fonts.s.render(str(p.sparks), True, amber)
    surf.blit(count, count.get_rect(midright=(309,119)))
    if p.wkey == 'arc':
        costs = f"LMB {w['combo'][0]['energy']}  /  Ctrl+LMB {w['heavy']['energy']}"
        text = 'INSUFFICIENT ENERGY' if p.energy_denied > 0 else costs
        surf.blit(instrument_plate(242, 28), (14,145))
        surf.blit(fonts.s.render(text, True, amber if p.energy_denied > 0 else (170,225,203)), (28,150))
        if g.state == 'play' and g.inp.pointer is not None:
            x,y = g.inp.pointer
            reticle = scene_art.frame(extra_art.RETICLE)
            if reticle is not None:
                surf.blit(reticle, reticle.get_rect(center=(x, y)))
            else:
                for start,end in (((x-9,y),(x-4,y)),((x+4,y),(x+9,y)),((x,y-9),(x,y-4)),((x,y+4),(x,y+9))):
                    pygame.draw.line(surf,(137,229,196),start,end)
    # combo counter
    if p.combo >= 2:
        scale = min(1.4, 1 + .1 * max(0, p.combo_t - 1.7) * 10)
        txt = fonts.l.render(f"x{p.combo}", True, (255, 200, 90))
        if scale != 1:
            txt = pygame.transform.smoothscale(txt, (int(txt.get_width() * scale), int(txt.get_height() * scale)))
        surf.blit(txt, (VIEW_W - 140, 30))
    # active relic passives
    rx = VIEW_W - 24
    for key in ("ward", "heart", "swift"):
        if key in g.relics:
            col = {"ward": (170, 130, 255), "heart": (255, 90, 80), "swift": (160, 220, 255)}[key]
            pygame.draw.polygon(surf, col, [(rx, 24), (rx + 8, 34), (rx, 44), (rx - 8, 34)])
            rx -= 22
    # boss bar
    b = g.boss
    if b is not None and b.state != "dying" and g.boss_active:
        bw = 560
        x = VIEW_W // 2 - bw // 2
        surf.blit(fonts.m.render(b.def_["name"], True, (255, 170, 90)),
                  (VIEW_W // 2 - fonts.m.size(b.def_["name"])[0] // 2, VIEW_H - 64))
        bar(surf, x, VIEW_H - 48, bw, 14, b.hp / b.max_hp, (255, 90, 50))
        for fraction in (.33, .66):
            tick_x = x + round(bw * fraction)
            pygame.draw.line(surf, (238, 174, 146), (tick_x, VIEW_H - 47), (tick_x, VIEW_H - 35))
        if b.state == "recover":
            text = fonts.s.render("CORE EXPOSED", True, (255, 235, 160))
            surf.blit(text, (VIEW_W // 2 - text.get_width() // 2, VIEW_H - 85))
    if g.state == "play":
        area = g.level.room_at(p.x)[3]
        title = fonts.s.render(area, True, (223, 207, 182))
        area_rect = title.get_rect(midtop=(VIEW_W // 2, 22))
        frame = area_rect.inflate(38, 12)
        surf.blit(instrument_plate(frame.w, frame.h), frame)
        surf.blit(title, area_rect)
        if g.objective:
            text, detail, destination = g.objective
            objective_card(surf, fonts, text, detail)
            if destination is not None and text == 'Exit unlocked':
                ox, oy = g.cam.offset()
                x = max(28, min(VIEW_W - 28, round(destination - ox)))
                y = round(376 - oy)
                pygame.draw.lines(surf, (164,244,187), False, [(x-9,y-5),(x,y+4),(x+9,y-5)], 2)
        if g.objective_feedback and g.clock < g.objective_feedback[1]:
            toast = fonts.s.render(g.objective_feedback[0], True, (255,203,129))
            surf.blit(toast, toast.get_rect(midtop=(VIEW_W // 2, 113)))
        if g.prompts:
            prompt = fonts.m.render(g.prompts[0], True, (237, 227, 205))
            center = (VIEW_W//2, VIEW_H-130 if g.boss_active else VIEW_H-56)
            rect = prompt.get_rect(center=center)
            frame = rect.inflate(30, 14)
            pygame.draw.rect(surf, (31, 28, 28), frame)
            pygame.draw.rect(surf, (111, 92, 67), frame, 1)
            surf.blit(prompt, rect)


def objective_card(surf, fonts, text, detail):
    title = fonts.s.render(text, True, (237, 227, 205))
    sub = fonts.s.render(detail, True, (189, 166, 123)) if detail else None
    w = max(title.get_width(), sub.get_width() if sub else 0) + 30
    center = VIEW_W // 2
    frame = pygame.Rect(center - w // 2, 46, w, 49 if sub else 27)
    surf.blit(instrument_plate(frame.w, frame.h), frame)
    surf.blit(title, title.get_rect(midtop=(center, 50)))
    if sub:
        surf.blit(sub, sub.get_rect(midtop=(center, 72)))


# ------------------------------------------------------------------ menus ---
class Menu:
    """Generic vertical list menu."""

    def __init__(self, title, items, on_select):
        self.title = title
        self.items = items          # list of (label, enabled)
        self.sel = 0
        self.on_select = on_select
        self.fonts = None

    def handle(self, key, fonts):
        if key in ("up",):
            for d in (-1, -2, -3):
                j = (self.sel + d) % len(self.items)
                if self.items[j][1]:
                    self.sel = j
                    return "ui"
        elif key == "down":
            for d in (1, 2, 3):
                j = (self.sel + d) % len(self.items)
                if self.items[j][1]:
                    self.sel = j
                    return "ui"
        elif key == "confirm":
            if self.items[self.sel][1]:
                return "select"
        return None

    def draw(self, surf, fonts):
        w, h = 420, 90 + len(self.items) * 38
        x, y = VIEW_W // 2 - w // 2, VIEW_H // 2 - h // 2
        panel(surf, x, y, w, h)
        surf.blit(fonts.l.render(self.title, True, (255, 210, 140)),
                  (VIEW_W // 2 - fonts.l.size(self.title)[0] // 2, y + 18))
        for i, (label, en) in enumerate(self.items):
            col = (240, 235, 245) if en else (90, 86, 100)
            txt = fonts.m.render(("> " if i == self.sel else "   ") + label, True, col)
            surf.blit(txt, (x + 60, y + 64 + i * 38))


def notice(surf, fonts, text, dy=0):
    """Concise transient message, e.g. save feedback under the pause menu."""
    img = fonts.s.render(text, True, (255, 176, 120))
    rect = img.get_rect(midtop=(VIEW_W // 2, VIEW_H - 46 + dy))
    frame = rect.inflate(24, 10)
    pygame.draw.rect(surf, (31, 28, 28), frame)
    pygame.draw.rect(surf, (111, 92, 67), frame, 1)
    surf.blit(img, rect)


def rank_badges(x, y, count, size=14, step=18):
    """Non-overlapping rank pips for one Forge row."""
    return [pygame.Rect(x + i * step, y, size, size) for i in range(count)]


def panel(surf, x, y, w, h):
    image = scene_art.frame('hud/menu_panel')
    if image is not None:
        surf.blit(pygame.transform.scale(image, (w,h)), (x,y))
        return
    p = pygame.Surface((w, h), pygame.SRCALPHA)
    p.fill((18, 14, 24, 235))
    pygame.draw.rect(p, (255, 140, 60, 255), (0, 0, w, h), 2, border_radius=8)
    surf.blit(p, (x, y))


CONTROLS_TEXT = [
    "A / D or Left / Right - move",
    "W / Space - jump (hold for height; press again to double jump)",
    "S - crouch or drop through a catwalk",
    "Left click - light   /   Ctrl + left click - heavy",
    "Hold right click - frontal guard (uses stamina on impact)",
    "Shift - dodge   /   E - cycle weapon   /   1-4 - select weapon",
    "F - rest at a brazier (checkpoint + save)",
    "Esc - pause; Forge upgrades cost sparks",
]


class ControlsScreen:
    def handle(self, key):
        return None

    def draw(self, surf, fonts):
        w, h = 760, 420
        panel(surf, VIEW_W // 2 - w // 2, VIEW_H // 2 - h // 2, w, h)
        surf.blit(fonts.l.render("Controls", True, (255, 210, 140)),
                  (VIEW_W // 2 - 60, VIEW_H // 2 - h // 2 + 20))
        for i, line in enumerate(CONTROLS_TEXT):
            surf.blit(fonts.m.render(line, True, (220, 215, 230)),
                      (VIEW_W // 2 - w // 2 + 40, VIEW_H // 2 - h // 2 + 70 + i * 38))
        surf.blit(fonts.s.render("Esc / Enter to go back", True, (150, 145, 160)),
                  (VIEW_W // 2 - 90, VIEW_H // 2 + h // 2 - 34))


class SettingsScreen:
    SLIDER_W = 300

    def __init__(self, audio, game=None):
        self.audio = audio
        self.game = game
        self._display_error = False
        self._focus = 0
        self._drag = None          # row currently being dragged with the mouse

    def _slider_rects(self):
        """(track rect, grab rect) per volume slider; geometry matches draw()."""
        w, h = 480, 300
        x0 = VIEW_W // 2 - w // 2 + 40
        out = []
        for i in range(2):
            track = pygame.Rect(x0, VIEW_H // 2 - h // 2 + 114 + i * 70, self.SLIDER_W, 12)
            out.append((track, track.inflate(0, 16)))
        return out

    def _set_from_x(self, row, x):
        track, _ = self._slider_rects()[row]
        vol = round(max(0.0, min(1.0, (x - track.x) / self.SLIDER_W)), 3)
        a = self.audio
        if row == 0:
            a.vol_music = vol
        else:
            a.vol_sfx = vol
        a.apply_volumes()

    @staticmethod
    def crt_row():
        return pygame.Rect(VIEW_W // 2 - 200, VIEW_H // 2 + 72, 400, 30)

    def cycle_crt(self, direction):
        from presentation import CRT
        import savegame

        choice = CRT[(CRT.index(self.game.crt_style) + direction) % len(CRT)]
        self.game.crt_style = choice
        self._display_error = not savegame.save_crt(choice)
        return 'ui'

    def mouse_down(self, x, y):
        if self.game is not None and self.crt_row().collidepoint(x, y):
            self._focus = 2
            return self.cycle_crt(1)
        for i, (_, grab) in enumerate(self._slider_rects()):
            if grab.collidepoint(x, y):
                self._drag = i
                self._focus = i
                self._set_from_x(i, x)
                return True
        return False

    def mouse_move(self, x, y):
        if self._drag is not None:
            old = self.audio.vol_music if self._drag == 0 else self.audio.vol_sfx
            self._set_from_x(self._drag, x)
            new = self.audio.vol_music if self._drag == 0 else self.audio.vol_sfx
            # audible feedback: one tick per 5% step crossed while dragging
            return "tick" if int(new / .05) != int(old / .05) else "moved"
        return None

    def mouse_up(self):
        self._drag = None

    def handle(self, key):
        a = self.audio
        if self._focus == 2 and key in ('left', 'right', 'confirm'):
            return self.cycle_crt(-1 if key == 'left' else 1)
        if key == "left":
            if self._focus == 0:
                a.vol_music = max(0, a.vol_music - .1)
            else:
                a.vol_sfx = max(0, a.vol_sfx - .1)
            a.apply_volumes()
            return "ui"
        if key == "right":
            if self._focus == 0:
                a.vol_music = min(1, a.vol_music + .1)
            else:
                a.vol_sfx = min(1, a.vol_sfx + .1)
            a.apply_volumes()
            return "ui"
        if key in ("up", "down"):
            self._focus = (self._focus + (1 if key == "down" else -1)) % (3 if self.game is not None else 2)
            return "ui"
        if key == "confirm":
            if self._focus == 0:
                a.mute_music = not a.mute_music
            else:
                a.mute_sfx = not a.mute_sfx
            a.apply_volumes()
            return "ui"
        return None

    def draw(self, surf, fonts):
        w, h = 480, 300
        panel(surf, VIEW_W // 2 - w // 2, VIEW_H // 2 - h // 2, w, h + (66 if self.game is not None else 0))
        surf.blit(fonts.l.render("Settings", True, (255, 210, 140)),
                  (VIEW_W // 2 - 60, VIEW_H // 2 - h // 2 + 18))
        a = self.audio
        rows = [("Music", a.vol_music, a.mute_music), ("SFX", a.vol_sfx, a.mute_sfx)]
        for i, (name, vol, mute) in enumerate(rows):
            y = VIEW_H // 2 - h // 2 + 84 + i * 70
            x0 = VIEW_W // 2 - w // 2 + 40
            mark = "> " if self._focus == i else "   "
            surf.blit(fonts.m.render(mark + name + ("  [muted]" if mute else ""), True,
                                     (240, 235, 245) if self._focus == i else (180, 175, 190)),
                      (x0, y))
            if scene_art.blit(surf, extra_art.SLIDER, (x0,y+30)) is None:
                bar(surf, x0, y + 30, self.SLIDER_W, 12, vol, (120, 190, 220))
            elif vol > 0:
                pygame.draw.rect(surf, (120,190,220), (x0+2,y+32,round((self.SLIDER_W-4)*vol),8))
            hx = int(x0 + self.SLIDER_W * max(0.0, min(1.0, vol)))
            pygame.draw.rect(surf, (235, 230, 245) if not mute else (120, 116, 130),
                             (hx - 3, y + 26, 6, 20), border_radius=2)
        if self.game is not None:
            row = self.crt_row()
            prefix = '> ' if self._focus == 2 else '   '
            surf.blit(fonts.m.render(prefix + 'CRT: ' + self.game.crt_style.title(), True, (242,209,156)), row)
            if self._display_error:
                surf.blit(fonts.s.render('Could not save display preference', True, (255,154,110)), (row.x, row.bottom))
        hint = fonts.s.render("Up/Down select | Left/Right adjust | Enter change | Esc back",
                              True, (150, 145, 160))
        surf.blit(hint, (VIEW_W // 2 - hint.get_width() // 2, VIEW_H // 2 + h // 2 - 30 + (66 if self.game is not None else 0)))


class ForgeScreen:
    """Upgrades: spend sparks. Purchases apply immediately to combat stats."""

    def __init__(self, game):
        self.g = game
        self.sel = 0

    def handle(self, key):
        if key == "up":
            self.sel = (self.sel - 1) % len(UPGRADES)
            return "ui"
        if key == "down":
            self.sel = (self.sel + 1) % len(UPGRADES)
            return "ui"
        if key == "confirm":
            u = UPGRADES[self.sel]
            lvl = self.g.upgrades.get(u["key"], 0)
            cost = u["cost"][lvl] if lvl < u["max"] else None
            if cost is not None and self.g.player.sparks >= cost:
                self.g.player.sparks -= cost
                self.g.upgrades[u["key"]] = lvl + 1
                self.g.player.recalc()
                return "buy"
            return "ui"
        return None

    def draw(self, surf, fonts):
        w, h = 560, 400
        panel(surf, VIEW_W // 2 - w // 2, VIEW_H // 2 - h // 2, w, h)
        x0 = VIEW_W // 2 - w // 2 + 30
        y0 = VIEW_H // 2 - h // 2 + 18
        surf.blit(fonts.l.render("The Forge", True, (255, 210, 140)), (x0, y0))
        surf.blit(fonts.m.render(f"Sparks: {self.g.player.sparks}", True, (255, 220, 140)),
                  (VIEW_W // 2 + w // 2 - 170, y0 + 8))
        for i, u in enumerate(UPGRADES):
            y = y0 + 66 + i * 62
            lvl = self.g.upgrades.get(u["key"], 0)
            col = (240, 235, 245) if i == self.sel else (180, 175, 190)
            surf.blit(fonts.m.render(("> " if i == self.sel else "   ") + u["name"] + " - " + u["desc"],
                                     True, col), (x0, y))
            for j, rect in enumerate(rank_badges(x0 + 380, y + 2, u["max"])):
                key = extra_art.RANK_FILLED if j < lvl else extra_art.RANK_EMPTY
                if scene_art.place(surf, key, *rect.center) is None:
                    pygame.draw.rect(surf, (255, 190, 60) if j < lvl else (70, 66, 80), rect, border_radius=2)
            if lvl >= u["max"]:
                surf.blit(fonts.s.render("MAX", True, (150, 200, 150)), (x0 + 380, y + 22))
            elif self.g.player.sparks >= u["cost"][lvl]:
                surf.blit(fonts.s.render(f"{u['cost'][lvl]} sparks", True, (255, 220, 140)), (x0 + 380, y + 22))
            else:
                surf.blit(fonts.s.render(f"need {u['cost'][lvl]}", True, (120, 100, 90)), (x0 + 380, y + 22))
        surf.blit(fonts.s.render("Up/Down select  Enter buy  Esc back", True, (150, 145, 160)),
                  (x0, VIEW_H // 2 + h // 2 - 30))


class InventoryScreen:
    def __init__(self, game):
        self.g = game

    def handle(self, key):
        return None

    def draw(self, surf, fonts):
        w, h = 560, 420
        panel(surf, VIEW_W // 2 - w // 2, VIEW_H // 2 - h // 2, w, h)
        x0 = VIEW_W // 2 - w // 2 + 30
        y0 = VIEW_H // 2 - h // 2 + 18
        surf.blit(fonts.l.render("Inventory", True, (255, 210, 140)), (x0, y0))
        y = y0 + 60
        for i, k in enumerate(WEAPON_ORDER):
            wdef = WEAPONS[k]
            mark = "[equipped]" if i == self.g.player.weapon_idx else ""
            surf.blit(fonts.m.render(f"{wdef['name']} {mark}", True, wdef["color"]), (x0, y))
            y += 34
        y += 14
        surf.blit(fonts.m.render("Relics found:", True, (200, 195, 210)), (x0, y))
        y += 34
        if not self.g.relics:
            surf.blit(fonts.s.render("- none yet (search the ruins)", True, (130, 126, 140)), (x0 + 10, y))
        for key in ("ward", "heart", "swift"):
            if key in self.g.relics:
                r = RELICS[key]
                surf.blit(fonts.s.render(f"- {r['name']}: {r['desc']}", True, (230, 225, 240)), (x0 + 10, y))
                y += 28
        y += 16
        p = self.g.player
        surf.blit(fonts.s.render(f"Max HP {p.max_hp}   Damage x{p.dmg_mult():.2f}   Sparks earned {self.g.sparks_earned}",
                                 True, (170, 165, 180)), (x0, y))
        surf.blit(fonts.s.render("Esc back", True, (150, 145, 160)), (x0, VIEW_H // 2 + h // 2 - 30))
