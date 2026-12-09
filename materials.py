"""Compile periodic recipes into compact maps; use outside the frame loop."""
from dataclasses import dataclass
from functools import lru_cache
import math

from material_ops import clamp
from material_recipes import recipe


def byte(unit):
    return round(clamp(unit) * 255)


@dataclass(frozen=True)
class Tile:
    size: int
    albedo: bytes
    height: bytes
    normal: bytes
    roughness: bytes
    emissive: bytes

    @property
    def payload_bytes(self):
        return sum(map(len, (self.albedo, self.height, self.normal, self.roughness, self.emissive)))

    def surface(self, channel='albedo'):
        """Create an owned Pygame surface once; retain it in the caller's asset cache."""
        import pygame
        raw = getattr(self, channel)
        fmt = 'RGB'
        if channel in ('height', 'roughness'):
            raw = bytes(v for scalar in raw for v in (scalar, scalar, scalar))
        return pygame.image.frombytes(raw, (self.size, self.size), fmt)

    def shaded_surface(self):
        """Fixed directional light for material inspection; not the game compositor."""
        import pygame
        rgb = bytearray(len(self.albedo))
        for i in range(0, len(rgb), 3):
            nx, ny, nz = (self.normal[i + j] / 127.5 - 1 for j in range(3))
            light = max(0., -.38 * nx - .42 * ny + .82 * nz)
            specular = max(0., -.21 * nx - .23 * ny + .95 * nz) ** 19
            gloss = (1 - self.roughness[i // 3] / 255) * specular * 42
            for j in range(3):
                base = self.albedo[i + j] * (.63 + light * .55) + gloss
                rgb[i + j] = min(255, round(base + self.emissive[i + j] * .27))
        return pygame.image.frombytes(bytes(rgb), (self.size, self.size), 'RGB')


@lru_cache(maxsize=32)
def generate(name, seed, size=96):
    if not isinstance(size, int) or not 8 <= size <= 256:
        raise ValueError('tile size must be an integer between 8 and 256')
    sample = recipe(name, seed)
    color, height, rough, emission = bytearray(), [], bytearray(), bytearray()
    for y in range(size):
        for x in range(size):
            albedo, h, r, e = sample((x + .5) / size, (y + .5) / size)
            color.extend(round(c) for c in albedo)
            height.append(clamp(h))
            rough.append(byte(r))
            emission.extend(round(c) for c in e)
    normal = bytearray()
    for y in range(size):
        for x in range(size):
            dx = height[y * size + (x + 1) % size] - height[y * size + (x - 1) % size]
            dy = height[((y + 1) % size) * size + x] - height[((y - 1) % size) * size + x]
            nx, ny = -dx * size / 23, -dy * size / 23
            length = math.sqrt(1 + nx * nx + ny * ny)
            normal.extend(byte((a / length + 1) * .5) for a in (nx, ny, 1))
    return Tile(size, bytes(color), bytes(map(byte, height)), bytes(normal), bytes(rough), bytes(emission))
