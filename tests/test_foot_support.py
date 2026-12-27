"""Apoio unilateral. O lado livre acompanha a bacia sem perder a pose de chute."""
from math import dist
import unittest

if __package__:
    from .test_anatomy import BONDS, actor, real
else:
    from test_anatomy import BONDS, actor, real
from _geometry import anatomy, body3d as v, collision, grounding, locks, posture, proportions, rig3d


def kick(support):
    p = rig3d.preset()
    key, x = ("r_ankle", 385) if support == "l_" else ("l_ankle", 215)
    return real(p, key, (x, 442, 328), True, pin_feet=(support,))[0]


class SupportTests(unittest.TestCase):
    def anchored(self, p, q, side):
        for name in ("ankle", "foot"):
            self.assertEqual(p[side + name], q[side + name])
        self.assertTrue(rig3d.valid(q))
        for a, b in BONDS:
            self.assertAlmostEqual(dist(q[a], q[b]), dist(p[a], p[b]), delta=1.e-6, msg=(a, b))

    def test_kick_follows_pelvis(self):
        for side, free in (("l_", "r_"), ("r_", "l_")):
            p = kick(side)
            self.assertGreater(p[free+"ankle"][2], 300)
            for realistic in (False, True):
                with self.subTest(support=side, realistic=realistic):
                    guard = collision.Guard([actor(p)], 0, realistic=realistic)
                    dest = (300, 460, 12)
                    q, _, hit = guard.move(p, "pelvis", p["pelvis"], dest, pin_feet=(side,))
                    self.assertFalse(hit)
                    self.assertEqual(q["pelvis"], dest)
                    self.anchored(p, q, side)
                    self.assertFalse(anatomy.excess(q))
                    self.assertNotEqual(p[side+"knee"], q[side+"knee"])
                    for k in ("hip", "knee", "ankle", "foot"):
                        self.assertEqual(q[free+k], v.add(p[free+k], (0, 47, 12)))

    def test_tilt_and_explicit_lock(self):
        for side, free in (("l_", "r_"), ("r_", "l_")):
            p = kick(side)
            for key in ("l_hip", "r_hip"):
                dest = v.add(p[key], (0, 7, 8))
                q = locks.move(p, key, *dest, pin_feet=(side,))
                self.anchored(p, q, side)
                self.assertGreater(dist(q[free+"foot"], p[free+"foot"]), 5.)
                for k in ("knee", "ankle", "foot"):
                    self.assertAlmostEqual(dist(q[free+k], q["pelvis"]),
                                           dist(p[free+k], p["pelvis"]), delta=1.e-6)
            q = locks.move(p, "pelvis", 300, 448, 6, pin_feet=(side,), pins=(free+"ankle",))
            self.anchored(p, q, side)
            self.assertEqual(p[free+"ankle"], q[free+"ankle"])
            k = side + "knee"
            q = locks.move(p, k, *v.add(p[k], (22, -13, 8)), pin_feet=(side,))
            self.anchored(p, q, side)
            self.assertGreater(dist(p[k], q[k]), 1.)

    def test_crouch_before_kick(self):
        p = rig3d.preset()
        level = max(posture.soles(p, {}))
        for side, free in (("l_", "r_"), ("r_", "l_")):
            guard = collision.Guard([actor(p, floor_level=level)], 0, realistic=True)
            q, _, hit = guard.move(p, "pelvis", p["pelvis"], (312, 487, -5), pin_feet=(side,))
            self.assertFalse(hit)
            self.anchored(p, q, side)
            self.assertEqual(q["pelvis"], (312, 487, -5))
            self.assertAlmostEqual(q[free+"ankle"][0], p[free+"ankle"][0]+12)
            self.assertTrue(all(abs(y - level) < 1.e-6 for y in posture.soles(q, {})))
            r, _, _ = real(q, free+"ankle", v.add(q[free+"ankle"], (0,-155,170)),
                           True, pin_feet=(side,))
            self.anchored(p, r, side)
            self.assertLess(r[free+"ankle"][1], q[free+"ankle"][1]-100)

    def test_ground_only_selected_foot(self):
        for side, free in (("l_", "r_"), ("r_", "l_")):
            p = kick(side)
            level = max(posture.soles(p, {}))
            self.assertEqual(grounding.settle([actor(p, floor_level=level, support_foot=side)], 0), p)
            # Deixe margem de alcance para o joelho de apoio sem baixar o tronco.
            p = rig3d.move(p, "pelvis", 300, 465, 0, pin_feet=(side,))
            q = rig3d.move(p, side+"ankle", *v.add(p[side+"ankle"], (0, -47, 0)))
            model = actor(q, floor_level=level, support_foot=side)
            r = grounding.settle([model], 0)
            self.assertAlmostEqual(max(v.foot_pads(r[side+"ankle"], r[side+"foot"], 1.)), level, delta=1.e-5)
            self.assertFalse(anatomy.excess(r))
            self.assertEqual(r, grounding.settle([dict(model, points=r)], 0))
            for k in ("hip", "knee", "ankle", "foot"):
                self.assertEqual(q[free+k], r[free+k])

    def test_floor_before_changing_mode(self):
        p = rig3d.preset()
        level = max(posture.soles(p, {}))
        for side in ("l_", "r_"):
            dest = (300, 478, 16)
            for enabled in (True, False):
                guard = collision.Guard([actor(p, floor_level=level)], 0, enabled=enabled)
                q, _, hit = guard.move(p, "pelvis", p["pelvis"], dest, pin_feet=(side,))
                self.assertFalse(hit)
                self.anchored(p, q, side)
                self.assertEqual(q["pelvis"], dest)
                self.assertTrue(all(abs(y - level) < 1.e-5 for y in posture.soles(q, {})))
            # Uma pose criada no modo livre pode ter o outro pé sob a grade.
            low = rig3d.move(p, "pelvis", *dest, pin_feet=(side,))
            self.assertGreater(max(posture.soles(low, {})), level + 60)
            q = grounding.settle([actor(low, floor_level=level, support_foot=side)], 0)
            self.anchored(low, q, side)
            self.assertEqual(q["pelvis"], dest)
            self.assertTrue(all(abs(y - level) < 1.e-5 for y in posture.soles(q, {})))

    def test_hands_and_changes_in_length(self):
        p, _ = rig3d.on_table(kick("l_"), ("l_", "r_"))
        q = rig3d.move(p, "chest", *v.add(p["chest"], (0, 35, 0)),
                       pin_hands=("l_", "r_"), pin_feet=("l_",))
        self.anchored(p, q, "l_")
        for s in ("l_", "r_"):
            for k in ("hand", "wrist"):
                self.assertEqual(p[s+k], q[s+k])
        self.assertGreater(q["r_ankle"][1], p["r_ankle"][1]+25)
        measured = proportions.resize(kick("l_"), {}, {"thigh": 113, "shin": 108}, pin_feet=("l_",))
        self.assertEqual(measured["l_ankle"], p["l_ankle"])
        self.assertNotEqual(measured["r_ankle"], p["r_ankle"])

    def test_legacy_choices(self):
        p = rig3d.preset()
        for state, sides in ((False, ()), (True, ("l_", "r_"))):
            self.assertEqual(rig3d.move(p, "pelvis", 300, 498, 50, pin_feet=state),
                             rig3d.move(p, "pelvis", 300, 498, 50, pin_feet=sides))
        self.assertEqual(rig3d.move(p, "pelvis", 300, 510, 10, False, ("l_",)),
                         rig3d.move(p, "pelvis", 300, 510, 10, False, False))


if __name__ == "__main__":
    unittest.main()
