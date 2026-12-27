"""O apoio da perna independe da inclinação do tronco e da altura da cena."""
from math import dist
from itertools import product
import unittest

if __package__:
    from .test_anatomy import BONDS, actor
else:
    from test_anatomy import BONDS, actor
from _geometry import anatomy, body3d as v, collision, grounding, posture, proportions, rig3d


class FloorPoseTests(unittest.TestCase):
    def setUp(self):
        self.base = grounding.kneel(rig3d.preset(), (0, 0, 0), {})
        self.level = max(posture.soles(self.base, {}))

    def lengths(self, start, end):
        self.assertTrue(rig3d.valid(end))
        for a, b in BONDS:
            self.assertAlmostEqual(dist(start[a], start[b]), dist(end[a], end[b]), delta=1.e-5, msg=(a,b))

    def move(self, p, key, dest, *, feet=True, protect=True, pins=(), hands=()):
        model = actor(p, floor_level=self.level, pins=pins)
        guard = collision.Guard([model], 0, realistic=True, enabled=protect, limit_ankles=False)
        q, _, hit = guard.move(p, key, p[key], dest, pin_feet=feet, pins=pins, pin_hands=hands)
        self.lengths(p, q)
        self.assertIsNone(collision._worse(guard.contacts(p), guard.contacts(q)))
        return q, hit

    def test_bend_waist_without_rolling_shin_against_floor(self):
        p = self.base
        for protect in (True, False):
            q, hit = self.move(p, "waist", v.add(p["pelvis"], (0, -12, 66)), protect=protect)
            self.assertIsNone(hit)
            self.assertGreater(q["waist"][2]-q["pelvis"][2], 60.)
            self.assertGreater(q["chest"][1], p["pelvis"][1]-32.)
            self.assertFalse(anatomy.excess(q, self.level, support=True))
            for side in ("l_", "r_"):
                self.assertEqual(v.build(p, [side+"leg"]), v.build(q, [side+"leg"]))

    def test_lower_chest_from_kneeling(self):
        p = self.base
        q, _ = self.move(p, "chest", v.add(p["pelvis"], (0, -28, 175)))
        self.assertGreater(q["chest"][1], p["pelvis"][1]-45.)
        self.assertGreater(q["chest"][2]-p["pelvis"][2], 140.)
        for k in rig3d._LEGS:
            self.assertEqual(q[k], p[k])
        self.assertFalse(anatomy.excess(q, self.level, support=True))

    def test_drag_straight_down_past_the_pivot(self):
        p = self.base
        for key, down in (("waist", 66.), ("chest", 166.)):
            for dz in (-.12, 0., .1, .75):
                q, _ = self.move(p, key, v.add(p[key], (0, down, down * dz)))
                self.assertGreater(q["chest"][1], p["pelvis"][1]-20.)
                self.assertGreater(q["chest"][2], p["pelvis"][2]+140.)
                self.assertEqual(q["pelvis"], p["pelvis"])

    def test_sit_back_on_both_knees_then_bow(self):
        p = self.base
        q, _ = self.move(p, "pelvis", v.offset(p["pelvis"], v.Y, 115.))
        self.assertGreater(q["pelvis"][1], p["pelvis"][1]+54.)
        self.assertLess(q["pelvis"][2], p["pelvis"][2]-80.)
        r, _ = self.move(q, "chest", v.offset(q["chest"], v.Y, 210.))
        for side in ("l_", "r_"):
            for label in ("knee", "ankle", "foot"):
                self.assertEqual(p[side+label], r[side+label])
        lowest = max(pt[1] for m in v.build(r, ["head","torso"]) for row in m["rings"] for pt in row)
        self.assertAlmostEqual(lowest, self.level, delta=.025)
        self.assertFalse(anatomy.excess(r, self.level, support=True, limit_ankles=False))

    def test_manual_palm_slide_and_lower_chest_with_four_contacts(self):
        for key, delta in (("chest", (0,-28,175)), ("waist", (0,-12,63))):
            p = self.base
            q, _ = self.move(p, key, v.add(p["pelvis"], delta))
            for side, offset in (("l_", -12), ("r_", 12)):
                x, _, z = q[side+"shoulder"]
                q, _ = self.move(q, side+"wrist", (x+offset, self.level+18, z+20))
                self.assertAlmostEqual(q[side+"wrist"][1], self.level-8., delta=.02)
                self.assertAlmostEqual(q[side+"hand"][1], self.level-8., delta=.02)
                self.assertGreater(q[side+"hand"][2], q[side+"wrist"][2]+30.)
            r, _ = self.move(q, "chest", v.add(q["chest"], (0,35.,0)), hands=("l_","r_"))
            self.assertGreater(r["chest"][1], q["chest"][1]+22.)
            for k in q:
                if k.endswith(("_wrist", "_hand", "_knee", "_ankle", "_foot")):
                    self.assertEqual(q[k], r[k])
            for pose in (q, r):
                for part in v.build(pose):
                    bottom = max(pt[1] for row in part["rings"] for pt in row)
                    self.assertLessEqual(bottom, self.level + .001, part["name"])
                    if part["name"].endswith("_hand"):
                        self.assertAlmostEqual(bottom, self.level, delta=.001)

    def test_wrist_drag_respects_pinned_fingers(self):
        p, _ = self.move(self.base, "waist", v.add(self.base["pelvis"], (0,-12,63)))
        for side in ("l_", "r_"):
            hand, wrist = side+"hand", side+"wrist"
            x, _, z = p[side+"shoulder"]
            q, _ = self.move(p, wrist, (x, self.level+45, z), pins=(hand,))
            self.assertEqual(q[hand], p[hand])

    def test_four_contacts_fit_character_dimensions(self):
        for shape, sizes in (((0, 0, 0), {}), ((1, -32, 74), {"forearm": 85, "upper_arm": 110, "hand": 145}),
                             ((2, 25, -32), {"torso": 85, "thigh": 125, "hand": 65, "head": 135})):
            with self.subTest(shape=shape):
                base = proportions.resize(rig3d.preset(), {}, sizes, pin_feet=False)
                p = grounding.kneel(base, shape, sizes)
                level = max(posture.soles(p, sizes))
                q = grounding.palms(p, level, ("l_", "r_"), shape, sizes)
                self.assertIsNotNone(q)
                self.lengths(p, q)
                self.assertFalse(anatomy.excess(q, level, support=True))
                model = actor(q, floor_level=level, base=shape[0], fat=shape[1], muscle=shape[2],
                              proportions=sizes, pin_hands=("l_", "r_"))
                self.assertFalse(collision.Guard([model], 0).contacts(q))
                self.assertEqual(grounding.settle([model], 0), q)
                for part in v.build(q, shape=shape, proportions=sizes):
                    low = max(pt[1] for row in part["rings"] for pt in row)
                    self.assertLessEqual(low, level+.001, part["name"])
                    if part["name"].endswith(("_hand","_foot")):
                        self.assertAlmostEqual(low, level, delta=.001)
                for k in rig3d._LEGS:
                    self.assertEqual(q[k], p[k])

    def test_floor_button_moves_only_selected_arm_if_in_reach(self):
        p, _ = self.move(self.base, "waist", v.add(self.base["pelvis"], (0,-12,63)))
        for side in ("l_", "r_"):
            q = grounding.palms(p, self.level, (side,), (0,0,0), {})
            self.lengths(p, q)
            self.assertEqual({k for k in p if p[k] != q[k]}, {side+k for k in ("elbow","wrist","hand")})
            self.assertEqual(grounding.palms(q, self.level, (side,), (0,0,0), {}), q)
        self.assertIsNone(grounding.palms(rig3d.preset(), 803., ("r_",), (0,0,0), {}))

    def test_custom_arms_do_not_force_waist_or_neck_beyond_limit(self):
        for sizes in (dict(thigh=83, torso=87, upper_arm=117, forearm=105, neck=110),
                      dict(thigh=133, torso=119, upper_arm=66, forearm=67, neck=79)):
            with self.subTest(sizes=sizes):
                base = proportions.resize(rig3d.preset(), {}, sizes, pin_feet=False)
                p = grounding.kneel(base, (0,0,0), sizes)
                floor = max(posture.soles(p, sizes))
                q = grounding.on_fours(p, floor, (0,0,0), sizes)
                self.lengths(base, q)
                self.assertFalse(anatomy.excess(q, floor, support=True))
                self.assertFalse(anatomy.upper_floor(q, floor, (0,0,0), sizes))
                self.assertFalse(anatomy.knee_floor(q, floor, (0,0,0), 1.))

    def test_ground_displaced_kneeling_figure_preserves_instep_and_knee(self):
        for depth in (-165., -74., 1., 85., 120., 200.):
            for fixed in (False, True):
                with self.subTest(depth=depth, fixed=fixed):
                    p = rig3d._translate(self.base, self.base, (0, depth, 0))
                    model = actor(p, floor_level=self.level, pin_feet=fixed)
                    q = grounding.settle([model], 0)
                    self.lengths(p, q)
                    for side in ("l_", "r_"):
                        self.assertLess(q[side+"foot"][2], q[side+"ankle"][2]-60.)
                        self.assertAlmostEqual(v.leg_bottom(q, side, (0,0,0), 1), self.level, delta=.02)
                    self.assertLess(max(dist(q[k], self.base[k]) for k in q), .01)
                    self.assertEqual(grounding.settle([dict(model, points=q)], 0), q)

    def test_submerged_ankle_no_leverage_on_toe(self):
        for base in (rig3d.preset(), self.base):
            self.level = max(posture.soles(base, {}))
            for side in ("l_", "r_"):
                for support in (True, False):
                    p = rig3d._translate(base, base, (0.,137.,0.))
                    for delta in ((90,10,0), (-30,65,-67), (0,-70,10), (0., 0., 0.)):
                        toe = side+"foot"
                        q, _ = self.move(p, toe, v.add(p[side+"ankle"],delta), feet=support)
                        self.assertEqual(q[toe], p[toe])
                    r = grounding.settle([actor(q, floor_level=self.level, pin_feet=support)], 0)
                    self.assertLess(max(dist(r[k], base[k]) for k in base), .01)

    def test_repair_rotated_tips_below_floor_on_each_support(self):
        poses = (rig3d.preset(), self.base, grounding.on_fours(self.base, self.level, (0,0,0), {}))
        directions = ((0,-1,0), (0,1,0), (0,1,-3), (-1,-1,2), (.5,0,-1), (0,1,.9))
        for i, depth, feet, axis in product(range(3), (2,48,110,177),
                                             (False,True,("r_",),("l_",)), directions):
            with self.subTest(pose=i, depth=depth, feet=feet, axis=axis):
                p = poses[i]
                level = max(posture.soles(p, {}))
                q = rig3d._translate(p, p, (0.,depth,0.))
                side = "l_" if feet == ("l_",) else "r_"
                ankle, toe = side+"ankle", side+"foot"
                q[toe] = v.offset(q[ankle], v.unit(axis), dist(q[ankle], q[toe]))
                model = actor(q, floor_level=level)
                rig3d.write_feet(model, rig3d.foot_sides(feet))
                r = grounding.settle([model], 0)
                self.lengths(q, r)
                self.assertGreater(r[toe][1], r[ankle][1])
                self.assertEqual(r[toe][2] < r[ankle][2], i != 0)
                self.assertAlmostEqual(max(posture.soles(r, {})), level, delta=.001)

    def test_unlocked_toe_does_not_go_through_floor(self):
        for p in (self.base, rig3d.preset()):
            self.level = max(posture.soles(p, {}))
            for side in ("l_", "r_"):
                toe, ankle = side+"foot", side+"ankle"
                for protect in (False, True):
                    q, _ = self.move(p, toe, v.add(p[ankle], (0., 300., 0.)), feet=False, protect=protect)
                    self.assertLessEqual(max(posture.soles(q, {})), self.level + 1.e-5)
                    self.assertEqual(q[ankle], p[ankle])
                    self.assertGreater((p[toe][2]-p[ankle][2])*(q[toe][2]-q[ankle][2]), 0.)


if __name__ == "__main__":
    unittest.main()
