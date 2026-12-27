"""Perfis do corpo e caimento em 3D. Execute python -B tests/test_shapes.py."""

from itertools import product
from math import dist, isfinite
import unittest

if __package__:
    from .test_rig3d import body3d, rig3d
else:
    from test_rig3d import body3d, rig3d
from _geometry import clothes3d, proportions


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


class ProportionTests(unittest.TestCase):
    def test_explicit_100_keeps_shaped_model_and_clothes(self):
        pose = rig3d.preset(2)
        shape = (2, 40, 75)
        unchanged = tuple((key, 100) for key in (
            "head", "waist", "chest", "arm_width", "leg_width", "hand", "foot"))
        for build, args in ((body3d.build, (pose,)), (clothes3d.build, (pose, 3, 2))):
            with self.subTest(module=build.__module__):
                self.assertEqual(build(*args, shape=shape),
                                 build(*args, shape=shape, proportions=unchanged))

    def test_head_size_and_torso_widths(self):
        pose = rig3d.preset()
        original = meshes(body3d.build(pose))
        for percent in (60, 180):
            body = meshes(body3d.build(pose, proportions=(("head", percent),)))
            self.assertEqual(body["torso"], original["torso"])
            for before, after in zip(original["head"], body["head"]):
                self.assertAlmostEqual(width(after), width(before) * percent / 100)
                self.assertAlmostEqual(dist(after[0], pose["head"]),
                                       dist(before[0], pose["head"]) * percent / 100)
        for key, section, limits in (("waist", 5, (60, 150)), ("chest", 3, (65, 145))):
            for percent in limits:
                with self.subTest(key=key, percent=percent):
                    body = meshes(body3d.build(pose, proportions=((key, percent),)))
                    self.assertAlmostEqual(width(body["torso"][section]),
                                           width(original["torso"][section]) * percent / 100)

    def test_limb_widths_and_contact(self):
        pose, _ = rig3d.on_table(rig3d.preset(), ("l_", "r_"))
        neutral = meshes(body3d.build(pose))
        for key, parts in (("arm_width", ("l_upper_arm", "r_forearm")),
                           ("leg_width", ("r_thigh", "l_shin")),
                           ("hand", ("l_hand", "r_hand")), ("foot", ("l_foot", "r_foot"))):
            with self.subTest(key=key):
                small, large = (meshes(body3d.build(proportions.resize(pose, {}, {key: size}),
                                                    proportions=((key, size),))) for size in (65, 145))
                for part in parts:
                    self.assertLess(max(map(width, small[part])), max(map(width, neutral[part])))
                    self.assertGreater(max(map(width, large[part])), max(map(width, neutral[part])))
                for part in ("l_hand", "r_hand", "l_foot", "r_foot"):
                    contact = max(y for row in neutral[part] for _, y, _ in row)
                    for body in (small, large):
                        self.assertAlmostEqual(max(y for row in body[part] for _, y, _ in row),
                                               contact, msg=part)

    def test_clothes_follow_combined_adjustments(self):
        pose = rig3d.preset(3)
        for shape in ((1, -60, -80), (2, 70, 85)):
            with self.subTest(shape=shape):
                outfits = []
                standard = meshes(body3d.build(pose, shape=shape))
                for size in (65, 145):
                    changes = tuple((k, size) for k in ("arm_width", "leg_width", "waist", "chest"))
                    body = meshes(body3d.build(pose, shape=shape, proportions=changes))
                    clothes = meshes(clothes3d.build(pose, 3, 2, shape=shape, proportions=changes))
                    for garment, limb in (("l_sleeve", "l_upper_arm"), ("r_leg", "r_thigh")):
                        self.assertGreater(max(map(width, clothes[garment])),
                                           max(map(width, body[limb])), garment)
                    for section in (3, 5):
                        self.assertAlmostEqual(width(body["torso"][section]),
                                               width(standard["torso"][section]) * size / 100)
                        self.assertGreater(width(clothes["shirt"][section]),
                                           width(body["torso"][section]))
                    outfits.append(clothes)
                small, large = outfits
                for garment in ("l_sleeve", "r_leg"):
                    self.assertLess(max(map(width, small[garment])), max(map(width, large[garment])))
                for garment, section in (("shirt", 3), ("shirt", 5), ("pants", 0)):
                    self.assertLess(width(small[garment][section]), width(large[garment][section]))


if __name__ == "__main__":
    unittest.main()
