"""Modo Realista. Limites no espaço local sem mudar o tamanho dos membros."""
from math import dist
import unittest

if __package__:
    from .test_collision import actor
    from .test_rig3d import rig3d, BONDS
else:
    from test_collision import actor
    from test_rig3d import rig3d, BONDS
from _geometry import anatomy, body3d as v, collision, locks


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


if __name__ == "__main__":
    unittest.main()
