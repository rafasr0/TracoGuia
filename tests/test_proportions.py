"""Execute com python -B tests/test_proportions.py. Independe de Qt e do Krita."""
from copy import deepcopy
from math import dist, hypot
from pathlib import Path
from random import Random
import sys
from types import ModuleType
import unittest


package = ModuleType("_proportion_tests")
package.__path__ = [str(Path(__file__).resolve().parents[1] / "tracoguia")]
sys.modules[package.__name__] = package
from _proportion_tests import proportions, rig3d


SIDES = ("l_", "r_")
MEASURES = [
    ("shoulders", "l_shoulder", "r_shoulder"), ("hips", "l_hip", "r_hip"),
    ("torso", "pelvis", "waist"), ("torso", "waist", "chest"),
    ("torso", "chest", "neck"), ("head_center", "neck", "head"),
]
for prefix in SIDES:
    for name, a, b in (("upper_arm", "shoulder", "elbow"), ("forearm", "elbow", "wrist"),
                       ("hand", "wrist", "hand"), ("thigh", "hip", "knee"),
                       ("shin", "knee", "ankle"), ("foot", "ankle", "foot")):
        MEASURES.append((name, prefix + a, prefix + b))


def segment(points, a, b):
    return tuple(y - x for x, y in zip(points[a], points[b]))


def measure(settings, name):
    if name == "head_center":
        return 50 * settings.get("head", 100) + 23 * settings.get("neck", 100)
    return settings.get(name, 100)


class ProportionsTests(unittest.TestCase):
    def check_lengths(self, p, q, old, new, free=False):
        self.assertTrue(rig3d.valid(q))
        for name, a, b in MEASURES:
            ratio = measure(new, name) / measure(old, name)
            before, after = segment(p, a, b), segment(q, a, b)
            if name == "foot":
                self.assertAlmostEqual(before[1], after[1], delta=1e-6)
                before, after = before[::2], after[::2]
            self.assertAlmostEqual(hypot(*before) * ratio, hypot(*after), delta=1e-6, msg=b)
            if free:
                self.assertLess(dist(tuple(x * ratio for x in before), after), 1e-6, b)

    def test_all_sliders_and_poses(self):
        for i, pose in enumerate(rig3d.PRESETS):
            p = rig3d.preset(i)
            for name, extremes in proportions.LIMITS.items():
                for value in extremes:
                    with self.subTest(pose=pose, name=name, value=value):
                        settings = {name: value}
                        self.check_lengths(p, proportions.resize(p, {}, settings, False),
                                           {}, settings, free=True)
                        q = proportions.resize(p, {}, settings)
                        self.check_lengths(p, q, {}, settings)
                        for side in SIDES:
                            self.assertEqual(q[side + "ankle"], p[side + "ankle"])
                            if name != "foot":
                                self.assertEqual(q[side + "foot"], p[side + "foot"])
            self.assertEqual(p, rig3d.preset(i))

    def test_sparse_states_and_round_trip(self):
        p = rig3d.preset(4)
        initial = dict(torso=112, head=130, neck=75, upper_arm=77, hand=115, hips=127)
        desired = dict(shoulders=115, neck=121, forearm=113, shin=85, foot=128)
        a = proportions.resize(p, {}, initial, False)
        b = proportions.resize(a, initial, desired, False)
        self.check_lengths(a, b, initial, desired, free=True)
        for pair, anchor in (("shoulder", "neck"), ("hip", "pelvis")):
            def relative_midpoint(points):
                left, right = (segment(points, anchor, side + pair) for side in SIDES)
                return tuple((x + y) / 2 for x, y in zip(left, right))
            self.assertLess(dist(relative_midpoint(a), relative_midpoint(b)), 1e-6)
        restored = proportions.resize(b, desired, {}, False)
        for key in p:
            self.assertLess(dist(p[key], restored[key]), 1e-6, key)

    def test_leg_length_moves_the_pelvis(self):
        for p in (rig3d.preset(), rig3d.move(rig3d.preset(), "pelvis", 300, 520, 0, pin_feet=True)):
            for pct in (65, 125):
                shape = dict(thigh=pct, shin=pct)
                q = proportions.resize(p, {}, shape)
                self.check_lengths(p, q, {}, shape)
                self.assertLess((q["pelvis"][1] - p["pelvis"][1]) * (pct - 100), 0)
                for side in SIDES:
                    a, b = side + "hip", side + "ankle"
                    self.assertAlmostEqual(dist(p[a], p[b]) * pct / 100, dist(q[a], q[b]), delta=1e-6)
                    self.assertGreater(q[side + "knee"][2], 0)
                restored = proportions.resize(q, shape, {})
                self.assertLess(max(dist(p[k], restored[k]) for k in p), 1e-6)

    def test_repeated_adjustment_without_drift(self):
        for i, pose in enumerate(rig3d.PRESETS):
            p = rig3d.preset(i)
            for key in ("hips", "thigh", "shin"):
                with self.subTest(pose=pose, control=key):
                    current = p
                    for _ in range(12):
                        adjusted = proportions.resize(current, {}, {key: 115})
                        self.assertIsNotNone(adjusted)
                        current = proportions.resize(adjusted, {key: 115}, {})
                        self.assertIsNotNone(current)
                    self.assertLess(max(dist(p[k], current[k]) for k in p), 1e-6)

    def test_hand_supports(self):
        for hands in (SIDES, ("l_",), ("r_",)):
            p, _ = rig3d.on_table(rig3d.preset(), hands)
            change = dict(upper_arm=120, forearm=125, thigh=115, shin=110, shoulders=112)
            q = proportions.resize(p, {}, change, pin_hands=hands)
            self.check_lengths(p, q, {}, change)
            for side in SIDES:
                self.assertEqual(q[side + "ankle"], p[side + "ankle"])
                if side in hands:
                    for part in ("wrist", "hand"):
                        self.assertEqual(q[side + part], p[side + part])
                    self.assertNotEqual(q[side + "elbow"], p[side + "elbow"])
                else:
                    self.assertNotEqual(q[side + "wrist"], p[side + "wrist"])
            self.assertIsNone(proportions.resize(p, {}, {"upper_arm": 60, "forearm": 60},
                                                 pin_hands=hands))
            resized = proportions.resize(p, {}, {"hand": 130}, pin_hands=hands)
            for side in hands:
                self.assertEqual(resized[side + "wrist"], p[side + "wrist"])
                self.assertEqual(resized[side + "hand"][1], p[side + "hand"][1])
            self.check_lengths(p, resized, {}, {"hand": 130}, free=True)

    def test_impossible_spans_and_limits(self):
        p = rig3d.preset()
        sideways = rig3d.move(p, "l_ankle", -90, 416, 0)
        self.assertIsNone(proportions.resize(sideways, {}, {"thigh": 60, "shin": 60}))
        high = rig3d.move(p, "pelvis", 300, 128, 0)
        self.assertIsNone(proportions.resize(high, {}, {"head": 180}))
        for invalid in (None, True, 0, 59, 181, float("nan"), "100"):
            self.assertIsNone(proportions.resize(p, {}, {"head": invalid}))
        self.assertIsNone(proportions.resize(p, {"hand": 0}, {}))
        self.assertIsNone(proportions.resize(dict(p, neck=(0, 0, float("inf"))), {}, {}))

    def test_unchanged_and_degenerate(self):
        p = rig3d.preset()
        q = proportions.resize(p, {}, {"chest": 125, "waist": 120, "arm_width": 70, "leg_width": 130})
        self.assertIsNot(p, q)
        self.assertEqual(p, q)
        collapsed = {k: [300, 420, 0] for k in p}
        before = deepcopy(collapsed)
        q = proportions.resize(collapsed, {}, {"thigh": 90, "forearm": 140}, pin_hands=SIDES)
        self.assertEqual(collapsed, before)
        self.assertEqual(q, {k: (300, 420, 0) for k in p})

    def test_combined_changes_after_articulation(self):
        rng = Random(35)
        for i in range(len(rig3d.PRESETS)):
            p = rig3d.preset(i)
            old = {}
            successes = 0
            for _ in range(32):
                change = {k: rng.randint(lo, hi) for k, (lo, hi) in proportions.LIMITS.items()}
                q = proportions.resize(p, old, change)
                if q is None:
                    continue
                self.check_lengths(p, q, old, change)
                for side in SIDES:
                    self.assertEqual(p[side + "ankle"], q[side + "ankle"])
                p = rig3d.move(q, "l_wrist", 210, 280, 70)
                old = change
                successes += 1
            self.assertGreater(successes, 0)


if __name__ == "__main__":
    unittest.main()
