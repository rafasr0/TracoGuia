"""Modo Realista. Limites no espaço local sem mudar o tamanho dos membros."""
from math import dist
import unittest

if __package__:
    from .test_collision import actor
    from .test_rig3d import rig3d, BONDS
else:
    from test_collision import actor
    from test_rig3d import rig3d, BONDS
from _geometry import anatomy, body3d as v, collision, locks, posture, proportions


def real(p, key, target, protect=False, **options):
    guard = collision.Guard([actor(p)], 0, enabled=protect, realistic=True)
    return guard.move(p, key, p[key], target, **options)


class AnatomyTests(unittest.TestCase):
    def assertSafe(self, p, q):
        self.assertFalse(anatomy.excess(q))
        for a, b in BONDS:
            self.assertAlmostEqual(dist(p[a], p[b]), dist(q[a], q[b]), delta=1e-6, msg=(a, b))

    def test_reference_poses(self):
        for i in range(5):
            with self.subTest(pose=i):
                self.assertFalse(anatomy.excess(rig3d.preset(i)))

    def test_forward_knees_and_elbows(self):
        p = rig3d.preset()
        for joint in ("l_knee", "r_knee", "l_elbow", "r_elbow"):
            with self.subTest(joint=joint):
                reversed_pose = rig3d.flip(p, joint)
                issues = anatomy.excess(reversed_pose)
                self.assertIn(joint, [issue.joint for issue in issues])
                # Com a extremidade fixa, um arraste na articulação pode
                # girar a dobra ao redor da reta entre os apoios.
                end = joint[:2]+("ankle" if joint.endswith("knee") else "wrist")
                q, _, hit = real(p, joint, reversed_pose[joint], pins=(end,))
                self.assertEqual(p[end], q[end])
                self.assertNotEqual(q[joint], reversed_pose[joint])
                self.assertSafe(p, q)

    def test_cones_and_flexion(self):
        p = rig3d.preset()
        for key, target in (("r_wrist", (387, 194, 15)), ("r_ankle", (352, 428, -10)),
                            ("l_hand", (160, 380, 72)), ("r_foot", (387, 716, -71)),
                            ("r_knee", (387, 390, -134)), ("r_elbow", (390, 183, -118)),
                            ("head", (435, 172, 0)), ("waist", (440, 398, 0))):
            with self.subTest(key=key):
                raw = locks.move(p, key, *target)
                self.assertTrue(anatomy.excess(raw))
                q, _, hit = real(p, key, target)
                self.assertIsInstance(hit, anatomy.Limit)
                self.assertNotEqual(raw, q)
                self.assertGreater(dist(q[key], p[key]), 1.)
                self.assertSafe(p, q)

    def test_palm_follows_forearm(self):
        p = rig3d.preset()
        for key in ("r_wrist", "l_wrist"):
            q, _, hit = real(p, key, (300, 310, 130), True)
            self.assertFalse(hit)
            self.assertLess(dist(q[key], (300, 310, 130)), 1e-6)
            self.assertSafe(p, q)
            def angle(points):
                a, b, c = (points[key[:2]+k] for k in ("elbow", "wrist", "hand"))
                return v.dot(v.unit(v.sub(c, b)), v.unit(v.sub(b, a)))
            self.assertAlmostEqual(angle(p), angle(q))

    def test_supported_squat_and_hands(self):
        p = rig3d.preset()
        q, _, hit = real(p, "pelvis", (300, 552, 0), True, pin_feet=True)
        self.assertFalse(hit)
        self.assertGreater(q["pelvis"][1], 545)
        for k in ("l_ankle", "l_foot", "r_ankle", "r_foot"):
            self.assertEqual(q[k], p[k])
        self.assertSafe(p, q)
        p, _ = rig3d.on_table(p, ("l_", "r_"))
        q, _, hit = real(p, "chest", (300, 312, 11), True, pin_feet=True, pin_hands=("l_", "r_"))
        self.assertFalse(hit)
        self.assertGreater(q["chest"][1], 304)
        for k in ("l_wrist", "l_hand", "r_wrist", "r_hand"):
            self.assertEqual(q[k], p[k])
        self.assertSafe(p, q)

    def test_recovery_from_exaggerated_pose(self):
        p = rig3d.preset()
        q = rig3d.move(p, "l_hand", 160, 380, 72)
        self.assertTrue(anatomy.excess(q))
        recovered, _, hit = real(q, "l_hand", p["l_hand"])
        self.assertFalse(hit)
        self.assertSafe(q, recovered)
        self.assertLess(dist(p["l_hand"], recovered["l_hand"]), 1.e-5)

    def test_hip_then_drag_both_feet_back(self):
        # Na 0.12.1 os dois pés giravam cerca de 166° neste gesto. Não use o
        # próprio limitador como única prova de que os dedos ficam à frente.
        for target in ((300, 552, 0), (300, 520, 115), (300, 477, 196)):
            for protect in (False, True):
                p, _, _ = real(rig3d.preset(), "pelvis", target, protect, pin_feet=True)
                for side in ("l_", "r_"):
                    key = side + "foot"
                    a = p[side + "ankle"]
                    with self.subTest(target=target, protect=protect, foot=key):
                        q, _, hit = real(p, key, v.add(a, (0., 42., -200.)), protect,
                                         pin_feet=True)
                        self.assertSafe(p, q)
                        self.assertIsInstance(hit, anatomy.Limit)
                        self.assertEqual(hit.joint, side + "ankle")
                        self.assertGreater(q[key][2], a[2])
                        self.assertGreater(dist(q[key], p[key]), 1.)
                        self.assertEqual({k for k in p if p[k] != q[k]}, {key})
                        p = q

    def test_lift_and_lower_each_ankle(self):
        p = rig3d.preset()
        level = max(posture.soles(p, {}))
        for key, target in (("r_ankle", (380, 430, 0)), ("l_ankle", (121, 502, 0)),
                            ("r_ankle", (370, 602, -200))):
            with self.subTest(ankle=key, target=target):
                def move(pose, where):
                    guard = collision.Guard([actor(pose, floor_level=level)], 0, realistic=True)
                    return guard.move(pose, key, pose[key], where, pin_feet=True)[0]

                up = move(p, target)
                self.assertGreater(p[key][1] - up[key][1], 100)
                down = move(up, p[key])
                self.assertSafe(p, down)
                for k in p:
                    self.assertLess(dist(p[k], down[k]), 1.e-5, k)

    def test_bend_after_full_extension(self):
        sizes = dict(thigh=127, shin=90, hips=120, upper_arm=115)
        p = proportions.resize(rig3d.preset(), {}, sizes, pin_feet=False)
        for key, delta in (("r_ankle", (38, 40, -1)), ("l_ankle", (71, 18, -8)),
                           ("r_wrist", (31, 43, 26)), ("l_wrist", (-31, 43, 26))):
            with self.subTest(joint=key):
                extended, _, _ = real(p, key, v.add(p[key], delta))
                bent, _, _ = real(extended, key, v.add(p[key], (20, -90, 10)))
                self.assertGreater(dist(extended[key], bent[key]), 70.)
                self.assertSafe(p, extended)
                self.assertSafe(p, bent)

    def test_whole_body_realistic(self):
        # Posições independentes à frente, atrás e nos dois sentidos dos
        # outros eixos. Um controle congelado também reprova a verificação.
        for i in range(5):
            p = rig3d.preset(i)
            floor = max(posture.soles(p, {}))
            model = actor(p, floor_level=floor)
            guard = collision.Guard([model], 0, realistic=True)
            initial = guard.contacts(p)
            for key in p:
                moved = False
                for axis in (v.X, v.Y, v.Z):
                    for d in (-110, 110):
                        with self.subTest(pose=i, key=key, axis=axis, d=d):
                            target = v.offset(p[key], axis, d)
                            q, _, _ = guard.move(p, key, p[key], target, pin_feet=True)
                            self.assertSafe(p, q)
                            self.assertTrue(rig3d.valid(q))
                            self.assertIsNone(collision._worse(initial, guard.contacts(q)))
                            self.assertLessEqual(max(posture.soles(q, {})), floor + 1.e-5)
                            if key in ("pelvis", "l_hip", "r_hip"):
                                for k in ("l_ankle", "r_ankle", "l_foot", "r_foot"):
                                    self.assertEqual(p[k], q[k])
                            moved |= dist(p[key], q[key]) > 1.
                self.assertTrue(moved, (i, key))


if __name__ == "__main__":
    unittest.main()
