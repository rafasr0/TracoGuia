"""Marca a camada de desenho no modelo criado em lote, onde não há seleção de janela."""
import sys
from pathlib import Path
from zipfile import ZipFile

root = Path(__file__).resolve().parents[1]
examples = {
    "--apoios": "Quatro apoios.kra",
    "--joelhos": "De joelhos.kra",
    "--chute": "Chute.kra",
    "--cruzados": "Braços cruzados.kra", "--poses": "Poses compartilhadas.kra",
    "--cotovelo": "Cotovelo fixo.kra", "--proporcoes": "Proporções.kra",
    "--corpos": "Tipos de corpo.kra", "--3d": "Cena 3D.kra",
    "--cena": "Cena em quatro figuras.kra", "--mesa": "Apoio na mesa.kra",
    "--agachamento": "Agachamento.kra",
}
filename = examples.get(sys.argv[1] if len(sys.argv) > 1 else "", "Pose 3D.kra")
with ZipFile(root / "local" / filename) as src, ZipFile(root / "dist" / filename, "x") as dst:
    for item in src.infolist():
        data = src.read(item)
        if item.filename == "maindoc.xml":
            name = 'name="Meu traço"'.encode()
            assert data.count(name) == 1 and b'selected="true"' not in data
            data = data.replace(name, name + b' selected="true"')
        dst.writestr(item, data)
