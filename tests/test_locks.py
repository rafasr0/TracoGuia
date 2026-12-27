"""Execute python -B tests/test_locks.py. Nenhum aplicativo é inicializado."""

from itertools import combinations
from math import dist
from pathlib import Path
from random import Random
import sys
from types import ModuleType
import unittest


package = ModuleType("_lock_tests")
package.__path__ = [str(Path(__file__).resolve().parents[1] / "tracoguia")]
sys.modules[package.__name__] = package
from _lock_tests import locks, rig3d


CHAINS = rig3d._CHAINS
BONDS = (tuple(combinations(("neck", "chest", "l_shoulder", "r_shoulder"), 2))
         + tuple(combinations(("pelvis", "l_hip", "r_hip"), 2))
         + (("neck", "head"), ("chest", "waist"), ("waist", "pelvis"))
         + tuple(pair for chain in CHAINS for pair in zip(chain, chain[1:])))


def target(pt):
    x, y, z = pt
    return (x + 45, y + 52, z + 33)


class LockTests(unittest.TestCase):
    def check(self, p, q, pins):
        self.assertTrue(rig3d.valid(q))
        self.assertIsNot(p, q)
        for key in pins:
            self.assertEqual(q[key], p[key], key)
        for a, b in BONDS:
            self.assertAlmostEqual(dist(q[a], q[b]), dist(p[a], p[b]), delta=1e-6, msg=f"{a}–{b}")

    def test_without_pins_matches_original(self):
        for i in range(len(rig3d.PRESETS)):
            p = rig3d.preset(i)
            for key in p:
                for mode in (False, True):
                    options = dict(locked=mode, pin_feet=True, pin_hands=("l_",))
                    goal = target(p[key])
                    self.assertEqual(locks.move(p, key, *goal, **options), rig3d.move(p, key, *goal, **options))

    def test_all_pins_and_free_mode(self):
        p = rig3d.preset()
        for key in p:
            for mode in (True, False):
                q = locks.move(p, key, *target(p[key]), locked=mode, pins=(key,))
                self.assertEqual(p, q)
                self.assertIsNot(p, q)
            pins = tuple(k for k in p if k != key)
            q = locks.move(p, key, *target(p[key]), locked=False, pins=pins,
                           pin_feet=True, pin_hands=("l_", "r_"))
            self.assertEqual(q, {**p, key: target(p[key])})
        self.assertEqual(p, rig3d.preset())

    def test_fixed_elbow_or_knee(self):
        p = rig3d.preset()
        for _, joint, end, tip in CHAINS:
            with self.subTest(key=end):
                aim = target(p[end])
                q = locks.move(p, end, *aim, pins=(joint,))
                self.check(p, q, (joint,))
                for key in p:
                    if key not in (end, tip):
                        self.assertEqual(p[key], q[key])
                s = dist(p[joint], p[end]) / dist(p[joint], aim)
                expected = tuple(a + (b - a)*s for a, b in zip(p[joint], aim))
                self.assertLess(dist(expected, q[end]), 1e-6)
                self.assertGreater(dist(p[end], q[end]), 10)
                # Palma ou sola conserva a orientação quando a ponta está livre.
                self.assertLess(dist(tuple(a - b for a, b in zip(q[tip], q[end])),
                                     tuple(a - b for a, b in zip(p[tip], p[end]))), 1e-6)
                turn = locks.move(q, tip, *target(q[tip]), pins=(joint, end))
                self.assertEqual(turn, rig3d.move(q, tip, *target(q[tip])))
                self.assertNotEqual(q[tip], turn[tip])

    def test_fixed_wrist_or_ankle(self):
        p = rig3d.preset()
        for root, joint, end, tip in CHAINS:
            with self.subTest(key=joint):
                # Refletir a dobra dá um alvo exato no círculo, a 180 graus.
                expected = rig3d.flip(p, joint)
                q = locks.move(p, joint, *expected[joint], pins=(end,))
                self.check(p, q, (root, end, tip))
                self.assertLess(dist(q[joint], expected[joint]), 1e-6)
                self.assertGreater(dist(q[joint], p[joint]), 1)

    def test_fixed_fingers_and_toes(self):
        p = rig3d.preset()
        for root, joint, end, tip in CHAINS:
            for key, pins in ((joint, (tip,)), (end, (tip,)), (end, (tip, joint))):
                with self.subTest(key=key, pins=pins):
                    q = locks.move(p, key, *target(p[key]), pins=pins)
                    self.check(p, q, (root,) + pins)
                    self.assertGreater(dist(p[key], q[key]), .01)

    def test_pelvis_with_four_anchors(self):
        p = rig3d.preset()
        pins = tuple(c[2] for c in CHAINS)
        q = locks.move(p, "pelvis", 300, 493, 0, pins=pins)
        self.check(p, q, pins)
        self.assertEqual(q["pelvis"], (300, 493, 0))
        for _, joint, _, tip in CHAINS:
            self.assertEqual(q[tip], p[tip])
            self.assertGreater(dist(q[joint], p[joint]), 5)
        far = locks.move(p, "pelvis", 300, -190, 0, pins=pins)
        self.check(p, far, pins)
        self.assertGreater(far["pelvis"][1], 400)

    def test_existing_hand_and_foot_supports(self):
        p, _ = rig3d.on_table(rig3d.preset(), ("l_", "r_"))
        q = locks.move(p, "pelvis", 300, 473, 0, pin_feet=True, pin_hands=("l_",),
                       pins=("r_wrist", "r_hand"))
        self.check(p, q, tuple(k for c in CHAINS for k in c[2:]))
        self.assertGreater(q["pelvis"][1], p["pelvis"][1] + 35)
        # Ao editar intencionalmente um braço, o apoio automático não o bloqueia.
        moved = locks.move(q, "l_wrist", *target(q["l_wrist"]), pin_hands=("l_",),
                           pin_feet=True, pins=("l_elbow", "r_hand"))
        self.check(q, moved, ("l_elbow", "r_hand", "l_ankle", "r_ankle"))
        self.assertNotEqual(q["l_wrist"], moved["l_wrist"])

    def test_torso_and_conflicting_constraints(self):
        p = rig3d.preset()
        q = locks.move(p, "neck", *target(p["neck"]), pins=("l_elbow",))
        self.check(p, q, ("l_elbow",))
        self.assertGreater(dist(p["neck"], q["neck"]), 1)
        for key, pins in (("pelvis", ("waist",)), ("chest", ("neck", "l_shoulder"))):
            self.assertEqual(locks.move(p, key, *target(p[key]), pins=pins), p)
        collapsed = {k: (300, 420, 0) for k in p}
        for key in p:
            q = locks.move(collapsed, key, 100, 500, 30, pins=("l_wrist", "r_elbow", "r_foot"))
            self.check(collapsed, q, ("l_wrist", "r_elbow", "r_foot"))

    def test_pins_survive_repeated_extreme_drags(self):
        rng = Random(157)
        keys = tuple(rig3d.LABELS)
        for i in range(len(rig3d.PRESETS)):
            start = p = rig3d.preset(i)
            for _ in range(100):
                goal = [rng.uniform(-950, 1550) for _ in range(3)]
                pins = tuple(rng.sample(keys, rng.randint(1, 5)))
                before = p.copy()
                q = locks.move(p, rng.choice(keys), *goal, pins=pins, pin_feet=rng.choice([True, False]),
                               pin_hands=rng.choice(((), ("l_",), ("r_",), ("l_", "r_"))))
                self.check(p, q, pins)
                self.assertEqual(p, before)
                self.check(start, q, ())
                p = q


if __name__ == "__main__":
    unittest.main()
