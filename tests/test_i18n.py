"""Contrato de tradução. A movimentação e os identificadores não mudam."""
import ast
from pathlib import Path
import re
import unittest

if __package__:
    from .test_anatomy import real
else:
    from test_anatomy import real
from _geometry import anatomy, i18n, rig3d
from _geometry.translations import ENGLISH


class LanguageTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(i18n.set_language, i18n.current())

    def test_default_and_unknown_setting(self):
        self.assertEqual(i18n.DEFAULT, "en")
        for code in ("", "es", None, "en"):
            i18n.set_language(code)
            self.assertEqual(i18n.current(), "en")
            self.assertEqual(i18n.tr("Novo estudo"), "New study")
        i18n.set_language("pt_BR")
        self.assertEqual(i18n.tr("Novo estudo"), "Novo estudo")
        self.assertEqual(i18n.tr("Ágata • 01"), "Ágata • 01")
        self.assertEqual(i18n.variants("Meu traço"), ("Meu traço", "My drawing"))

    def test_translation_format_and_source(self):
        for key, value in ENGLISH.items():
            self.assertTrue(value.strip(), key)
            self.assertEqual(re.findall(r"%(?:s|d|%)", key), re.findall(r"%(?:s|d|%)", value), key)
            self.assertEqual(key.count("\n"), value.count("\n"), key)
        folder = Path(__file__).resolve().parents[1] / "tracoguia"
        for path in folder.glob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
                    continue
                if node.func.id not in ("tr", "variants") or not isinstance(node.args[0], ast.Constant):
                    continue
                self.assertIn(node.args[0].value, ENGLISH, (path.name, node.lineno))

    def test_all_joint_labels_and_movement(self):
        i18n.set_language("en")
        joints = {key: i18n.tr(text) for key, text in rig3d.LABELS.items()}
        self.assertEqual(len(set(joints.values())), 21)
        self.assertEqual(joints["r_ankle"], "Right ankle")
        self.assertEqual(joints["l_hand"], "Left hand")
        self.assertTrue(all(label in ENGLISH for label in rig3d.LABELS.values()))
        self.assertTrue(all(name in ENGLISH for name in rig3d.PRESETS))
        p = rig3d.preset()
        result = real(p, "r_ankle", (380, 430, 0), True)
        knee = anatomy.Limit("r_knee", "flexão")
        self.assertIn("Right knee", anatomy.hint(knee))
        self.assertIn("flexion", anatomy.hint(knee))
        i18n.set_language("pt_BR")
        self.assertIn("Joelho direito", anatomy.hint(knee))
        self.assertEqual(result, real(p, "r_ankle", (380, 430, 0), True))
