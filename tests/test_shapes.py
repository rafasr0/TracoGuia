"""Perfis do corpo e caimento em 3D. Execute python -B tests/test_shapes.py."""

from itertools import product
from math import dist, isfinite
import unittest

if __package__:
    from .test_rig3d import body3d, rig3d
else:
    from test_rig3d import body3d, rig3d
from _geometry import clothes3d


def meshes(pieces):
    return {piece["name"]: piece["rings"] for piece in pieces}


def width(row):
    # Medida no espaço do modelo, independente do giro da pose.
    return dist(row[0], row[8])


def depth(row):
    return dist(row[4], row[12])


class ShapeTests(unittest.TestCase):
    def test_default_preserves_neutral_model(self):
        pose = rig3d.preset()
        self.assertEqual(body3d.build(pose), body3d.build(pose, shape=(0, 0, 0)))
        self.assertEqual(clothes3d.build(pose, 3, 2),
                         clothes3d.build(pose, 3, 2, shape=(0, 0, 0)))

    def test_proportions_and_independent_controls(self):
        pose = rig3d.preset()
        ratios = []
        for base in range(3):
            normal = meshes(body3d.build(pose, shape=(base, 0, 0)))
            torso = normal["torso"]
            ratios.append(width(torso[2]) / width(torso[7]))
            with self.subTest(base=base):
                lean, full = (meshes(body3d.build(pose, shape=(base, f, 0)))
                              for f in (-100, 100))
                self.assertLess(width(lean["torso"][5]), width(torso[5]))
                self.assertGreater(width(full["torso"][5]), width(torso[5]))
                low, high = (meshes(body3d.build(pose, shape=(base, 0, m)))
                             for m in (-100, 100))
                for key in ("l_upper_arm", "r_thigh"):
                    size = max(map(width, normal[key]))
                    self.assertLess(max(map(width, low[key])), size)
                    self.assertGreater(max(map(width, high[key])), size)
                small, large = (meshes(clothes3d.build(pose, 3, 2, shape=(base, n, n)))
                                for n in (-100, 100))
                for key in ("shirt", "pants", "l_sleeve", "r_leg"):
                    self.assertLess(max(map(width, small[key])), max(map(width, large[key])), key)
        self.assertGreater(ratios[1], ratios[2])
        self.assertEqual(len(set(ratios)), 3)

    def test_extremes_in_every_pose(self):
        for index, name in enumerate(rig3d.PRESETS):
            pose = rig3d.preset(index)
            neutral = meshes(body3d.build(pose))
            for shape in product(range(3), (-100, 100), (-100, 100)):
                with self.subTest(pose=name, shape=shape):
                    body = meshes(body3d.build(pose, shape=shape))
                    clothes = meshes(clothes3d.build(pose, 3, 2, shape=shape))
                    for part in ("l_hand", "r_hand", "l_foot", "r_foot"):
                        self.assertEqual(body[part], neutral[part], part)
                    for part, rows in {**body, **clothes}.items():
                        self.assertTrue(rows, part)
                        for row in rows:
                            self.assertTrue(all(isfinite(c) for v in row for c in v), part)
                            self.assertGreater(min(width(row), depth(row)), 0, part)
                    # Manga longa e calça. Tórax, cintura e quadril têm folga nos dois eixos.
                    for part, layer, section in (("shirt", 3, 3), ("shirt", 5, 5),
                                                 ("pants", 2, 7)):
                        for measure in (width, depth):
                            self.assertGreater(measure(clothes[part][layer]),
                                               measure(body["torso"][section]), part)
                    for fabric, limb in (("r_sleeve", "r_upper_arm"), ("l_leg", "l_thigh")):
                        self.assertGreater(max(map(width, clothes[fabric])),
                                           max(map(width, body[limb])), fabric)
            self.assertEqual(pose, rig3d.preset(index))


if __name__ == "__main__":
    unittest.main()
