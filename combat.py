"""Combat resolution: player hitboxes vs enemies, enemy attacks vs the
player. All damage math (armor, upgrades, execute bonus) lives here.
"""
import pygame


def player_hitbox(p):
    d = p.atk["data"]
    bw, bh = d["box"]
    cx = p.x + p.facing * (16 + bw / 2)
    cy = p.y - 30 if not d.get("spin") else p.y - 34
    return pygame.Rect(int(cx - bw / 2), int(cy - bh / 2), bw, bh)


def resolve_player_hits(p, game):
    """Called every active frame of the player's current swing."""
    hb = player_hitbox(p)
    targets = list(game.enemies)
    if game.boss is not None and game.boss_active and game.boss.state != "dying":
        targets.append(game.boss)
    for e in targets:
        if e.uid in p.atk["hitset"] or e.state == "dying" or getattr(e, "invuln_t", 0) > 0 or not getattr(e, "damage_window", 1):
            continue
        if hb.colliderect(e.rect()):
            p.atk["hitset"].add(e.uid)
            _apply_hit(p, e, game)


def _apply_hit(p, e, game):
    if e.state == "dying" or getattr(e, "invuln_t", 0) > 0 or not getattr(e, "damage_window", 1):
        return
    d = p.atk["data"]
    wkey = p.atk["weapon"]
    armor = e.def_.get("armor", 0.0)
    mult = p.dmg_mult()
    if armor and wkey != "hammer":          # hammer breaks armor
        mult *= (1 - armor)
    window = getattr(e, "damage_window", 1)
    dmg = max(1, int(e.base_dmg * d["dmg"] * mult * window))
    executed = False
    if wkey == "blade" and d.get("finisher") and e.on_ground and not e.def_.get("elite") and e.kind != "boss":
        dmg = int(dmg * 1.6)
        executed = True
        p.invuln = max(p.invuln, .35)       # execute i-frames
    e.hp -= dmg
    game.damage_dealt += dmg
    facing = 1 if e.x >= p.x else -1
    if e.kind != "boss":
        e.vx = facing * d["kb"][0]
        if d["kb"][1] < 0:
            e.vy = min(e.vy, d["kb"][1])
        stunned = d["stun"]
        if wkey == "hammer" and armor:          # armor break stagger
            stunned += .5
        e.hitstun = max(e.hitstun, stunned)
        if e.state not in ("dying",):
            e.state = "hitstun"
            e.t = 0
    hx, hy = p.x + facing * 30, e.y - e.hh * .6
    game.fx.sparks(hx, hy, e.def_["color"])
    if p.atk.get("phase") == "active":
        from game_sprites import knight_pose

        p.hit_pose = knight_pose(p, game.time)
        p.hit_pose_t = .025 if window < 1 else .055 if (wkey == "hammer" or executed) else .038
    game.fx.impact(hx, hy, (204, 167, 118) if window < 1 else (255, 213, 143), wkey == "hammer" or executed)
    hit_color = (255, 235, 160) if window > 1 or executed else (154, 151, 163) if window < 1 else (255, 255, 255)
    game.fx.damage_number(e.x, e.y - e.hh - 8, dmg, hit_color, executed)
    game.fx.shake(3 + d["dmg"] * .25, .15)
    game.audio.sfx("guard_hit" if window < 1 or (armor and wkey != "hammer") else "heavy_hit" if dmg >= 15 else "hit")
    p.combo += 1
    p.combo_t = 2.0
    if e.hp <= 0:
        _kill(e, game)


def _kill(e, game):
    e.state = "dying"
    e.death_t = .8
    drop = e.def_.get("drop", 5)
    reward = getattr(e, "encounter_reward", None)
    label = f"+{drop}"
    if reward and reward[0] not in game.claimed_rewards:
        game.claimed_rewards.add(reward[0])
        drop += reward[1]
        label = f"Cache +{reward[1]}  /  +{drop} total"
    game.player.sparks += drop
    game.sparks_earned += drop
    game.fx.burst(e.x, e.y - e.hh // 2, e.def_["color"], 16, 300, 4, .5)
    game.fx.damage_number(e.x, e.y - e.hh - 24, label, (255, 200, 90))
    game.audio.sfx("boom")


def enemy_hit_player(game, e, dmg, box=None, incoming=None):
    """Return whether this hit was accepted (overlap and no invulnerability)."""
    p = game.player
    if game.state not in ("play",) or p.invuln > 0 or p.hp <= 0:
        return False
    target = box if box is not None else e.rect()
    if not target.colliderect(p.hurtbox()):
        return False
    front = (e.x - p.x if incoming is None else incoming) * p.facing > 0
    guard_cost = max(8, dmg * .85)
    if p.guarding and p.on_ground and front and p.stamina >= guard_cost:
        p.stamina -= guard_cost
        p.invuln = .26
        game.fx.sparks(p.x + p.facing * 18, p.y - 30, (255, 196, 101), 8)
        game.audio.sfx("guard_hit")
        return True
    p.guarding = False
    mult = (1 - .12 * game.upgrades.get("guard", 0))
    if "ward" in game.relics:
        mult *= .85
    dmg = max(1, int(dmg * mult))
    p.hp -= dmg
    p.invuln = .9
    p.hurt_t = .25
    p.hit_flash = .15
    p.vx = (1 if p.x >= e.x else -1) * 260
    p.vy = min(p.vy, -220)
    game.fx.damage_number(p.x, p.y - p.hh - 10, dmg, (255, 90, 70), True)
    game.fx.sparks(p.x, p.y - 30, (255, 80, 60), 10)
    game.fx.shake(6, .2)
    game.fx.impact(p.x, p.y - 30, (247, 99, 75), False)
    game.audio.sfx("hurt")
    if p.hp <= 0:
        p.hp = 0
        game.state = "dying"
        game.die_t = 1.5
        game.audio.sfx("death")
    return True
