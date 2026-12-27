"""O limite depende do espaço 3D e da anatomia, nunca da câmera."""
from copy import deepcopy
from math import dist
import unittest

if __package__:
    from .test_rig3d import BONDS, rig3d
else:
    from test_rig3d import BONDS, rig3d
from _geometry import anatomy, collision, locks, proportions


def actor(points=None, **kwargs):
    data = dict(points=points or rig3d.preset(), x=0, y=0, z=0, turn=0, floor_level=803)
    data.update(kwargs)
    return data


def drag(model, key, target, others=(), **options):
    p = model["points"]
    guard = collision.Guard([model, *others], 0)
    return guard.move(p, key, p[key], target, **options)


class ContactTests(unittest.TestCase):
    def assertBones(self, p, q):
        self.assertTrue(rig3d.valid(q))
        for a, b in BONDS:
            self.assertAlmostEqual(dist(p[a], p[b]), dist(q[a], q[b]), delta=1.e-6, msg=(a,b))

    def test_wrist_and_elbow_stop_outside(self):
        m = actor()
        p = m["points"]
        guard = collision.Guard([m], 0)
        self.assertFalse(guard.contacts(p))
        for key in ("r_wrist", "l_wrist", "l_elbow", "r_elbow"):
            with self.subTest(key=key):
                p = m["points"]
                target = (300, 290, 0)
                if key.endswith("elbow"):
                    # Com o braço solto a mão toca a coxa antes do cotovelo
                    # chegar ao tórax. Repita com o antebraço já levantado.
                    _, _, first = drag(m, key, target)
                    self.assertEqual(first, (key[:2]+"hand", None, key[:2]+"thigh"))
                    p = locks.move(p, key[:2]+"wrist", 440 if key[0] == "r" else 160, 321, 90)
                self.assertTrue(guard.contacts(locks.move(p, key, *target)))
                q, reached, hit = drag(actor(p), key, target)
                self.assertTrue(hit)
                self.assertIn("torso", hit)
                self.assertFalse(guard.contacts(q))
                self.assertGreater(dist(q[key], p[key]), 3)
                self.assertGreater(abs(q[key][0] - 300), 55)
                self.assertBones(p, q)

    def test_fast_stroke_cannot_cross_and_can_reverse(self):
        m = actor()
        p = m["points"]
        target = (144, 284, 5)
        q, reached, hit = drag(m, "r_wrist", target)
        self.assertTrue(hit)
        self.assertGreater(q["r_wrist"][0], 340)
        self.assertBones(p, q)
        recover, _, hit = drag(actor(q), "r_wrist", p["r_wrist"])
        self.assertFalse(hit)
        self.assertLess(dist(recover["r_wrist"], p["r_wrist"]), 1.e-6)

    def test_projection_overlap_is_allowed(self):
        m = actor()
        p = m["points"]
        for target in ((300, 275, 200), (300, 350, -140)):
            with self.subTest(target=target):
                q, _, hit = drag(m, "r_wrist", target)
                self.assertFalse(hit)
                self.assertEqual(q, locks.move(p, "r_wrist", *target))
                self.assertLess(dist(q["r_wrist"], target), 1.e-6)
                self.assertBones(p, q)

    def test_free_elbow_can_glide_while_reaching_across(self):
        for side in ("r_", "l_"):
            m = actor()
            p = m["points"]
            key = side+"wrist"
            target = (300, 310, 130)
            raw = locks.move(p, key, *target)
            guard = collision.Guard([m], 0)
            self.assertTrue(guard.contacts(raw))
            q, reached, hit = drag(m, key, target)
            self.assertFalse(hit)
            self.assertLess(dist(q[key], target), 1e-6)
            self.assertGreater(dist(q[side+"elbow"], raw[side+"elbow"]), 1)
            self.assertFalse(guard.contacts(q))
            self.assertBones(p, q)
            self.assertEqual(q[side+"hand"], raw[side+"hand"])

    def test_cross_and_adapt_for_broader_chest(self):
        p = rig3d.preset()
        steps = (("l_wrist", (332, 321, 103)), ("l_hand", (383, 307, 80)),
                 ("r_wrist", (405, 275, 180)), ("r_wrist", (277, 223, 167)),
                 ("r_hand", (225, 229, 140)), ("r_wrist", (275, 260, 136)))
        for k, goal in steps:
            q, _, hit = drag(actor(p), k, goal)
            self.assertFalse(hit)
            self.assertBones(p, q)
            p = q
        self.assertLess(p["r_wrist"][0], p["l_wrist"][0])
        self.assertFalse(collision.Guard([actor()], 0).contacts(p))
        for volume in (20, 40, 60):
            other = actor(p, fat=volume, muscle=volume//2)
            guard = collision.Guard([other], 0)
            self.assertTrue(guard.contacts(p))
            initial = deepcopy(p)
            fit = guard.fit_arms(p)
            self.assertIsNotNone(fit)
            self.assertEqual(p, initial)
            self.assertFalse(guard.contacts(fit))
            self.assertFalse(anatomy.excess(fit), volume)
            self.assertBones(p, fit)
            for key in p:
                if not key.endswith(("elbow", "wrist", "hand")):
                    self.assertEqual(p[key], fit[key])

    def test_support_and_thicker_bodies(self):
        m = actor()
        p = m["points"]
        q, _, hit = drag(m, "r_wrist", (295, 345, -20), pins=("r_elbow",))
        self.assertTrue(hit)
        self.assertEqual(q["r_elbow"], p["r_elbow"])
        self.assertBones(p, q)
        q, _, hit = drag(m, "pelvis", (300, 528, 0), pin_feet=True)
        self.assertFalse(hit)
        self.assertGreater(q["pelvis"][1], 510)
        for k in ("r_foot", "l_foot", "r_ankle", "l_ankle"):
            self.assertEqual(q[k], p[k])
        self.assertBones(p, q)
        limits = []
        for width in (70, 115):
            sizes = {"waist": width, "chest": width, "hips": width, "arm_width": width}
            shape = actor(proportions.resize(p, {}, sizes, pin_feet=False), proportions=sizes)
            q, _, hit = drag(shape, "r_wrist", (300, 355, 0))
            self.assertTrue(hit)
            limits.append(q["r_wrist"][0])
            self.assertBones(shape["points"], q)
        self.assertGreater(limits[1], limits[0] + 9)

    def test_separate_actors_with_depth_and_scale(self):
        m = actor()
        p = m["points"]
        other = actor(x=276, y=118, turn=90, scale=80)
        before = deepcopy(other)
        target = (575, 302, 15)
        q, _, hit = drag(m, "r_wrist", target, [other])
        self.assertTrue(hit)
        self.assertIn(1, hit)
        self.assertLess(q["r_wrist"][0], target[0] - 20)
        self.assertBones(p, q)
        self.assertEqual(before, other)
        out, _, hit = drag(m, "r_wrist", target, [dict(other, z=310)])
        self.assertFalse(hit)
        self.assertEqual(out, locks.move(p, "r_wrist", *target))

    def test_existing_overlap_can_be_undone(self):
        q = locks.move(rig3d.preset(), "r_wrist", 330, 300, 0)
        model = actor(q)
        guard = collision.Guard([model], 0)
        self.assertTrue(guard.contacts(q))
        escaped, _, hit = drag(model, "r_wrist", (445, 365, 0))
        self.assertFalse(hit)
        self.assertFalse(guard.contacts(escaped))
        self.assertBones(q, escaped)

    def test_turn_cannot_sweep_an_arm_through_a_neighbor(self):
        first, neighbor = actor(), actor(z=296, turn=90)
        guard = collision.Guard([first, neighbor], 0)
        self.assertFalse(guard.contacts(first["points"]))
        fields, hit = guard.place({"turn": -120})
        self.assertEqual(hit[1], 1)
        self.assertTrue(-120 < fields["turn"] < 0)
        safe = collision.Guard([dict(first, **fields), neighbor], 0)
        self.assertFalse(safe.contacts(first["points"]))
        next_step = collision.Guard([dict(first, turn=fields["turn"] - 1), neighbor], 0)
        self.assertTrue(next_step.contacts(first["points"]))

    def test_two_actors_moving_on_the_floor(self):
        a = actor(x=-420)
        b = actor(x=0)
        guard = collision.Guard([a, b], 0)
        fields, hit = guard.place({"x": 600, "z": 0})
        self.assertTrue(hit)
        self.assertLess(-420, fields["x"])
        self.assertLess(fields["x"], -240)
        self.assertEqual(fields["z"], 0)
        self.assertEqual(guard.place({"z": 590}), ({"z": 590}, None))


if __name__ == "__main__":
    unittest.main()
