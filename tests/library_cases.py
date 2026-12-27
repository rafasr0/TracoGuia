"""Persistência da biblioteca em uma pasta de teste, sem tocar no perfil do artista."""

from copy import deepcopy
from pathlib import Path
import tempfile
from unicodedata import normalize
from unittest import TestCase

from tracoguia import guides, library, proportions, rig3d, scene3d


def test(log):
    check = TestCase()
    measures = {"head": 118, "forearm": 109, "waist": 88, "leg_width": 106}
    standing = proportions.resize(rig3d.preset(), {}, measures, pin_feet=False)
    supported, table = rig3d.on_table(standing, ("l_", "r_"))
    source = scene3d.model(dict(
        guides.default(), name="Figura da cena", points=supported, proportions=measures,
        base=2, fat=-18, muscle=34, scale=92, top=3, bottom=2,
        x=-247, y=42, z=178, turn=30, parts=guides.BODY + ["floor", "table"],
        pin_feet=False, pin_hands=["l_", "r_"], table=table, show_table=True,
    ))
    original = deepcopy(source)
    assert scene3d.valid(dict(models=[source], active=0), guides.valid)

    with tempfile.TemporaryDirectory(dir="local") as tmp:
        folder = Path(tmp) / "Meus modelos"
        folder.mkdir()
        lib = library.Library(folder)
        assert lib.items() == []
        first = lib.save("Zélia", source)
        second = lib.save("Bárbara", source)
        assert first != second and source == original
        for invalid in ("", "    ", "A" * 49, "Zélia", "ZÉLIA", normalize("NFD", "Zélia")):
            with check.assertRaises(ValueError):
                lib.save(invalid, source)

        # Uma nova instância precisa recuperar ambos sem depender da memória da primeira.
        lib = library.Library(folder)
        entries = lib.items()
        assert [(key, m["name"]) for key, m in entries] == [(second, "Bárbara"), (first, "Zélia")]
        assert lib.skipped == 0
        stored = dict(entries)[first]
        snapshot = deepcopy(stored)
        upright = library.instantiate(stored)
        posed = library.instantiate(stored, use_pose=True)
        assert upright["points"] == standing and posed["points"] == supported
        assert upright["points"] != posed["points"]
        for item in (upright, posed):
            assert scene3d.valid(dict(models=[item], active=0), guides.valid)
            assert item["name"] == "Zélia"
            for key in ("base", "fat", "muscle", "scale", "top", "bottom", "proportions"):
                assert item[key] == original[key], key
            assert all(item[k] == 0 for k in ("x", "y", "z", "turn"))
            assert not item.get("pin_hands") and item.get("pin_feet", True)
            assert "table" not in item and "show_table" not in item
            assert not {"floor", "table"}.intersection(item["parts"])
        posed["points"]["head"] = (0, 0, 0)
        posed["proportions"]["head"] = 60
        posed["parts"].clear()
        assert stored == snapshot and upright["points"] == standing
        assert upright["proportions"] == measures and upright["parts"]
        assert dict(lib.items())[first] == snapshot and source == original

        damaged = folder / (second + ".json")
        assert damaged.is_file()
        fragment = b'{"model":'
        damaged.write_bytes(fragment)
        assert lib.items() == [(first, snapshot)] and lib.skipped == 1
        with check.assertRaises(ValueError):
            lib.remove(second)
        # Mesmo um arquivo válido fora da biblioteca não pertence a esta instância.
        neighbor = Path(tmp) / (first + ".json")
        content = (folder / neighbor.name).read_bytes()
        neighbor.write_bytes(content)
        with check.assertRaises(ValueError):
            lib.remove("../" + first)
        lib.remove(first)
        assert not (folder / neighbor.name).exists()
        assert library.Library(folder).items() == []
        assert damaged.read_bytes() == fragment and neighbor.read_bytes() == content
    log("PASS biblioteca local, acentos, duplicatas, pose, proporções, roupa e remoção segura")
