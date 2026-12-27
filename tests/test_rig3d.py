"""Testes de geometria sem Qt nem Krita. Execute python -B tests/test_rig3d.py."""

from itertools import combinations
from math import dist
from pathlib import Path
import sys
from types import ModuleType
import unittest


# O __init__.py real registra o painel no Krita. Só precisamos da geometria.
package = ModuleType("_geometry")
package.__path__ = [str(Path(__file__).resolve().parents[1] / "tracoguia")]
sys.modules[package.__name__] = package
from _geometry import body3d, rig3d


SHOULDERS = ("neck", "chest", "l_shoulder", "r_shoulder")
HIPS = ("pelvis", "l_hip", "r_hip")
HANDS = ("l_", "r_")
LIMBS = tuple(tuple(side + name for name in chain)
              for side in ("l_", "r_")
              for chain in (("shoulder", "elbow", "wrist", "hand"),
                            ("hip", "knee", "ankle", "foot")))
BONDS = (tuple(combinations(SHOULDERS, 2)) + tuple(combinations(HIPS, 2))
         + (("head", "neck"), ("chest", "waist"), ("waist", "pelvis"))
         + tuple(pair for chain in LIMBS for pair in zip(chain, chain[1:])))
PIVOTS = {"head": "neck", "neck": "chest", "chest": "waist", "waist": "pelvis"}
for base, middle, end, tip in LIMBS:
    PIVOTS.update({base: "chest" if base.endswith("shoulder") else "pelvis",
                   middle: base, end: base, tip: end})

EXTREMES = ((-450, -550, -900), (1020, 1510, 850), (1100, -400, -850),
            (-310, 1410, 950), (300, 420, -500), (300, 420, 500))


def visual_neck(points):
    """Distância entre os centros dos dois anéis que formam o pescoço na malha."""
    parts = body3d.build(points, {"torso"})
    rings = next(part["rings"] for part in parts if part["name"] == "neck")
    centers = [tuple(sum(axis) / len(row) for axis in zip(*row)) for row in rings]
    return dist(centers[0], centers[-1])


class ArticulationTests(unittest.TestCase):
    def assert_bonds(self, original, moved):
        self.assertTrue(rig3d.valid(moved))
        for a, b in BONDS:
            self.assertAlmostEqual(dist(moved[a], moved[b]), dist(original[a], original[b]),
                                   delta=1e-5, msg=f"{a} — {b}")

    def assert_pinned(self, original, moved):
        self.assert_bonds(original, moved)
        for leg in (LIMBS[1], LIMBS[3]):
            for key in leg[2:]:
                self.assertLessEqual(dist(original[key], moved[key]), 1e-6, key)

    def assert_hands(self, original, moved, sides=HANDS):
        for side in sides:
            for part in ("wrist", "hand"):
                key = side + part
                self.assertLessEqual(dist(original[key], moved[key]), 1e-6, key)

    def test_table_contact_and_chest(self):
        for i, name in enumerate(rig3d.PRESETS):
            p = rig3d.preset(i)
            for sides in (HANDS, ("l_",), ("r_",)):
                with self.subTest(pose=name, hands=sides):
                    q, table = rig3d.on_table(p, sides)
                    self.assert_pinned(p, q)
                    for side in HANDS:
                        if side not in sides:
                            self.assert_hands(p, q, (side,))
                            continue
                        palm = body3d._hand(side, q[side + "wrist"], q[side + "hand"])
                        self.assertAlmostEqual(max(v[1] for row in palm["rings"] for v in row), table[1])
                    x, y, z = q["chest"]
                    lowered = rig3d.move(q, "chest", x, y + 60, z, pin_feet=True, pin_hands=sides)
                    self.assertAlmostEqual(lowered["chest"][1], y + 60)
                    self.assert_pinned(p, lowered)
                    self.assert_hands(q, lowered, sides)
                    for side in sides:
                        self.assertGreater(dist(q[side + "elbow"], lowered[side + "elbow"]), 5)

    def test_pinned_hands_bend_elbows(self):
        p = rig3d.preset()
        x, y, z = p["pelvis"]
        for feet in (False, True):
            with self.subTest(feet=feet):
                q = rig3d.move(p, "pelvis", x, y + 100, z, pin_feet=feet, pin_hands=HANDS)
                self.assertAlmostEqual(q["pelvis"][1], y + 100, delta=1e-5)
                self.assert_hands(p, q)
                if feet:
                    self.assert_pinned(p, q)
                else:
                    self.assert_bonds(p, q)
                    for leg in (LIMBS[1], LIMBS[3]):
                        self.assertAlmostEqual(q[leg[2]][1], p[leg[2]][1] + 100, delta=1e-5)
                for shoulder, elbow, wrist, _ in (LIMBS[0], LIMBS[2]):
                    # Menor distância ombro–pulso, com os dois ossos de mesmo tamanho.
                    self.assertLess(dist(q[shoulder], q[wrist]), dist(p[shoulder], p[wrist]) - 50)
                    self.assertGreater(dist(q[elbow], p[elbow]), 10)
                self.assertEqual(p, rig3d.preset())

    def test_one_hand_pinned(self):
        p = rig3d.preset()
        for side, other in (HANDS, HANDS[::-1]):
            with self.subTest(side=side):
                q = rig3d.move(p, "pelvis", 300, 493, 0, pin_feet=True, pin_hands=(side,))
                self.assert_pinned(p, q)
                self.assert_hands(p, q, (side,))
                for part in ("elbow", "wrist", "hand"):
                    x, y, z = p[other + part]
                    self.assertLessEqual(dist(q[other + part], (x, y + 80, z)), 1e-6)

    def test_pinned_hands_during_torso_rotation(self):
        p = rig3d.preset()
        # Deixar folga nos braços para que haja movimento real nos dois sentidos.
        bent = rig3d.move(p, "pelvis", 300, 483, 0, pin_feet=True, pin_hands=HANDS)
        for key in ("waist",) + SHOULDERS:
            with self.subTest(key=key):
                x, y, z = bent[key]
                q = rig3d.move(bent, key, x + 12, y + 8, z + 15,
                                pin_feet=True, pin_hands=HANDS)
                self.assertGreater(dist(q[key], bent[key]), 1)
                self.assert_pinned(p, q)
                self.assert_hands(p, q)

    def test_pinned_hands_extreme_drags(self):
        for i, name in enumerate(rig3d.PRESETS):
            p = rig3d.preset(i)
            for sides in (HANDS, ("l_",), ("r_",)):
                with self.subTest(pose=name, sides=sides):
                    current = p
                    for key in HIPS + ("waist",) + SHOULDERS:
                        for target in EXTREMES:
                            before = current.copy()
                            q = rig3d.move(current, key, *target, pin_feet=True, pin_hands=sides)
                            self.assertIsNot(current, q)
                            self.assertEqual(current, before)
                            self.assert_pinned(p, q)
                            self.assert_hands(p, q, sides)
                            current = q

    def test_direct_arm_drag_repositions_support(self):
        p = rig3d.preset()
        for side, other in (HANDS, HANDS[::-1]):
            for part in ("elbow", "wrist", "hand"):
                key = side + part
                with self.subTest(key=key):
                    x, y, z = p[key]
                    q = rig3d.move(p, key, x + 25, y - 30, z + 15,
                                    pin_feet=True, pin_hands=HANDS)
                    self.assertGreater(dist(p[key], q[key]), 5)
                    self.assert_pinned(p, q)
                    self.assert_hands(p, q, (other,))
                    # A próxima mudança do tronco deve usar o novo apoio.
                    moved = rig3d.move(q, "pelvis", 300, 440, 0, pin_feet=True, pin_hands=HANDS)
                    self.assert_hands(q, moved)
                    self.assert_pinned(p, moved)

    def test_hand_pins_disabled_or_free(self):
        p = rig3d.preset()
        legacy = rig3d.move(p, "pelvis", 300, 513, 0, pin_feet=True)
        self.assertEqual(legacy, rig3d.move(p, "pelvis", 300, 513, 0, pin_feet=True, pin_hands=()))
        for side in HANDS:
            for part in ("wrist", "hand"):
                key = side + part
                self.assertEqual(legacy[key][1], p[key][1] + 100)
        for key in rig3d.LABELS:
            with self.subTest(key=key):
                target = (420, 360, 71)
                q = rig3d.move(p, key, *target, locked=False, pin_feet=True, pin_hands=HANDS)
                self.assertEqual(q, {**p, key: target})

    def test_squat_keeps_both_feet_in_place(self):
        p = rig3d.preset()
        x, y, z = p["pelvis"]
        q = rig3d.move(p, "pelvis", x, y + 100, z, locked=True, pin_feet=True)
        self.assert_pinned(p, q)
        self.assertAlmostEqual(q["pelvis"][1], y + 100, delta=1e-5)
        for hip, knee, ankle, _ in (LIMBS[1], LIMBS[3]):
            # A flexão aproxima quadril e tornozelo, levando os joelhos para +Z.
            self.assertLess(dist(q[hip], q[ankle]), dist(p[hip], p[ankle]) - 50)
            self.assertGreater(q[knee][2], p[knee][2] + 20, knee)
        self.assertEqual(p, rig3d.preset())

    def test_repeated_squat_and_return(self):
        p = rig3d.preset()
        x, y, z = p["pelvis"]
        current = p
        for _ in range(5):
            for dy in (25, 55, 100, 55, 25, 0):
                current = rig3d.move(current, "pelvis", x, y + dy, z,
                                      locked=True, pin_feet=True)
                self.assert_pinned(p, current)
                self.assertAlmostEqual(current["pelvis"][1], y + dy, delta=1e-5)
                for knee in ("l_knee", "r_knee"):
                    self.assertGreater(current[knee][2], 0, knee)

    def test_pinned_side_hip_moves(self):
        neutral = rig3d.preset()
        # Começar agachado deixa folga para levantar o lado oposto da bacia.
        p = rig3d.move(neutral, "pelvis", 300, 513, 0, locked=True, pin_feet=True)
        for key in ("l_hip", "r_hip"):
            with self.subTest(key=key):
                x, y, z = p[key]
                q = rig3d.move(p, key, x, y + 18, z, locked=True, pin_feet=True)
                self.assert_pinned(neutral, q)
                self.assertGreater(q[key][1], y + 1)

    def test_pinned_extreme_drags(self):
        for i, name in enumerate(rig3d.PRESETS):
            p = rig3d.preset(i)
            for key in HIPS:
                with self.subTest(pose=name, key=key):
                    current = p
                    for target in EXTREMES * 2:
                        before = current.copy()
                        q = rig3d.move(current, key, *target, locked=True, pin_feet=True)
                        self.assertIsNot(current, q)
                        self.assertEqual(current, before)
                        self.assert_pinned(p, q)
                        current = q

    def test_feet_unpinned_and_free_mode(self):
        p = rig3d.preset()
        x, y, z = p["pelvis"]
        q = rig3d.move(p, "pelvis", x, y + 100, z, locked=True, pin_feet=False)
        self.assertEqual(q, {k: (a, b + 100, c) for k, (a, b, c) in p.items()})
        for key in ("l_hip", "r_hip"):
            x, y, z = p[key]
            q = rig3d.move(p, key, x, y + 18, z, locked=True, pin_feet=False)
            self.assert_bonds(p, q)
            for leg in (LIMBS[1], LIMBS[3]):
                self.assertGreater(dist(p[leg[2]], q[leg[2]]), 1)
        for key in HIPS:
            x, y, z = p[key]
            target = (x + 12, y + 100, z + 6)
            for pin in (False, True):
                q = rig3d.move(p, key, *target, locked=False, pin_feet=pin)
                self.assertEqual(q, {**p, key: target})

    def test_neck_elasticity(self):
        p = rig3d.preset()
        q = rig3d.move(p, "neck", 455, 50, 4, locked=True)
        self.assertAlmostEqual(visual_neck(q), visual_neck(p), delta=1e-5)
        self.assert_bonds(p, q)
        self.assertNotEqual(p["neck"], q["neck"])
        self.assertNotEqual(p["l_shoulder"], q["l_shoulder"])
        for key in ("chest", "waist", "pelvis") + LIMBS[1] + LIMBS[3]:
            self.assertEqual(p[key], q[key], key)

    def test_upper_body_rotates_together(self):
        # A rigidez do conjunto exige verificar também vínculos não consecutivos.
        upper = ("head", "neck", "chest") + LIMBS[0] + LIMBS[2]
        for i, name in enumerate(rig3d.PRESETS):
            p = rig3d.preset(i)
            for target in ((455, 50, 4), (65, 105, -160), (355, 145, 330)):
                with self.subTest(pose=name, target=target):
                    q = rig3d.move(p, "neck", *target)
                    self.assertAlmostEqual(visual_neck(q), visual_neck(p), delta=1e-5)
                    self.assertNotEqual(q["neck"], p["neck"])
                    for a, b in combinations(upper, 2):
                        self.assertAlmostEqual(dist(q[a], q[b]), dist(p[a], p[b]),
                                               delta=1e-5, msg=f"{a} — {b}")

    def test_repeated_extreme_drags(self):
        self.assertEqual(len(rig3d.PRESETS), 5)
        self.assertEqual(len(rig3d.LABELS), 21)
        for i, name in enumerate(rig3d.PRESETS):
            original = rig3d.preset(i)
            self.assertTrue(rig3d.valid(original))
            # Comparar com o molde inicial também detecta erros acumulados.
            for key in rig3d.LABELS:
                with self.subTest(pose=name, key=key):
                    current = original
                    for target in EXTREMES * 2:
                        before = current.copy()
                        moved = rig3d.move(current, key, *target, locked=True)
                        self.assertIsNot(current, moved)
                        self.assertEqual(current, before)
                        self.assert_bonds(original, moved)
                        current = moved

    def test_on_pivot_and_opposite(self):
        for i, name in enumerate(rig3d.PRESETS):
            p = rig3d.preset(i)
            for key, anchor in PIVOTS.items():
                with self.subTest(pose=name, key=key):
                    pivot = p[anchor]
                    opposite = tuple(2 * a - b for a, b in zip(pivot, p[key]))
                    self.assert_bonds(p, rig3d.move(p, key, *pivot))
                    self.assert_bonds(p, rig3d.move(p, key, *opposite))
                    # Uma pose em modo Livre pode chegar ao Articulado já degenerada.
                    collapsed = {**p, key: pivot}
                    self.assert_bonds(collapsed, rig3d.move(collapsed, key, *opposite))

    def test_restored_proportions(self):
        from random import Random
        rng = Random(381)
        neutral = rig3d.preset()
        self.assertEqual(rig3d.restore(neutral), neutral)
        collapsed = {key: (300, 420, 0) for key in neutral}
        self.assert_bonds(neutral, rig3d.restore(collapsed))
        for i in range(60):
            damaged = {key: tuple(rng.uniform(lo, hi) for lo, hi in rig3d._LIMITS)
                       for key in neutral}
            with self.subTest(i=i):
                q = rig3d.restore(damaged)
                self.assert_bonds(neutral, q)
                for v, lower in zip(rig3d._posture(q), rig3d._COSINES):
                    self.assertGreaterEqual(v, lower - 1e-6)

    def test_free_moves_only_selected_point(self):
        for i, name in enumerate(rig3d.PRESETS):
            p = rig3d.preset(i)
            for key in rig3d.LABELS:
                with self.subTest(pose=name, key=key):
                    target = (455, 50, 4)
                    moved = rig3d.move(p, key, *target, locked=False)
                    self.assertEqual(moved, {**p, key: target})
                    self.assertEqual(p, rig3d.preset(i))
                    self.assertTrue(rig3d.valid(moved))


if __name__ == "__main__":
    unittest.main()
