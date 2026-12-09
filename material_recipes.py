"""Art-direction recipes. Each sample returns RGB, height, roughness and emission RGB."""
from dataclasses import dataclass
from material_ops import bar_distance, blend, ease, fbm, masonry, ramp, value, voronoi, warp


@dataclass(frozen=True)
class Palette:
    dark: tuple
    mid: tuple
    light: tuple

    def at(self, t):
        return ramp((self.dark, self.mid, self.light), t)


STONE = Palette((30, 35, 44), (72, 79, 88), (121, 131, 140))
BASALT = Palette((24, 23, 29), (62, 52, 55), (103, 83, 77))
GLASS = Palette((19, 17, 26), (44, 33, 48), (104, 83, 112))
IRON = Palette((26, 29, 32), (65, 68, 68), (126, 130, 125))
STEEL = Palette((37, 46, 57), (86, 101, 110), (150, 164, 166))
RUST = Palette((47, 29, 26), (108, 56, 34), (164, 101, 62))
TIMBER = Palette((28, 23, 22), (61, 44, 36), (116, 75, 50))
ASH = Palette((36, 35, 44), (90, 86, 93), (158, 149, 147))
LAVA = Palette((113, 32, 15), (213, 78, 23), (255, 182, 71))
BLACK = (0, 0, 0)


def rock(seed, name, palette):
    n = fbm(seed, 5, 6)
    broad = value(seed + 1, 3, 3)
    cells = voronoi(seed + 5, 7 if name == 'volcanic_rock' else 4, 5)
    seam = warp(lambda u, v: cells(u, v)[1], broad, value(seed + 6, 4, 4), .11)

    def sample(u, v):
        grain, field = n(u, v), broad(u, v)
        edge = ease(seam(u, v) / .19)
        tone = .23 + grain * .32 + field * .30 + edge * .13
        if name == 'weathered_masonry':
            edge = ease(bricks(u, v) / (.065 + grain * .06))
            tone = .23 + grain * .32 + field * .34 + edge * .15
        if name == 'molten_metal':
            heat = ease((field * .52 + grain * .48 - .22) / .57)
            crust = ease((grain - .51) * 5) * edge * .78
            hot = LAVA.at(.25 + heat * .75)
            return blend(hot, palette.at(tone), crust), .28 + crust * .48, .38 + crust * .36, blend(hot, BLACK, crust)
        hot = 0.
        if name == 'glowing_fractures':
            hot = (1 - ease(seam(u, v) / (.035 + field * .085))) * (.54 + field * .46)
        color = palette.at(tone * (.62 + .38 * edge))
        if name == 'ash_deposits':
            dust = ease((field + grain * .35 - .44) * 3)
            color = blend(color, ASH.at(grain * .7 + .19), dust)
        return blend(color, LAVA.at(hot), hot), .16 + edge * .42 + grain * .22, .29 if name == 'obsidian' else .88, blend(BLACK, LAVA.at(hot), hot)

    brick_grid = masonry(3, 4)
    # Keep mortar from consistently landing on the tile boundary.
    bricks = warp(lambda u, v: brick_grid(u + .13, v + .09),
                  value(seed + 7, 5, 5), n, .032)
    return sample


def manufactured(seed, name):
    n = fbm(seed, 6, 6)
    patch = value(seed + 1, 4, 4)
    grain = fbm(seed + 2, 23, 3)
    dents = voronoi(seed + 3, 11, 8)

    def sample(u, v):
        fine, broad, fiber = n(u, v), patch(u, v), grain(u, v)
        if name == 'industrial_grating':
            upright = 1 - ease((bar_distance(u, 6) - .10) / .10)
            cross = 1 - ease((bar_distance(v, 5) - .065) / .09)
            grid = max(upright, cross * .82)
            return blend((19, 19, 23), IRON.at(.36 + fine * .45), grid), .12 + grid * .63, .80, BLACK
        if name == 'burned_timber':
            seam = ease((bar_distance(u, 4) - .016) / .075)
            wood = TIMBER.at((.25 + fiber * .60) * (.63 + seam * .37))
            char = ease((broad - .42) * 3.8)
            return blend(wood, (25, 23, 25), char), .17 + seam * .32 + fiber * .21, .91, BLACK
        if name == 'soot_covered':
            soot = ease((broad + fine * .22 - .38) * 2.8)
            return blend(IRON.at(.44 + fine * .35), (28, 25, 29), soot), .33 + fine * .14, .60 + soot * .31, BLACK
        if name == 'forged_steel':
            impression = ease(dents(u, v)[0] / .63)
            return STEEL.at(.39 + fine * .30 + impression * .16), .28 + impression * .19 + fiber * .10, .41 + .16 * fine, BLACK
        edge = 1 - ease(bar_distance(v, 3) / .19)
        rust = ease((broad + edge * .29 + fine * .24 - .48) * 2.7)
        return blend(IRON.at(.38 + fine * .4), RUST.at(.26 + fine * .61), rust), .30 + fine * .13 + rust * .09, .52 + rust * .36, BLACK
    return sample


ROCKS = {
    'fractured_stone': STONE, 'weathered_masonry': STONE, 'volcanic_rock': BASALT,
    'obsidian': GLASS, 'molten_metal': BASALT, 'glowing_fractures': GLASS,
    'ash_deposits': STONE,
}
NAMES = tuple(ROCKS) + ('corroded_iron', 'forged_steel', 'industrial_grating', 'burned_timber', 'soot_covered')


def recipe(name, seed):
    if name in ROCKS:
        return rock(seed, name, ROCKS[name])
    if name in NAMES:
        return manufactured(seed, name)
    raise ValueError(f'unknown material: {name}')
