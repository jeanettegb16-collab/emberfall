"""Batch E review scene, exports, and fixed-workload profiling (Pygame only)."""
import argparse
import json
import math
from pathlib import Path
import random
import statistics
import time
from unittest.mock import Mock

import pygame as pg

from data import VIEW_W, VIEW_H
from enemies import Enemy
from foundry_lighting import Foundry, fill_tiles, response
from hud import Fonts
from main import Game


def fixture():
    random.seed(71)
    g = Game(Mock(), Fonts())
    g.new_game()
    g.cam.x, g.cam.y = Foundry.ORIGIN, 0
    g.player.x, g.player.y = 2155, 476.99
    g.player.on_ground = True
    g.player.weapon_idx = 2
    g.enemies = [e for e in g.enemies if e.kind in ('wick', 'bulwark') and e.x < 2500]
    wick = next(e for e in g.enemies if e.kind == 'wick')
    wick.state = 'telegraph'
    g.boss = None
    g.prompts = []
    return g


def render_at(g, scene, screen, t):
    # Historical study: compose its own background independently of production.
    scene.draw(screen, g.cam, t)
    g.level.draw_pickups(screen, g.cam, t)
    for actor in (*g.enemies, g.player):
        actor.draw(screen, g.cam, t, pixel=True)


def animation(output):
    """One sprite sheet plus self-contained HTML viewer. No video encoder dependency."""
    w, h, frames = 384, 194, 24
    sheet = pg.Surface((w*4,h*6)).convert()
    label = pg.font.Font(None,19)
    for i in range(frames):
        canvas=pg.Surface((w,h)).convert()
        canvas.fill((24,25,34))
        a=i*math.tau/frames
        for x,name,title in ((18,'fractured_stone','Fractured stone'),(203,'forged_steel','Forged steel')):
            rect=pg.Rect(x,33,160,128)
            p=(round(rect.centerx+70*math.cos(a)),round(rect.centery+52*math.sin(a)))
            lo=i//2; hi=(lo+1)%12
            fill_tiles(canvas,rect,response(name,19,lo))
            if i%2:
                overlay=pg.Surface(rect.size).convert()
                fill_tiles(overlay,overlay.get_rect(),response(name,19,hi))
                overlay.set_alpha(127); canvas.blit(overlay,rect)
            pg.draw.rect(canvas,(137,124,113),rect,1)
            canvas.blit(label.render(title,True,(226,213,195)),(x,11))
            pg.draw.circle(canvas,(255,210,138),p,4)
            pg.draw.circle(canvas,(252,164,83),p,8,1)
        canvas.blit(label.render('Same height, normal and roughness maps in every frame',True,(167,160,170)),(18,173))
        sheet.blit(canvas,((i%4)*w,(i//4)*h))
    pg.image.save(sheet,output/'moving-light.png')
    (output/'moving-light.html').write_text('''<!doctype html><meta charset="utf-8"><title>EMBERFALL: moving-light study</title>
<style>body{background:#171620;color:#e1d3c4;font:16px system-ui;margin:2em}canvas{width:min(768px,95vw);height:auto;border:1px solid #655b61}button{margin-left:1em}</style>
<h1>Foundry: moving-light study</h1><p>One light circles the same two material tiles. The dot marks the incident direction.</p>
<canvas width="384" height="194" aria-label="Animated stone and steel material samples"></canvas>
<p><label>Frame <input id="frame" type="range" min="0" max="23" value="0"></label><button>Pause / play</button></p>
<script>
const c=document.querySelector('canvas').getContext('2d'), slider=document.querySelector('input');
const sheet=new Image(); let i=0, run=!matchMedia('(prefers-reduced-motion: reduce)').matches;
function draw(){if(sheet.complete && sheet.naturalWidth)c.drawImage(sheet,(i%4)*384,Math.floor(i/4)*194,384,194,0,0,384,194);slider.value=i;}
sheet.onload=draw;sheet.src='moving-light.png';
slider.oninput=()=>{run=false;i=Number(slider.value);draw();};document.querySelector('button').onclick=()=>{run=!run;};
setInterval(()=>{if(run){i=(i+1)%24;draw();}},90);
</script>''',encoding='utf-8')


def bench(g, scene, target, stress=False, uncached=False, frames=120):
    scene.stage='atmosphere'; scene.stress=stress; scene.cached_static=not uncached
    original_enemies, original_shots = g.enemies, g.projectiles
    if stress:
        g.enemies=original_enemies+[Enemy(kind,x,y) for kind,x,y in (
            ('ashling',1800,640),('herald',2300,640),('wick',2470,477),('skitter',2510,640),
            ('bulwark',2620,640),('ashling',2890,640))]
        g.projectiles=[dict(x=1790+i*37,y=558-i%4*25,r=6,color=(176,240,179)) for i in range(22)]
        for i,e in enumerate(g.enemies):
            e.state='telegraph'; e.facing=1 if i%2 else -1
            if e.kind=='herald': e._herald_mode='dash'
    samples={}
    try:
        for i in range(frames+10):
            t=1+i*.027
            start=time.perf_counter();render_at(g,scene,target,t)
            elapsed=time.perf_counter()-start
            if i>=10:
                for key,v in {**scene.timing,'actors + HUD':max(0,elapsed-sum(scene.timing.values())), 'full render':elapsed}.items():
                    samples.setdefault(key,[]).append(v*1000)
    finally:
        g.enemies,g.projectiles=original_enemies,original_shots
        scene.cached_static=True;scene.stress=False
    return {key:{'p50_ms':round(statistics.median(values),3),
                 'p95_ms':round(statistics.quantiles(values,n=20)[18],3),
                 'max_ms':round(max(values),3)} for key,values in samples.items()}


def memory_mib():
    import sys
    if sys.platform != 'win32':
        return None
    import ctypes as ct
    from ctypes import wintypes as wt
    class Counters(ct.Structure):
        _fields_=[('cb',wt.DWORD),('faults',wt.DWORD)]+[(name,ct.c_size_t) for name in
            ('peak','working','peak_paged','paged','peak_nonpaged','nonpaged','pagefile','peak_pagefile')]
    process=ct.windll.kernel32.GetCurrentProcess
    process.restype=wt.HANDLE
    query=ct.windll.psapi.GetProcessMemoryInfo
    query.argtypes=(wt.HANDLE,ct.POINTER(Counters),wt.DWORD)
    stats=Counters(); stats.cb=ct.sizeof(stats)
    if query(process(),ct.byref(stats),stats.cb):
        return {'working':round(stats.working/2**20,1),'peak':round(stats.peak/2**20,1)}
    return None


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=Path('foundry-review'))
    parser.add_argument('--benchmark',action='store_true')
    parser.add_argument('--seconds',type=float,default=0,help='run window for this many seconds; 0 only exports')
    args=parser.parse_args()
    pg.display.init();pg.font.init()
    screen=pg.display.set_mode((VIEW_W,VIEW_H))
    pg.display.set_caption('EMBERFALL — Foundry review: 1–4 views, Esc quit')
    g=fixture()
    start=time.perf_counter();scene=Foundry(g.level);setup=time.perf_counter()-start
    args.output.mkdir(exist_ok=True,parents=True)
    review_time=1.72
    for i,stage in enumerate(scene.MODES,1):
        scene.stage=stage
        render_at(g,scene,screen,review_time)
        pg.image.save(screen,args.output/f'{i}-{stage}.png')
    animation(args.output)
    if args.benchmark:
        report={'driver':pg.display.get_driver(),'size':list(screen.get_size()),'cold_prepare_s':round(setup,3),'frames_per_case':120}
        for d,prototype in ((4,scene),(2,Foundry(g.level))):
            # Both copies must keep the same source draw method, not the fixture hook.
            prototype.original=scene.original
            report[f'1/{d} axes typical']=bench(g,prototype,screen)
            report[f'1/{d} axes stress']=bench(g,prototype,screen,stress=True)
        report['1/4 axes typical without static cache']=bench(g,scene,screen,uncached=True)
        scene.stage='original'
        original=[]
        for _ in range(130):
            start=time.perf_counter();render_at(g,scene,screen,review_time)
            original.append((time.perf_counter()-start)*1000)
        report['original fixed-camera render']={'p50_ms':round(statistics.median(original[10:]),3),
                                                'p95_ms':round(statistics.quantiles(original[10:],n=20)[18],3)}
        report['process_MiB']=memory_mib()
        report['review_asset_bytes']=sum(p.stat().st_size for p in args.output.glob('*.png'))
        encoded=json.dumps(report,indent=2)
        print(encoded)
        (args.output/'profile.json').write_text(encoded+'\n',encoding='utf-8')
    if args.seconds:
        start=time.perf_counter(); clock=pg.time.Clock(); running=True
        scene.stage='atmosphere'
        stamps=[]
        while running and (args.seconds<0 or time.perf_counter()-start<args.seconds):
            for ev in pg.event.get():
                if ev.type==pg.QUIT or (ev.type==pg.KEYDOWN and ev.key==pg.K_ESCAPE): running=False
                if ev.type==pg.KEYDOWN and pg.K_1<=ev.key<=pg.K_4: scene.stage=scene.MODES[ev.key-pg.K_1]
            render_at(g,scene,screen,review_time+time.perf_counter()-start)
            pg.display.flip();clock.tick(60)
            stamps.append(time.perf_counter())
        if len(stamps)>20:
            intervals=[(b-a)*1000 for a,b in zip(stamps,stamps[1:])]
            print(f'Preview (capped, including flip): {statistics.median(intervals):.2f} ms p50, '
                  f'{statistics.quantiles(intervals,n=20)[18]:.2f} ms p95, {len(intervals)} samples')
    pg.quit()


if __name__=='__main__':
    main()
