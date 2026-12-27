"""Testa o importador oficial em pasta temporária e compara o conteúdo extraído."""
import builtins
import importlib.util
import sys
import tempfile
from pathlib import Path

base = Path(__file__).resolve().parents[1]
source = Path(sys.argv[1]) / "share/krita/pykrita/plugin_importer/plugin_importer.py"
spec = importlib.util.spec_from_file_location("plugin_importer", source)
module = importlib.util.module_from_spec(spec)
builtins.i18n = str
spec.loader.exec_module(module)
(base / "local").mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(dir=base / "local") as tmp:
    plugin = module.PluginImporter(base / "dist/TracoGuia-0.13.0.zip", tmp, lambda _: False)
    assert [info["name"] for info in plugin.import_all()] == ["tracoguia"]
    extracted = Path(tmp) / "pykrita"
    expected = {p.relative_to(base) for p in (base / "tracoguia").glob("*.py")}
    assert expected == {p.relative_to(extracted) for p in extracted.rglob("*.py")}
    for f in extracted.rglob("*"):
        if f.is_file():
            assert f.read_bytes() == (base / f.relative_to(Path(tmp) / "pykrita")).read_bytes()
    plugin.archive.close()
print("PASS importação e conferência dos arquivos do ZIP")
