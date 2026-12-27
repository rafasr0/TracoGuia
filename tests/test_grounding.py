"""Pés no chão deve assentar a sola mesmo depois de levantar ou girar o pé."""
from copy import deepcopy
from math import dist
import unittest

if __package__:
    from .test_anatomy import real, actor, BONDS
else:
    from test_anatomy import real, actor, BONDS
from _geometry import anatomy, body3d as v, collision, grounding, i18n, posture, proportions, rig3d


def study(p, sizes=None, **kwargs):
    origin = rig3d.preset()
    return actor(p, floor_level=max(posture.soles(origin, {})), proportions=sizes or {}, **kwargs)


def settle(model):
    return grounding.settle([model], 0)


def pads(p, side, scale=1.):
    rings = v._foot(side, p[side+"ankle"], p[side+"foot"], scale)["rings"]
    return tuple(max(pt[1] for ring in part for pt in ring) for part in (rings[:2], rings[2:]))


class GroundTests(unittest.TestCase):
    def test_fast_sole_matches_visible_mesh(self):
        p = rig3d.preset()
        for size in (.65, 1., 1.45):
            for delta in ((0, 24, 0), (0, 78, 0), (26, -30, -48), (-62, 40, 8), (0, 34, 82)):
                p["l_foot"] = v.add(p["l_ankle"], delta)
                fast = v.foot_pads(p["l_ankle"], p["l_foot"], size)
                self.assertLess(dist(fast, pads(p, "l_", size)), 1.e-7, (size, delta))

    def assert_support(self, model, result):
        self.assertTrue(rig3d.valid(result))
        self.assertFalse(anatomy.excess(result))
        for a, b in BONDS:
            self.assertAlmostEqual(dist(model["points"][a], model["points"][b]),
                                   dist(result[a], result[b]), delta=1.e-6, msg=(a, b))
        _, _, front = v._across(result, "hip", v.sub(result["pelvis"], result["waist"]))
        for side in ("l_", "r_"):
            sole = pads(result, side, model["proportions"].get("foot", 100)/100)
            self.assertAlmostEqual(max(sole), model["floor_level"], delta=1e-5)
            self.assertLess(abs(sole[0]-sole[1]), 6.)
            axis = v.sub(result[side+"foot"], result[side+"ankle"])
            self.assertGreater(v.dot(v.unit((axis[0], 0, axis[2])), front), .45)
        self.assertEqual(settle(dict(model, points=result)), result)

    def test_lift_then_plant(self):
        p = rig3d.preset()
        for key, dest in (("r_ankle", (380, 430, 0)), ("l_ankle", (121, 502, 0)),
                          ("r_ankle", (370, 602, -200)), ("r_foot", (390, 886, 11)),
                          ("l_knee", (190, 420, 310))):
            with self.subTest(key=key, target=dest):
                q, _, _ = real(p, key, dest, True)
                model = study(q)
                before = deepcopy(model)
                result = settle(model)
                self.assertEqual(model, before)
                self.assert_support(model, result)
                heel, toes = pads(result, key[:2])
                self.assertAlmostEqual(heel, toes, delta=.01)
                self.assertFalse(collision.Guard([model], 0).contacts(result))

    def test_both_feet_different_heights_and_sizes(self):
        for size in (65, 100, 145):
            sizes = {"foot": size, "thigh": 115, "shin": 87}
            p = proportions.resize(rig3d.preset(), {}, sizes, pin_feet=False)
            model = actor(p, floor_level=max(posture.soles(p, sizes)), proportions=sizes,
                          x=219, z=-130, turn=112, scale=136)
            for k, target in (("l_ankle", (221, 672, 60)), ("r_ankle", (420, 560, -25))):
                g = collision.Guard([model], 0, realistic=True)
                p, _, _ = g.move(p, k, p[k], target)
                model["points"] = p
            self.assertGreater(abs(p["l_ankle"][1] - p["r_ankle"][1]), 30)
            result = settle(model)
            self.assert_support(model, result)
            for side in ("r_", "l_"):
                heel, toes = pads(result, side, size/100)
                self.assertAlmostEqual(heel, toes, delta=.01)

    def test_table_and_fixed_points(self):
        p, table = rig3d.on_table(rig3d.preset(), ("l_", "r_"))
        q, _, _ = real(p, "r_ankle", (380, 430, 0), True, pin_hands=("l_", "r_"))
        m = study(q, pins=["l_foot", "l_ankle"], table=table, pin_hands=["l_", "r_"])
        result = settle(m)
        self.assert_support(m, result)
        for key in ("l_hand", "r_hand", "l_wrist", "r_wrist", "l_foot", "l_ankle"):
            self.assertEqual(result[key], q[key])
        fixed = dict(m, pins=["r_ankle"])
        original = deepcopy(fixed)
        self.addCleanup(i18n.set_language, i18n.current())
        for language, message in (("pt_BR", "Tornozelo direito é um ponto fixo"), ("en", "Right ankle is locked")):
            i18n.set_language(language)
            with self.subTest(language=language), self.assertRaisesRegex(ValueError, message):
                settle(fixed)
        self.assertEqual(fixed, original)

    def test_unpinned_feet_support_only_the_lower_one(self):
        q, _, _ = real(rig3d.preset(), "r_ankle", (380, 430, 0), True)
        q = rig3d.move(q, "pelvis", 300, 305, 0)
        m = study(q, pin_feet=False)
        result = settle(m)
        low, high = posture.soles(result, {})
        self.assertAlmostEqual(low, m["floor_level"], delta=1.e-5)
        self.assertLess(high, low - 80)
        self.assertEqual(v.sub(q["r_foot"], q["r_ankle"]), v.sub(result["r_foot"], result["r_ankle"]))
        self.assertFalse(anatomy.excess(result))
        self.assertEqual(settle(dict(m, points=result)), result)

    def test_unpinned_seated_pose_preserves_pointed_foot(self):
        p = rig3d.preset(3)
        level = max(posture.soles(p, {}))
        model = actor(p, pin_feet=False, floor_level=level)
        guard = collision.Guard([model], 0, realistic=True)
        move, _, _ = guard.move(p, "l_knee", p["l_knee"], (154, 776, -17))
        model["points"] = move
        result = settle(model)
        left, right = posture.soles(result, {})
        self.assertAlmostEqual(right, level, delta=1.e-5)
        self.assertLess(left, right)
        self.assertLess(dist(v.sub(result["l_foot"], result["l_ankle"]),
                             v.sub(move["l_foot"], move["l_ankle"])), 1.e-6)
        self.assertFalse(anatomy.excess(result))
        self.assertEqual(settle(dict(model, points=result)), result)

    def test_lowering_a_figure_cannot_cross_another(self):
        first = study(rig3d.preset(), y=790, scale=75)
        other = study(rig3d.preset(), scale=65)
        self.addCleanup(i18n.set_language, i18n.current())
        for language, message in (("pt_BR", "colisão"), ("en", "collision")):
            i18n.set_language(language)
            with self.subTest(language=language), self.assertRaisesRegex(ValueError, message):
                grounding.settle([first, other], 0)
        self.assertEqual(grounding.settle([first, other], 0, False), first["points"])

    def test_recover_old_grounded_pose(self):
        for key, dest in (("r_ankle", (380, 430, 0)), ("l_knee", (190, 420, 310))):
            q, _, _ = real(rig3d.preset(), key, dest, True)
            m = study(q)
            offsets = tuple(m["floor_level"] - y for y in posture.soles(q, {}))
            m["points"] = rig3d.plant(q, offsets)  # resultado do botão na 0.12.0
            self.assertGreater(abs(pads(m["points"], key[:2])[0] - pads(m["points"], key[:2])[1]), 20)
            self.assert_support(m, settle(m))

    def test_recover_reversed_feet_after_squat(self):
        pose, _, _ = real(rig3d.preset(), "pelvis", (300, 552, 0), True, pin_feet=True)
        # Direção obtida ao arrastar as pontas para trás na versão 0.12.1.
        for side, sign in (("l_", -1), ("r_", 1)):
            a = pose[side+"ankle"]
            axis = v.unit((sign*19.17, 37.59, -78.39))
            pose[side+"foot"] = v.offset(a, axis, dist(a, pose[side+"foot"]))
        self.assertTrue(anatomy.excess(pose))
        model = study(pose)
        corrected = settle(model)
        self.assert_support(model, corrected)
        self.assertFalse(anatomy.excess(corrected, model["floor_level"], support=True))

    def test_single_support_crossed_step(self):
        for size in (65, 100, 145):
            sizes = {"foot": size}
            p = proportions.resize(rig3d.preset(1), {}, sizes, pin_feet=False)
            level = max(posture.soles(p, sizes))
            m = actor(p, floor_level=level, pin_feet=False, proportions=sizes)
            guard = collision.Guard([m], 0, realistic=True)
            m["points"], _, _ = guard.move(p, "r_knee", p["r_knee"], (242, 395, -34))
            q = settle(m)
            self.assertFalse(anatomy.excess(q, level, size/100))
            self.assertAlmostEqual(max(posture.soles(q, sizes)), level, delta=1.e-5)
            self.assertEqual(q, settle(dict(m, points=q)))

    def test_all_starters(self):
        for i in range(5):
            with self.subTest(pose=i):
                p = rig3d.preset(i)
                m = actor(p, proportions={}, floor_level=max(posture.soles(p, {})))
                self.assert_support(m, settle(m))


if __name__ == "__main__":
    unittest.main()
