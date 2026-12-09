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

from data import VIEW_W, VIEW_H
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
    report = {"driver": pg.display.get_driver(), "resolution": screen.get_size()}
    targets = ((400,'gate'),(2330,'foundry'),(3640,'spire'),(4980,'furnace'))
    for upper in (True, False):
        random.seed(15)
        game = Game(Mock(vol_music=.6, vol_sfx=.8), fonts)
        captured = set()
        render, flip = [], []
        route = 'upper' if upper else 'lower'

        def observe(g):
            start = perf_counter()
            g.render(screen)
            mid = perf_counter()
            pg.display.flip()
            end = perf_counter()
            render.append((mid-start)*1000)
            flip.append((end-start)*1000)
            pg.event.pump()
            for x,name in targets:
                if name not in captured and g.player.x >= x:
                    pg.image.save(screen, output/f'{route}-{name}.png')
                    captured.add(name)

        run_route(game, upper, observe)
        seen = duel(game, observe)
        assert game.state == 'victory' and len({phase for phase,_ in seen}) == 3, (route, game.state)
        assert len(captured) == 4, captured
        pg.image.save(screen, output/f'{route}-victory.png')
        report[route] = dict(cold_render_ms=round(render[0],3), frames=len(render),
                             render_ms=stats(render[1:]), render_flip_ms=stats(flip[1:]))

    game = Game(Mock(vol_music=.6, vol_sfx=.8), fonts)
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
