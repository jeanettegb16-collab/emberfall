"""EMBERFALL - data-driven definitions.

All gameplay tuning lives here: weapons/attacks, enemy archetypes,
upgrades, relics and the hand-built level layout. Changing numbers in this
file changes the game without touching engine code.
"""

VIEW_W, VIEW_H = 1280, 720
GRAVITY = 2300.0
WORLD_W, WORLD_H = 13200, 720
GROUND_Y = 640

# ---------------------------------------------------------------- weapons ---
# Each attack stage: dmg, startup/active/recovery (seconds), box=(w,h) hitbox,
# kb=(vx,vy) knockback, stun (s), cost (stamina), lunge (forward px/s during
# active frames), finisher flag.
WEAPONS = {
    "blade": dict(
        name="Cinder Blade", color=(255, 140, 60),
        combo=[
            dict(dmg=9,  startup=.08, active=.06, recovery=.13, box=(54, 44), kb=(140, -70),   stun=.26, cost=10, lunge=0),
            dict(dmg=10, startup=.08, active=.06, recovery=.13, box=(56, 44), kb=(150, -80),   stun=.26, cost=10, lunge=0),
            dict(dmg=16, startup=.16, active=.10, recovery=.30, box=(62, 52), kb=(280, -340),  stun=.75, cost=18, lunge=0, finisher=True),
        ],
        heavy=dict(dmg=18, startup=.18, active=.14, recovery=.34, box=(120, 110), kb=(240, -260), stun=.6, cost=25, lunge=0, spin=True),
        air=dict(dmg=9, startup=.08, active=.12, recovery=.18, box=(56, 64), kb=(120, -120), stun=.3, cost=12, lunge=0),
    ),
    "hammer": dict(
        name="Gearhammer", color=(170, 190, 220),
        combo=[
            dict(dmg=15, startup=.22, active=.08, recovery=.26, box=(66, 54), kb=(220, -120), stun=.45, cost=14, lunge=0),
            dict(dmg=24, startup=.30, active=.12, recovery=.42, box=(74, 64), kb=(380, -380), stun=.9,  cost=22, lunge=0, finisher=True),
        ],
        heavy=dict(dmg=30, startup=.34, active=.12, recovery=.5, box=(86, 78), kb=(340, -460), stun=1.0, cost=30, lunge=0, spin=True),
        air=dict(dmg=18, startup=.24, active=.14, recovery=.3, box=(70, 70), kb=(260, -160), stun=.5, cost=18, lunge=0),
    ),
    "lance": dict(
        name="Twin Sparks", color=(120, 220, 255),
        combo=[
            dict(dmg=6,  startup=.06, active=.05, recovery=.10, box=(84, 30), kb=(90, -40),    stun=.2,  cost=8,  lunge=260),
            dict(dmg=7,  startup=.06, active=.05, recovery=.10, box=(88, 30), kb=(100, -50),   stun=.2,  cost=8,  lunge=260),
            dict(dmg=12, startup=.14, active=.12, recovery=.26, box=(96, 40), kb=(240, -260),  stun=.55, cost=15, lunge=380, finisher=True),
        ],
        heavy=dict(dmg=14, startup=.12, active=.16, recovery=.3, box=(130, 36), kb=(300, -200), stun=.5, cost=20, lunge=430),
        air=dict(dmg=7, startup=.08, active=.10, recovery=.16, box=(90, 34), kb=(100, -60), stun=.25, cost=10, lunge=300),
    ),
    "arc": dict(name="Arc-Caster", color=(103, 240, 194),
        combo=[dict(dmg=7, startup=.10, active=.055, recovery=.25, energy=18,
                    kb=(62, 0), stun=.14, speed=860, life=.59, radius=5)],
        heavy=dict(dmg=18, startup=.30, active=.09, recovery=.42, energy=42,
                   kb=(145, -70), stun=.32, speed=630, life=.87, radius=10)),
}
WEAPON_ORDER = ["blade", "hammer", "lance", "arc"]
# Special mechanics (implemented in combat/player):
#  blade  -> finisher on a grounded enemy EXECUTES: +60% dmg and grants i-frames
#  hammer -> ARMOR BREAK: full damage vs armored foes and staggers them mid-attack
#  lance  -> thrusts grant brief i-frames in startup and lunge the player forward

# ---------------------------------------------------------------- enemies ---
ENEMIES = {
    "ashling": dict(name="Ashling",     hp=40,  speed=120, w=36, h=52, dmg=10, tele=.5,  active=.18, rec=.7,
                    atk_range=54, contact=0, engage=420, drop=8,  color=(200, 90, 60)),
    "skitter": dict(name="Skitter",     hp=24,  speed=300, w=30, h=34, dmg=8,  tele=.32, active=.14, rec=.5,
                    atk_range=46, contact=0, engage=380, drop=6,  color=(240, 170, 80)),
    "bulwark": dict(name="Bulwark",     hp=95,  speed=60,  w=52, h=64, dmg=16, tele=.7,  active=.22, rec=1.0,
                    atk_range=68, contact=0, engage=380, drop=15, armor=.6, color=(150, 160, 180)),
    "wick":    dict(name="Wick Caster", hp=34,  speed=95,  w=34, h=54, dmg=9,  tele=.55, active=.1,  rec=.8,
                    atk_range=420, contact=0, engage=520, drop=12, ranged=True, bolt_speed=360, color=(150, 220, 160)),
    "herald":  dict(name="Herald",      hp=140, speed=175, w=44, h=60, dmg=14, tele=.45, active=.2,  rec=.8,
                    atk_range=64, contact=0, engage=460, drop=30, elite=True, color=(230, 90, 140)),
}

BOSS = dict(name="The Furnace Warden", hp=650, w=88, h=120, speed=150, dmg=14, drop=150,
            color=(255, 90, 40))

# ---------------------------------------------------------------- upgrades --
UPGRADES = [
    dict(key="vitality", name="Ash Heart",   desc="+20 Max HP",        max=3, cost=[150, 250, 400]),
    dict(key="edge",     name="Ember Edge",  desc="+10% Damage",       max=3, cost=[200, 300, 450]),
    dict(key="breath",   name="Swift Soot",  desc="+25% Stamina Regen",max=2, cost=[120, 200]),
    dict(key="guard",    name="Cinder Ward", desc="-12% Damage Taken", max=2, cost=[180, 300]),
]

RELICS = {
    "ward":  dict(name="Ashen Ward",  desc="-15% damage taken"),
    "heart": dict(name="Ember Heart", desc="+25 max HP"),
    "swift": dict(name="Soot Wing",   desc="-30% dash stamina cost"),
}

# ------------------------------------------------------------------- level --
# Horizontal scene bands and world-space wayfinding markers.
AREAS = [(0, "Ashen Gate"), (1390, "Foundry Ruins"),
         (2990, "Ember Spire"), (4480, "Furnace Approach")]
# Tutorial bays within the entrance complex; each instruction stays until done or exited.
TUTORIAL_BAYS = (
    (0, 360, "move", "A / D - Move through the entrance"),
    (360, 520, "light", "Left click - Practice a light attack"),
    (520, 690, "guard", "Hold right click - Brace against frontal attacks"),
    (690, 890, "heavy", "Ctrl + left click - Commit to a heavy attack"),
    (890, 1390, "jump", "W / Space - Jump; press again in the air"),
    (1390, 1680, "dash", "Shift - Dodge through danger"),
    (4480, 4930, "arc", "4 - Equip the Arc-Caster, aim at the cursor and fire"),
)
ROOM_GUIDANCE = {
    "foundry": "Upper catwalk: dodge relic  /  Lower works: armored cache",
    "spire": "Climb the catwalks or take cover across the furnace lane",
    "pumps": "Cross the pump banks to reach the broken lift",
    "lift": "Follow the suspended platforms; watch the spiked basin",
    "gallery": "Optional supplies above  /  Press Hall straight ahead",
    "seal": "Rest at the final brazier, then enter the Furnace",
    "warden": "Survive the Warden's attacks and strike when its core opens",
}
# Height changes and cover matter more than total route length.
SOLIDS = [
    (-40, 320, 40, 400),                     # world boundary behind the gate
    (0, 640, 1040, 80), (1040, 691, 245, 29), (1285, 640, 5305, 80),
    (6590, 687, 280, 33), (6870, 640, 4410, 80), (11280, 640, 1920, 80),
    (4970, 555, 82, 85), (5310, 580, 74, 60), # pump banks
    (6190, 524, 80, 116), (6440, 554, 92, 86), # lift climb
    (8770, 571, 112, 69),                    # upper inspection stair
    (1840, 582, 92, 58),                        # lower works: cover block
    (3240, 568, 92, 72),                       # spire: breaks the Wick lane
    (13110, 315, 90, 325),                     # final wall, not an entry obstacle
]
ONEWAYS = [
    (1095, 589, 128, 14),                      # first jump; safe basin below
    (1460, 554, 160, 14), (1680, 492, 150, 14),
    (1915, 477, 625, 14),                      # foundry Wick's catwalk
    (2590, 545, 146, 14),                      # descent to cooling shrine
    (3100, 556, 112, 14), (3280, 484, 165, 14),
    (3510, 472, 208, 14), (3775, 533, 155, 14),
    (6030, 574, 132, 14), (6235, 462, 145, 14), (6470, 416, 195, 14),
    (6710, 480, 172, 14), (6970, 539, 174, 14),
    (8690, 551, 100, 14), (8870, 490, 154, 14), (9080, 442, 186, 14),
    (9325, 503, 175, 14), (9545, 554, 224, 14),
    (10420, 529, 104, 14), (10820, 502, 110, 14),
]
SPIKES = [(3490, 624, 108, 16), (6656, 671, 155, 16), (9610, 624, 117, 16)]
LAVA = []                                      # greybox: no mandatory lethal gaps

CHECKPOINTS = [dict(id="gate", x=240, y=640), dict(id="shrine", x=2820, y=640),
               dict(id="pumps", x=4660, y=640), dict(id="gallery", x=8460, y=640),
               dict(id="furnace", x=11830, y=640)]
LEGACY_CHECKPOINTS = ("gate", "gate", "shrine", "shrine", "furnace", "furnace")

# kind, x, feet y, optional unique reward id (amount)
SPAWNERS = [
    ("ashling", 740, 640),
    ("bulwark", 2190, 640, ("lower_cache", 44)),
    ("wick", 2290, 477),
    ("skitter", 3395, 640), ("wick", 3720, 640),
    ("herald", 4120, 640),
]

# Preserve legacy IDs so Continue does not reissue previously claimed rewards.
COINS = [
    ("c1", 550, 610, 12), ("c2", 833, 610, 12), ("c3", 950, 610, 12),
    ("c4", 1135, 557, 8), ("c5", 1190, 557, 8),
    ("c6", 1510, 522, 8), ("c7", 1760, 418, 10), ("c8", 1970, 610, 12),
    ("c9", 2135, 445, 10), ("c10", 2480, 610, 12), ("c11", 2320, 445, 10),
    ("c12", 2470, 445, 12), ("c13", 2670, 610, 16), ("c14", 2780, 610, 18),
    ("c15", 2868, 610, 18), ("c16", 3170, 526, 8), ("c17", 3430, 610, 8),
    ("c18", 3630, 440, 10), ("c19", 3960, 610, 10),
    ("c20", 4370, 610, 10), ("c21", 4770, 610, 10),
    ("pump_stock", 5415, 610, 15), ("lift_high", 6530, 390, 26),
    ("lift_crossing", 6750, 454, 14), ("manifold_supply", 7190, 608, 16),
    ("inspection_cache", 9170, 415, 40), ("inspection_exit", 9500, 476, 16),
    ("seal_stock", 11380, 610, 26), ("furnace_supply", 11980, 610, 10),
]
HEALS = [("h1", 2010, 610), ("h2", 3850, 502), ("h3", 4470, 610), ("h4", 7190, 610), ("h5", 9150, 410), ("h6", 11380, 610)]
RELIC_PICKUPS = [("rw", "swift", 2485, 445), ("rh", "heart", 3650, 440),
                 ("rwa", "ward", 4260, 610)]

BOSS_X = 12570
ARENA_START = BOSS_X - 500
ARENA_RIGHT = 13110


# ID, left, right, public room name. Positions are in world coordinates.
ROOMS = (
    ("entrance", 0, 1390, "Ashen Gate"), ("foundry", 1390, 2990, "Foundry Ruins"),
    ("spire", 2990, 4480, "Ember Spire"), ("pumps", 4480, 5940, "Condensate Works"),
    ("lift", 5940, 7140, "Broken Lift Shaft"), ("manifold", 7140, 8390, "Manifold Defense"),
    ("gallery", 8390, 9950, "Inspection Gallery"), ("press", 9950, 11280, "Press Hall"),
    ("seal", 11280, 12070, "Cooling Lock"), ("warden", 12070, WORLD_W, "Furnace"),
)
# Encounter room, bulkhead x, and ground-roster homes. Entry stays open for retreat.
ENCOUNTERS = (
    ("manifold", 8330, (("ashling", 7500), ("skitter", 7780), ("wick", 8140))),
    ("press", 11215, (("skitter", 10190), ("bulwark", 10575), ("herald", 11030))),
)
