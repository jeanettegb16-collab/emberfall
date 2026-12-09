"""EMBERFALL - data-driven definitions.

All gameplay tuning lives here: weapons/attacks, enemy archetypes,
upgrades, relics and the hand-built level layout. Changing numbers in this
file changes the game without touching engine code.
"""

VIEW_W, VIEW_H = 1280, 720
GRAVITY = 2300.0
WORLD_W, WORLD_H = 9600, 720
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
}
WEAPON_ORDER = ["blade", "hammer", "lance"]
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
# Solid geometry (x, y, w, h)
SOLIDS = [
    (0, 640, 1200, 80),      # Area A: Ashen Gate
    (1400, 640, 2200, 80),   # Area B: Foundry Ruins
    (3900, 640, 2500, 80),   # Area C: Ember Spire approach
    (6700, 640, 1700, 80),   # Area D: boss arena
    (2380, 560, 160, 80),
    (2900, 470, 180, 170),
    (5150, 520, 200, 120),
    (6660, 300, 40, 340),    # arena left wall
    (8400, 300, 40, 420),    # arena right wall
]
# One-way platforms (jump up through, land on top)
ONEWAYS = [
    (1230, 570, 140, 16),
    (1700, 540, 180, 16), (1980, 470, 180, 16),
    (3640, 580, 110, 16), (3780, 520, 110, 16),
    (4300, 540, 200, 16), (4560, 460, 200, 16),
    (6440, 580, 110, 16), (6580, 520, 110, 16),
]
# Spike patches (x, y, w, h) - point up from the floor
SPIKES = [(3300, 624, 120, 16), (4700, 624, 200, 16)]
# Lava pools at the bottom of pits
LAVA = [(1200, 690, 200, 30), (3600, 690, 300, 30), (6400, 690, 300, 30)]

# Checkpoint braziers
CHECKPOINTS = [dict(x=300, y=GROUND_Y), dict(x=2000, y=GROUND_Y), dict(x=3400, y=GROUND_Y),
               dict(x=4200, y=GROUND_Y), dict(x=6000, y=GROUND_Y), dict(x=6900, y=GROUND_Y)]

# Enemy spawners: (kind, x). y defaults to ground.
SPAWNERS = [
    ("ashling", 750), ("ashling", 1000),
    ("skitter", 1800), ("ashling", 2300), ("skitter", 2600), ("wick", 3100), ("ashling", 3350),
    ("bulwark", 4400), ("wick", 4800), ("skitter", 5000), ("ashling", 5400),
    ("herald", 6150), ("skitter", 6300),
]

# Pickups: coins (id, x, y, value), heals, relics
COINS = [
    ("c1", 620, 600, 5), ("c2", 680, 590, 5), ("c3", 740, 600, 5),
    ("c4", 1270, 530, 5), ("c5", 1330, 530, 10),
    ("c6", 1760, 500, 5), ("c7", 2040, 430, 10), ("c8", 2500, 600, 5),
    ("c9", 2950, 430, 15), ("c10", 3150, 600, 5), ("c11", 3700, 540, 5), ("c12", 3830, 480, 10),
    ("c13", 4360, 500, 5), ("c14", 4620, 420, 10), ("c15", 5250, 480, 15),
    ("c16", 5600, 600, 5), ("c17", 5900, 600, 5), ("c18", 6500, 540, 5), ("c19", 6630, 480, 10),
    ("c20", 7200, 600, 10), ("c21", 7800, 600, 10),
]
HEALS = [("h1", 2050, 430), ("h2", 4630, 420), ("h3", 6100, 600)]
RELIC_PICKUPS = [("rw", "swift", 2980, 430), ("rh", "heart", 5250, 470), ("rwa", "ward", 3250, 600)]

BOSS_X = 7500
