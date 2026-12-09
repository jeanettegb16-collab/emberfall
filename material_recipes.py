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
BASALT = Palette((19, 20, 25), (45, 38, 43), (113, 87, 76))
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
    seam = warp(lambda u, v: cells(u, v)[1], broad, value(seed + 6, 4, 4), .18)
    vesicles = value(seed + 9, 19, 17)
    strata = fbm(seed + 11, 3, 13, 2)

    def sample(u, v):
        grain, field = n(u, v), broad(u, v)
        edge = 1 - (1-ease(seam(u, v) / .13)) * ease((field-.19)*3.2)
        if name == 'volcanic_rock':
            pits = ease((vesicles(u,v) - .62) * 5.4) * ease((grain-.29)*4.8)
            slab = strata(u,v+.10*field)
            color = palette.at(.26 + .46*slab + .17*grain - .46*pits)
            return color, .46 + .20*slab - .31*pits, .96, BLACK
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
    scratches = value(seed + 3, 4, 31)
    pits = value(seed + 4, 23, 19)
    streak = fbm(seed + 5, 12, 3, 2)
    split = warp(lambda u,v: bar_distance(u,4), patch, n, .055)

    def sample(u, v):
        fine, broad = n(u, v), patch(u, v)
        if name == 'industrial_grating':
            upright = 1 - ease((bar_distance(u, 6) - .10) / .10)
            cross = 1 - ease((bar_distance(v, 5) - .065) / .09)
            grid = max(upright, cross * .82)
            return blend((19, 19, 23), IRON.at(.36 + fine * .45), grid), .12 + grid * .63, .80, BLACK
        if name == 'burned_timber':
            seam = ease((split(u,v) - .018) / .07)
            fiber = grain(u+.06*streak(u,v),v)
            char = ease((broad*.54 + (1-seam)*.24 + streak(u,v)*.22-.39)*5)
            scale = ease((fiber + fine*.35 - .74)*5)
            wood = TIMBER.at((.23 + fiber*.61)*(.63 + seam*.37))
            return blend(wood, (22+int(10*scale),21,23), char), .15 + seam*.34 + fiber*.14 - char*.10, .94, BLACK
        if name == 'soot_covered':
            lip = 1-ease(bar_distance(v,2)/.32)
            soot = ease((.60*streak(u,v)+.30*lip+.10*fine-.30)*5)
            return blend(IRON.at(.43+fine*.14), (24,22,23), soot), .38 + fine*.09, .59 + soot*.38, BLACK
        if name == 'forged_steel':
            scratch = ease((scratches(u,v)-.70)*7) * ease((broad-.40)*4)
            return STEEL.at(.49 + broad*.25 + scratch*.22), .49 + broad*.08 - scratch*.035, .32 + fine*.12, BLACK
        edge = 1 - ease(bar_distance(v, 3) / .25)
        drip = streak(u,v)
        rust = ease((broad*.38 + edge*.24 + drip*.30 + fine*.08 - .40) * 6)
        pit = ease((pits(u,v)-.50)*4)*rust
        color = blend(IRON.at(.46+fine*.19), RUST.at(.46+fine*.45-pit*.58), rust)
        return color, .46+fine*.08+rust*.09-pit*.21, .49+rust*.46, BLACK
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
