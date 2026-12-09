import unittest

from material_ops import fbm, masonry, value, voronoi, warp
from material_recipes import NAMES, recipe
from materials import generate


class MaterialTests(unittest.TestCase):
    def test_operators_and_recipes_repeat_every_unit(self):
        fields = [value(7, 3, 5), fbm(4, 3, 2), voronoi(8, 5, 4), masonry(3, 4),
                  warp(value(4, 3, 3), value(5, 2, 2), value(6, 4, 4), .3)]
        fields.extend(recipe(n, 71) for n in NAMES)

        def flatten(x):
            if isinstance(x, tuple):
                for value_ in x:
                    yield from flatten(value_)
            else:
                yield x

        for field in fields:
            for x, y in ((0, 0), (.91, .17), (.9997, .998), (.23, .87)):
                a = tuple(flatten(field(x, y)))
                for u, v in ((x + 1, y), (x, y - 1)):
                    for first, second in zip(a, flatten(field(u, v))):
                        self.assertAlmostEqual(first, second, places=9)

    def test_compiler_determinism_cache_and_maps(self):
        generate.cache_clear()
        for name in NAMES:
            with self.subTest(name=name):
                a = generate(name, 19, 16)
                self.assertEqual(a.payload_bytes, 11 * 16 * 16)
                self.assertIs(a, generate(name, 19, 16))
                self.assertNotEqual(a.albedo, generate(name, 71, 16).albedo)
                self.assertEqual(a, generate.__wrapped__(name, 19, 16))
                self.assertGreater(len(set(a.albedo)), 12)
                self.assertTrue(all(n >= 128 for n in a.normal[2::3]))
                self.assertEqual(any(a.emissive), name in ('glowing_fractures', 'molten_metal'))

    def test_bad_input_fails_early(self):
        with self.assertRaises(ValueError):
            generate('made_up', 42)
        with self.assertRaises(ValueError):
            generate('obsidian', 42, 0)


if __name__ == '__main__':
    unittest.main()
