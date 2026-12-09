"""Render a 2x2 tile-repetition contact sheet; optionally inspect in a window."""
import argparse
import os
from pathlib import Path
import time

from material_recipes import NAMES
from materials import generate

SEEDS = (19, 71)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('material-contact.png'))
    parser.add_argument('--size', type=int, default=80, choices=range(8, 257), metavar='8–256')
    parser.add_argument('--window', action='store_true')
    parser.add_argument('--seconds', type=float, default=0, help='auto-close the preview after this many seconds')
    args = parser.parse_args()
    if not args.window:
        os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
    import pygame
    pygame.display.init()
    pygame.font.init()
    start = time.perf_counter()
    tiles = [(name, [generate(name, seed, args.size) for seed in SEEDS]) for name in NAMES]
    generated = time.perf_counter() - start
    maps = sum(t.payload_bytes for _, pair in tiles for t in pair)
    # Each material card contains both seeds, each tiled four times without borders.
    stamp = min(args.size, 80)
    card_w, card_h = stamp * 4 + 32, stamp * 2 + 62
    sheet = pygame.Surface((3 * card_w + 18, 4 * card_h + 72))
    sheet.fill((20, 20, 27))
    title, text = pygame.font.Font(None, 34), pygame.font.Font(None, 23)
    sheet.blit(title.render('EMBERFALL  /  MATERIAL STUDIES', True, (232, 218, 197)), (20, 14))
    sheet.blit(text.render('Directional preview | Each seed repeats 2 x 2', True, (174, 163, 169)), (22, 47))
    for i, (name, pair) in enumerate(tiles):
        x, y = 16 + i % 3 * card_w, 74 + i // 3 * card_h
        sheet.blit(text.render(name.replace('_', ' ').title(), True, (232, 218, 197)), (x, y))
        for j, tile in enumerate(pair):
            surface = pygame.transform.smoothscale(tile.shaded_surface(), (stamp, stamp))
            left = x + j * (stamp * 2 + 10)
            for ty in range(2):
                for tx in range(2):
                    sheet.blit(surface, (left + tx * stamp, y + 24 + ty * stamp))
            sheet.blit(text.render(str(SEEDS[j]), True, (174, 163, 169)), (left, y + 31 + stamp * 2))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(sheet, args.output)
    print(f'{len(tiles) * len(SEEDS)} tiles at {args.size}px: {generated:.3f}s generation; '
          f'{maps:,} bytes map payload; {sheet.get_pitch() * sheet.get_height():,} bytes sheet surface; '
          f'{args.output.stat().st_size:,} bytes PNG ({pygame.display.get_driver()})')
    if args.window:
        pygame.display.set_caption('EMBERFALL / Material studies')
        screen = pygame.display.set_mode((min(sheet.get_width(), 1100), min(sheet.get_height(), 780)), pygame.RESIZABLE)
        clock = pygame.time.Clock()
        opened = time.perf_counter()
        running, dirty = True, True
        while running and (args.seconds <= 0 or time.perf_counter() - opened < args.seconds):
            for event in pygame.event.get():
                if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                    running = False
                if event.type in (pygame.VIDEORESIZE, pygame.WINDOWEXPOSED):
                    dirty = True
            if dirty:
                w, h = screen.get_size()
                scale = min(w / sheet.get_width(), h / sheet.get_height())
                size = max(1, int(sheet.get_width() * scale)), max(1, int(sheet.get_height() * scale))
                screen.fill((15, 15, 19))
                screen.blit(pygame.transform.smoothscale(sheet, size), ((w - size[0]) // 2, (h - size[1]) // 2))
                pygame.display.flip()
                dirty = False
            clock.tick(30)
    pygame.quit()


if __name__ == '__main__':
    main()
