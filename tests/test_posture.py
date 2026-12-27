"""Transferência de poses sem depender do Krita ou de uma malha de referência."""
from copy import deepcopy
from itertools import combinations
from math import dist
import unittest

if __package__:
    from .test_rig3d import rig3d
else:
    from test_rig3d import rig3d
from _geometry import proportions, posture, body3d


SIZES = (dict(head=158, shoulders=78, torso=89, hips=114, upper_arm=77, forearm=75,
              thigh=90, shin=85, foot=84, hand=125, neck=90),
         dict(head=76, shoulders=123, torso=110, hips=110, upper_arm=121, forearm=114,
              thigh=119, shin=108, foot=123, hand=112, neck=125))


def lengths(p):
    edges = [("head", "neck"), ("waist", "pelvis"), ("chest", "waist")]
    for chain in rig3d._CHAINS:
        edges.extend(zip(chain, chain[1:]))
    edges.extend(combinations(("l_shoulder", "r_shoulder", "neck", "chest"), 2))
    edges.extend(combinations(("l_hip", "r_hip", "pelvis"), 2))
    return {(a, b): dist(p[a], p[b]) for a, b in edges}


def model(index, sizes):
    current = proportions.resize(rig3d.preset(index), {}, sizes, pin_feet=False)
    return dict(points=current, proportions=sizes, floor_level=803., x=-420, y=45, z=290,
                turn=103, scale=125, base=2, fat=-30, muscle=91, top=5, bottom=0, name="Mika")


class PostureTests(unittest.TestCase):
    def assertLengths(self, original, retargeted):
        dims = lengths(retargeted)
        self.assertTrue(rig3d.valid(retargeted))
        for edge, expected in lengths(original).items():
            self.assertAlmostEqual(expected, dims[edge], delta=1e-6, msg=edge)

    def test_round_trip(self):
        for i in range(5):
            for sizes in ({}, *SIZES):
                with self.subTest(pose=i, sizes=sizes):
                    current = model(i, sizes)
                    current["floor_level"] = max(posture.soles(current["points"], sizes))
                    pose = posture.capture(current)
                    self.assertTrue(posture.valid(pose))
                    points, level = posture.transfer(pose, current)
                    for k in points:
                        self.assertLess(dist(points[k], current["points"][k]), 1e-5, k)
                    self.assertAlmostEqual(level, current["floor_level"])

    def test_only_directions_and_contacts(self):
        source = model(4, SIZES[0])
        clip = posture.capture(source)
        self.assertEqual(set(clip), {"bones", "chest", "hips", "both_feet"})
        self.assertIs(type(clip["both_feet"]), bool)
        for vector in list(clip["bones"].values()) + list(clip["chest"]) + list(clip["hips"]):
            self.assertAlmostEqual(dist(vector, (0,0,0)), 1)
        for field, bad in (("hips", ()), ("chest", ((1,0,0), (1,0,0))),
                           ("bones", None), ("both_feet", 1), ("base", 1)):
            self.assertFalse(posture.valid(dict(clip, **{field: bad})))
        for value in ((0,0,0), (True,0,0), (0,1), (float("nan"),0,0), "a"):
            self.assertFalse(posture.valid(dict(clip, bones=dict(clip["bones"], head=value))))
        broken = deepcopy(source)
        broken["points"]["head"] = broken["points"]["neck"]
        with self.assertRaises(ValueError):
            posture.capture(broken)

    def test_different_actors(self):
        for source_index in range(5):
            for dest_index in range(5):
                for index in range(2):
                    with self.subTest(pose=source_index, target=dest_index, body=index):
                        a = model(source_index, SIZES[index])
                        b = model(dest_index, SIZES[1-index])
                        original = deepcopy(b)
                        clip = posture.capture(a)
                        points, level = posture.transfer(clip, b)
                        self.assertEqual(b, original)
                        self.assertLengths(b["points"], points)
                        self.assertAlmostEqual(max(posture.soles(points, b["proportions"])), level, delta=1e-6)
                        for root, joint, end, tip in rig3d._CHAINS:
                            if root.endswith("shoulder"):
                                for u, v in ((root, joint), (joint, end), (end, tip)):
                                    direction = body3d.unit(body3d.sub(points[v], points[u]))
                                    expected = body3d.unit(body3d.sub(a["points"][v], a["points"][u]))
                                    self.assertLess(dist(direction, expected), 1e-7)

    def test_asymmetric_and_already_articulated(self):
        a = model(0, {})
        a["points"] = rig3d.move(a["points"], "pelvis", 294, 532, -37, pin_feet=True)
        a["points"] = rig3d.move(a["points"], "neck", 267, 270, 35)
        b = model(0, SIZES[1])
        b["points"] = rig3d.move(b["points"], "r_wrist", 587, 331, 20, locked=False)
        b["points"] = rig3d.move(b["points"], "r_shoulder", 398, 227, 19)
        clip = posture.capture(a)
        points, level = posture.transfer(clip, b)
        self.assertLengths(b["points"], points)
        self.assertTrue(clip["both_feet"])
        for y in posture.soles(points, b["proportions"]):
            self.assertAlmostEqual(y, level, delta=1e-6)
        self.assertEqual(points["pelvis"][0], b["points"]["pelvis"][0])
        self.assertGreater(points["pelvis"][1], b["points"]["pelvis"][1]+50)


if __name__ == "__main__":
    unittest.main()
