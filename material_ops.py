"""Dependency-free scalar fields on a periodic unit square.

Fields are callable (u, v) -> float. Integer grid sizes close the period;
composition preserves the period as long as displacement fields are periodic.
"""
import math
import random


def clamp(x):
    return max(0., min(1., x))


def mix(a, b, t):
    return a + (b - a) * t


def ease(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def value(seed, nx, ny):
    rng = random.Random(seed)
    grid = [[rng.random() for _ in range(nx)] for _ in range(ny)]

    def sample(u, v):
        x, y = (u % 1) * nx, (v % 1) * ny
        i, j = int(x), int(y)
        a, b = ease(x - i), ease(y - j)
        top, bottom = grid[j], grid[(j + 1) % ny]
        k = (i + 1) % nx
        return mix(mix(top[i], top[k], a), mix(bottom[i], bottom[k], a), b)
    return sample


def fbm(seed, nx, ny, octaves=3):
    layers = [(value(seed + i * 101, nx << i, ny << i), .48 ** i) for i in range(octaves)]
    norm = sum(weight for _, weight in layers)
    return lambda u, v: sum(f(u, v) * weight for f, weight in layers) / norm


def warp(field, xfield, yfield, amount):
    return lambda u, v: field(u + amount * (xfield(u, v) - .5),
                              v + amount * (yfield(u, v) - .5))


def voronoi(seed, nx, ny):
    """Periodic jittered cells; returns nearest distance and border proxy F2-F1."""
    rng = random.Random(seed)
    sites = [[(rng.uniform(.32, .68), rng.uniform(.32, .68)) for _ in range(nx)] for _ in range(ny)]

    def sample(u, v):
        x, y = (u % 1) * nx, (v % 1) * ny
        i, j = int(x), int(y)
        first = second = math.inf
        for cy in range(j - 1, j + 2):
            for cx in range(i - 1, i + 2):
                dx, dy = sites[cy % ny][cx % nx]
                d = (cx + dx - x) ** 2 + (cy + dy - y) ** 2
                if d < first:
                    first, second = d, first
                elif d < second:
                    second = d
        return math.sqrt(first), math.sqrt(second) - math.sqrt(first)
    return sample


def masonry(cols, rows):
    """Distance from staggered brick seams in local cell units (even rows)."""
    if rows % 2:
        raise ValueError('masonry requires an even row count')

    def sample(u, v):
        y = v % 1 * rows
        x = (u * cols + (int(y) % 2) * .5) % 1
        f = y % 1
        return min(x, 1 - x, f, 1 - f)
    return sample


def bar_distance(t, count):
    f = (t * count) % 1
    return min(f, 1 - f)


def ramp(colors, t):
    x = clamp(t) * (len(colors) - 1)
    i = min(len(colors) - 2, int(x))
    return tuple(mix(a, b, x - i) for a, b in zip(colors[i], colors[i + 1]))


def blend(a, b, mask):
    return tuple(mix(x, y, clamp(mask)) for x, y in zip(a, b))
