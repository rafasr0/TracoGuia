"""O pé deve respeitar a canela, sem bloquear a descida da bacia."""
from math import dist
import unittest

if __package__:
    from .test_anatomy import BONDS, actor
else:
    from test_anatomy import BONDS, actor
from _geometry import anatomy, body3d as v, collision, grounding, i18n, posture, proportions, rig3d


class KneelingTests(unittest.TestCase):
    def same_lengths(self, a, b):
        self.assertTrue(rig3d.valid(b))
        for start, end in BONDS:
            self.assertAlmostEqual(dist(a[start], a[end]), dist(b[start], b[end]), delta=1.e-5)

    def test_hips_move_with_both_feet_planted(self):
        p = rig3d.preset(2)
        level = max(posture.soles(p, {}))
        model = actor(p, floor_level=level)
        target = v.add(p["pelvis"], (0, 100, 0))
        for enabled in (False, True):
            guard = collision.Guard([model], 0, enabled=enabled, realistic=True, limit_ankles=False)
            q, _, hit = guard.move(p, "pelvis", p["pelvis"], target, pin_feet=True)
            self.assertIsNone(hit)
            self.assertEqual(q["pelvis"], target)
            for key in ("r_ankle", "l_ankle", "r_foot", "l_foot"):
                self.assertEqual(q[key], p[key])
            self.same_lengths(p, q)
            strict = collision.Guard([model], 0, enabled=enabled, realistic=True, limit_ankles=True)
            _, _, hit = strict.move(p, "pelvis", p["pelvis"], target, pin_feet=True)
            self.assertEqual(hit, anatomy.Limit("l_ankle", "giro"))

    def test_knees_and_feet_touch_visible_floor(self):
        for shape, sizes in (((0, 0, 0), {}), ((1, -45, 95), {"shin": 115, "thigh": 92, "foot": 130}),
                             ((2, 60, 25), {"leg_width": 127, "foot": 72, "hips": 111})):
            with self.subTest(shape=shape):
                base = proportions.resize(rig3d.preset(), {}, sizes, pin_feet=False)
                p = grounding.kneel(base, shape, sizes)
                level = max(posture.soles(p, sizes))
                self.same_lengths(base, p)
                self.assertFalse(anatomy.excess(p, level, sizes.get("foot", 100)/100, True))
                model = actor(p, floor_level=level, proportions=sizes,
                              base=shape[0], fat=shape[1], muscle=shape[2])
                self.assertFalse(collision.Guard([model], 0).contacts(p))
                self.assertEqual(grounding.settle([model], 0), p)
                for side in ("l_", "r_"):
                    a, k, f = (p[side+part] for part in ("ankle", "knee", "foot"))
                    self.assertLess(f[2], a[2]-35)
                    self.assertLess(a[2], k[2]-90)
                    self.assertLess(abs(a[1]-k[1]), 40)
                    mesh = v.build(p, [side+"leg"], shape, sizes)
                    bottoms = [max(pt[1] for row in part["rings"] for pt in row) for part in mesh]
                    self.assertAlmostEqual(max(bottoms[:2]), level, delta=.05)
                    self.assertAlmostEqual(bottoms[2], level, delta=.05)

    def test_knee_height_tracks_thick_and_thin_lower_legs(self):
        for weight, muscle, shin, foot, width in (
                (-100, -100, 60, 65, 65), (100, 100, 60, 145, 145), (100, 100, 150, 65, 145)):
            sizes = dict(shin=shin, foot=foot, leg_width=width)
            shape = (1, weight, muscle)
            base = proportions.resize(rig3d.preset(), {}, sizes, pin_feet=False)
            q = grounding.kneel(base, shape, sizes)
            level = max(posture.soles(q, sizes))
            model = actor(q, floor_level=level, proportions=sizes, base=1, fat=weight, muscle=muscle)
            self.assertFalse(anatomy.excess(q, level, foot/100, support=True))
            self.assertEqual(q, grounding.settle([model], 0))
            for side in ("l_", "r_"):
                self.assertTrue(anatomy.kneeling(q, side, level))
                self.assertAlmostEqual(v.leg_bottom(q, side, shape, width/100), level, delta=.01)
            self.same_lengths(base, q)

    def test_tilting_hips_keeps_knees_above_floor_and_feet_stationary(self):
        p = grounding.kneel(rig3d.preset(), (0, 0, 0), {})
        level = max(posture.soles(p, {}))
        guard = collision.Guard([actor(p, floor_level=level)], 0, realistic=True, limit_ankles=False)
        for key in ("l_hip", "r_hip"):
            q, _, _ = guard.move(p, key, p[key], v.offset(p[key], v.Y, -12), pin_feet=True)
            self.assertGreater(dist(q[key], p[key]), 5)
            self.same_lengths(p, q)
            for side in ("l_", "r_"):
                self.assertEqual(q[side+"foot"], p[side+"foot"])
                self.assertEqual(q[side+"ankle"], p[side+"ankle"])
                self.assertLessEqual(v.leg_bottom(q, side, (0, 0, 0), 1.), level+.001)

    def test_foot_stays_forward_after_squat_with_ankle_released(self):
        p = rig3d.preset()
        floor = max(posture.soles(p, {}))
        for target in ((300, 552, 0), (300, 520, 115), (300, 477, 196)):
            for contacts in (False, True):
                def move(start, key, dest):
                    guard = collision.Guard([actor(start, floor_level=floor)], 0, enabled=contacts,
                                            realistic=True, limit_ankles=False)
                    return guard.move(start, key, start[key], dest, pin_feet=True)[0]

                q = move(p, "pelvis", target)
                for side in ("l_", "r_"):
                    ankle = q[side+"ankle"]
                    key = side+"foot"
                    q = move(q, key, v.add(ankle, (0., 42., -200.)))
                    self.assertGreater(q[key][2], ankle[2])
                    self.assertEqual(q[side+"ankle"], ankle)
                    self.assertLessEqual(max(posture.soles(q, {})), floor + 1.e-5)
                    self.same_lengths(p, q)

    def test_kneeling_mesh_and_floor_agree_during_a_turn(self):
        p = grounding.kneel(rig3d.preset(), (0, 0, 0), {})
        a = p["l_ankle"]
        for size in (.65, 1., 1.45):
            for x in (0, -65, 43):
                for rise in (-75, -22, 0, 15, 35, 55):
                    toe = v.add(a, (x, rise, -73*size))
                    mesh = v.foot_mesh(dict(p, l_foot=toe), "l_", size)["rings"]
                    low = max(pt[1] for row in mesh for pt in row)
                    self.assertAlmostEqual(low, max(v.foot_pads(a, toe, size)), delta=1.e-5)

    def test_kneeling_respects_pins_and_shin_needs_to_fold(self):
        p = rig3d.preset()
        level = max(posture.soles(p, {}))
        guard = collision.Guard([actor(p, floor_level=level)], 0, realistic=True, limit_ankles=False)
        q, _, hit = guard.move(p, "pelvis", p["pelvis"], (300, 645, 185), pin_feet=True)
        self.assertEqual(hit.reason, "piso")
        self.assertTrue(anatomy.kneeling(q, "r_", level))
        self.assertFalse(anatomy.kneeling(q, "r_", level + 100))
        self.addCleanup(i18n.set_language, i18n.current())
        for language, message in (("pt_BR", "Pé esquerdo é um ponto fixo"), ("en", "Left foot is locked")):
            i18n.set_language(language)
            with self.subTest(language=language), self.assertRaisesRegex(ValueError, message):
                grounding.settle([actor(q, floor_level=level, pins=["l_foot"])], 0)
        landed = grounding.settle([actor(q, floor_level=level)], 0)
        self.same_lengths(p, landed)
        for side in ("l_", "r_"):
            self.assertEqual(landed[side+"ankle"], q[side+"ankle"])
            self.assertAlmostEqual(v.leg_bottom(landed, side, (0, 0, 0), 1), level, delta=.02)
            self.assertLess(landed[side+"foot"][2], landed[side+"ankle"][2])
        self.assertEqual(grounding.settle([actor(landed, floor_level=level)], 0), landed)


if __name__ == "__main__":
    unittest.main()
