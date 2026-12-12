"""Render normal-input routes and Warden, then time a native-display stress pass.

Run with `python -B verify_runtime.py --output <directory>`; no user save or
real audio is accessed. Set SDL_VIDEODRIVER=dummy for headless smoke runs.
"""
import argparse
import json
import os
from pathlib import Path
import random
import statistics
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import Mock, patch

import pygame as pg

from data import AREAS, VIEW_W, VIEW_H
from enemies import Enemy
from hud import Fonts
from main import Game
import savegame


def stats(samples):
    vals = sorted(samples)
    return dict(p50=round(statistics.median(vals), 3),
                p95=round(vals[int(.95*(len(vals)-1))], 3), max=round(vals[-1], 3))


def benchmark(output):
    # Reuse the same normal-input drivers and save contract as the regressions.
    os.environ.setdefault('SDL_VIDEODRIVER', 'windows' if os.name == 'nt' else pg.display.get_driver())
    sys.path.insert(0, str(Path(__file__).resolve().parent / 'tests'))
    from test_level_progression import run_route, step
    from test_warden import duel

    screen = pg.display.get_surface()
    fonts = Fonts()
    report = {"driver": pg.display.get_driver(), "resolution": screen.get_size(),
              "renderer": 'pixel',
              "lighting": os.environ.get('EMBERFALL_LIGHTING', 'atmospheric'),
              "crt": os.environ.get('EMBERFALL_CRT', 'subtle')}
    targets = ((400,'gate'), (2330,'foundry'), (3640,'spire'), (5070,'pumps'), (6460,'lift'),
               (7650,'manifold'), (8810,'gallery'), (10700,'press'), (11960,'furnace'))
    comparisons = (('original', 'off', '01-original'), ('directional', 'off', '02-directional'),
                   ('atmospheric', 'off', '03-atmosphere'), ('atmospheric', 'subtle', '04-crt'))
    transition_frames = {x: [] for x, _ in AREAS[1:]}
    for upper in (True, False):
        random.seed(15)
        game = Game(Mock(vol_music=.6, vol_sfx=.8), fonts)
        captured = set()
        render, flip = [], []
        route = 'upper' if upper else 'lower'
        warm_start = perf_counter()
        game.prepare_pixel()
        prep_ms = (perf_counter()-warm_start)*1000

        def shot(g, name):
            if route == 'lower' and name not in ('foundry', 'warden', 'clash'):
                pg.image.save(screen, output/f'{route}-{name}.png')
                return
            for light, crt, suffix in comparisons:
                g.render(screen, lighting=light, crt=crt, scene_time=g.time)
                pg.image.save(screen, output/f'{route}-{name}-{suffix}.png')

        def observe(g):
            start = perf_counter()
            g.render(screen)
            mid = perf_counter()
            pg.display.flip()
            end = perf_counter()
            render.append((mid-start)*1000)
            flip.append((end-start)*1000)
            pg.event.pump()
            if upper and len(render) % 4 == 0:
                center = g.cam.x + VIEW_W / 2
                for x, frames in transition_frames.items():
                    if abs(center - x) <= 215 and len(frames) < 150:
                        frames.append(pg.transform.scale(screen, (480,270)))
            for x,name in targets:
                if name not in captured and g.player.x >= x:
                    shot(g, name)
                    captured.add(name)
            b = g.boss
            if upper and g.boss_active and b.state in ('telegraph', 'recover'):
                name = f'warden-{b.state}'
                if name not in captured:
                    g.render(screen, scene_time=g.time)
                    pg.image.save(screen, output/f'{name}.png')
                    captured.add(name)
            if 'warden' not in captured and g.boss_active and b.state == 'attack' and g.projectiles:
                shot(g, 'warden')
                captured.add('warden')
            if 'clash' not in captured and route == 'lower' and g.fx.impacts and g.player.x < 2500:
                shot(g, 'clash')
                captured.add('clash')

        run_route(game, upper, observe)
        checkpoint = savegame.load()
        assert checkpoint and checkpoint['checkpoint_id'] == 'furnace'
        approach = dict(seconds=round(game.time,2), hp=game.player.hp, sparks=game.player.sparks,
                        relics=sorted(game.relics), rewards=sorted(game.claimed_rewards))
        seen = duel(game, observe)
        assert game.state == 'victory' and len({phase for phase,_ in seen}) == 3, (route, game.state)
        expected_captures = {name for _, name in targets} | {'warden'}
        if not upper:
            expected_captures.add('clash')
        assert expected_captures <= captured, captured
        assert savegame.load()['boss_dead']
        game.render(screen, scene_time=game.time)
        pg.image.save(screen, output/f'{route}-victory.png')
        report[route] = dict(title_prep_ms=round(prep_ms,3), first_play_render_ms=round(render[0],3),
                             frames=len(render), approach=approach,
                             victory=dict(seconds=round(game.time,2), hp=game.player.hp,
                                          sparks=game.player.sparks, damage=game.damage_dealt),
                             render_ms=stats(render[1:]), render_flip_ms=stats(flip[1:]))

    # Timed traversal frames and color/grayscale plates from the same playthrough.
    cards = pg.Surface((640*2, 360*4)).convert()
    for row, name in enumerate(('gate', 'foundry', 'spire', 'warden')):
        shot = pg.image.load(output/f'upper-{name}-04-crt.png').convert()
        color = pg.transform.scale(shot, (640,360))
        cards.blit(color, (0,row*360))
        cards.blit(pg.transform.grayscale(color), (640,row*360))
    pg.image.save(cards, output/'environment-color-grayscale.png')
    links = ['<!doctype html><meta charset="utf-8"><title>EMBERFALL transition playback</title>',
             '<style>body{background:#161419;color:#fedcad;font:18px sans-serif}canvas{width:960px;max-width:100%;image-rendering:pixelated;display:block}</style>']
    for x, frames in transition_frames.items():
        assert len(frames) >= 10, (x, len(frames))
        pages = []
        for i, frame in enumerate(frames):
            name = f'transition-{x}-{i:03}.png'
            pg.image.save(frame, output/name)
            pages.append(name)
        links.append(f'<p>Transition {x} ({len(frames)} frames at 15 Hz)</p><canvas id="c{x}" width="480" height="270"></canvas>')
        links.append(f'<script>{{const ctx=document.querySelector("#c{x}").getContext("2d");'
                     f'const imgs={json.dumps(pages)}.map(src=>{{const i=new Image();i.src=src;return i;}});'
                     'let n=0;setInterval(()=>{const i=imgs[n++%imgs.length];if(i.complete)ctx.drawImage(i,0,0)},1000/15);}</script>')
    (output/'transitions.html').write_text('\n'.join(links), encoding='utf-8')
    report['transition_frames_15hz'] = {x:len(frames) for x,frames in transition_frames.items()}

    game = Game(Mock(vol_music=.6, vol_sfx=.8), fonts)
    game.prepare_pixel()
    game.new_game()
    game.player.x = 2210
    game.cam.x = 1660
    for i in range(8):
        game.enemies.append(Enemy(('wick','bulwark')[i%2], 1740+i*110, 477 if i%2==0 else 640))
    report['capped'] = {}
    for workload in ('typical','stress'):
        if workload == 'typical':
            game.enemies, extra_enemies = game.enemies[:-8], game.enemies
        else:
            game.enemies = extra_enemies
        clock = pg.time.Clock()
        render_times, work_times, intervals = [], [], []
        last = perf_counter()
        for frame in range(150):
            clock.tick(60)
            start = perf_counter()
            pg.event.pump()
            step(game,set())
            # Render-only overlay on top of actual gameplay simulation.
            existing = game.projectiles
            if workload == 'stress':
                game.fx.burst(game.cam.x+600,490,(226,140,72),n=6,life=.5)
                game.projectiles = existing + [dict(x=game.cam.x+40+i*53,y=470+i%5*18,r=6,
                                                     color=(255,154,78)) for i in range(22)]
            mid = perf_counter()
            game.render(screen)
            drawn = perf_counter()
            pg.display.flip()
            end = perf_counter()
            game.projectiles = existing
            if frame >= 30:
                render_times.append((drawn-mid)*1000)
                work_times.append((end-start)*1000)
                intervals.append((end-last)*1000)
            last = end
        report['capped'][workload] = dict(render_ms=stats(render_times), full_work_ms=stats(work_times),
                                           frame_interval_ms=stats(intervals))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    output = parser.parse_args().output
    output.mkdir(parents=True, exist_ok=True)
    pg.display.init()
    pg.font.init()
    try:
        pg.display.set_mode((VIEW_W,VIEW_H))
        with TemporaryDirectory(prefix='emberfall-runtime-') as temp:
            with patch.object(savegame, 'SAVE_PATH', Path(temp)/'save.json'):
                report = benchmark(output)
        text = json.dumps(report, indent=2)
        (output/'profile.json').write_text(text+'\n', encoding='utf-8')
        print(text)
    finally:
        pg.quit()


if __name__ == '__main__':
    main()
