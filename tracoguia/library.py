"""Bibliotecas locais de manequins e poses, com arquivos independentes."""

import json
import re
import stat
import unicodedata
from pathlib import Path
from uuid import uuid4

from PyQt5.QtCore import QIODevice, QLockFile, QSaveFile, QStandardPaths

from .i18n import tr
from . import guides, posture, previews, proportions, rig3d, scene3d


_MAX_BYTES = 64 * 1024
_ID = re.compile(r"[0-9a-f]{32}")
_FIELDS = ("points", "parts", "top", "bottom", "proportions", *scene3d.TRAITS)


def _name(value):
    if not isinstance(value, str):
        raise ValueError(tr("Digite um nome."))
    name = unicodedata.normalize("NFC", " ".join(value.split()))
    if not 1 <= len(name) <= 48 or not name.isprintable():
        raise ValueError(tr("Use um nome de 1 a 48 caracteres visíveis."))
    return name


def _key(name):
    return unicodedata.normalize("NFKC", name).casefold()


def _individual(model, name):
    """Seleciona por inclusão para não transportar a cena, referências ou apoios."""
    if not isinstance(model, dict) or not isinstance(model.get("parts"), list):
        raise ValueError(tr("Manequim inválido."))
    data = {k: model[k] for k in _FIELDS if k in model}
    data["name"] = _name(name)
    data["parts"] = [part for part in data["parts"] if part not in ("floor", "table")]
    # O piso provisório permite validar os pontos antes de calcular as solas.
    check = dict(data, x=0, y=0, z=0, turn=0, floor_level=0)
    if not scene3d.valid({"models": [check], "active": 0}, guides.valid):
        raise ValueError(tr("A pose ou as medidas do manequim são inválidas."))
    data["points"] = {key: tuple(v) for key, v in data["points"].items()}
    if "proportions" in data:
        data["proportions"] = dict(data["proportions"])
    return data


def instantiate(model, use_pose=False):
    """Cria um modelo independente na origem, com o piso recalculado pelas solas."""
    data = _individual(model, model.get("name") if isinstance(model, dict) else None)
    if not use_pose:
        points = proportions.resize(rig3d.preset(), {}, data.get("proportions", {}),
                                    pin_feet=False)
        if points is None:
            raise ValueError(tr("As medidas ultrapassam os limites da pose em pé. "
                             "Tente usar a pose salva."))
        data["points"] = points
    # Sem floor_level, model calcula ground_y com a largura de pé deste corpo.
    return scene3d.model(data)


class _Storage:
    """Arquivo JSON por item. As duas bibliotecas têm pastas e formatos distintos."""

    def __init__(self, folder=None):
        if folder is None:
            root = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
            if not root:
                raise OSError(tr("Não foi possível localizar a pasta de dados do Krita."))
            folder = Path(root) / "tracoguia" / self.directory
        self.folder = Path(folder)
        self.skipped = 0

    def _path(self, uid):
        if not isinstance(uid, str) or not _ID.fullmatch(uid):
            raise ValueError(tr("Identificador inválido."))
        return self.folder / (uid + ".json")

    def _read(self, path):
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_size > _MAX_BYTES:
            raise ValueError(tr("Arquivo inválido ou muito grande."))
        with path.open("rb") as stream:
            raw = stream.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            raise ValueError(tr("Arquivo muito grande."))
        try:
            entry = json.loads(raw.decode("utf-8"))
        except (ValueError, RecursionError) as exc:
            raise ValueError(tr("Não foi possível ler o arquivo da biblioteca.")) from exc
        if (not isinstance(entry, dict) or set(entry) != {"format", "version", self.key}
                or entry["format"] != self.format_id or type(entry["version"]) is not int
                or entry["version"] != 1):
            raise ValueError(tr("Formato de arquivo incompatível."))
        return self._decode(entry[self.key])

    def items(self):
        """Entradas inválidas continuam no disco e não bloqueiam a biblioteca."""
        self.skipped = 0
        result = []
        if not self.folder.exists():
            return result
        for path in self.folder.iterdir():
            if path.suffix.lower() != ".json":
                continue
            try:
                if self._path(path.stem).name != path.name:
                    raise ValueError(tr("Nome de arquivo inválido."))
                result.append((path.stem, self._read(path)))
            except (OSError, ValueError):
                self.skipped += 1
        return sorted(result, key=lambda pair: (_key(pair[1]["name"]), pair[0]))

    def save(self, name, model):
        data = self._encode(model, name)
        payload = json.dumps({"format": self.format_id, "version": 1, self.key: data},
                             ensure_ascii=False, allow_nan=False, indent=2).encode("utf-8")
        if len(payload) > _MAX_BYTES:
            raise ValueError(tr("O arquivo excede o tamanho permitido."))
        self.folder.mkdir(parents=True, exist_ok=True)
        # Inclui a verificação de duplicatas na mesma seção crítica da gravação.
        lock = QLockFile(str(self.folder / ".biblioteca.lock"))
        if not lock.tryLock(1000):
            raise OSError(tr("Não foi possível gravar na biblioteca. Tente novamente."))
        try:
            key = _key(data["name"])
            if any(_key(m["name"]) == key for _, m in self.items()):
                raise ValueError(tr("Já existe um item com esse nome. Escolha outro nome."))
            uid = uuid4().hex
            path = self._path(uid)
            if path.exists() or path.is_symlink():
                raise OSError(tr("Identificador indisponível. Tente salvar novamente."))
            target = QSaveFile(str(path))
            if not target.open(QIODevice.WriteOnly):
                raise OSError(target.errorString())
            if target.write(payload) != len(payload):
                target.cancelWriting()
                raise OSError(tr("Não foi possível gravar o arquivo completo."))
            if not target.commit():
                raise OSError(target.errorString())
            return uid
        finally:
            lock.unlock()

    def remove(self, uid):
        path = self._path(uid)
        # Revalide no momento da exclusão mesmo que a lista ainda esteja aberta.
        self._read(path)
        path.unlink()


class Library(_Storage):
    directory, key, format_id = "manequins", "model", "tracoguia.manequim"

    @staticmethod
    def _encode(model, name):
        return _individual(model, name)

    @staticmethod
    def _decode(data):
        if not isinstance(data, dict) or data.keys() - {*_FIELDS, "name"}:
            raise ValueError(tr("Dados de manequim incompatíveis."))
        return instantiate(data, use_pose=True)


class PoseLibrary(_Storage):
    directory, key, format_id = "poses", "pose", "tracoguia.pose"

    def _thumbnail_path(self, uid):
        path = self._path(uid)
        folder = self.folder / "miniaturas"
        # Não seguir uma pasta de cache redirecionada para fora da biblioteca.
        if folder.resolve() == self.folder.resolve() / folder.name:
            return folder / (path.stem + ".png")
        return None

    def thumbnail(self, uid, source, record=None):
        path = self._path(uid)
        try:
            if record is None:
                record = self._read(path)
            image_path = self._thumbnail_path(uid) if path.is_file() else None
            return previews.thumbnail(record["gesture"], source, image_path)
        except (OSError, ValueError, RuntimeError, ArithmeticError):
            # Uma miniatura ausente não deve invalidar uma pose já salva.
            return None

    def save(self, name, model):
        uid = super().save(name, model)
        self.thumbnail(uid, model)
        return uid

    def remove(self, uid):
        super().remove(uid)
        try:
            path = self._thumbnail_path(uid)
            if path is not None and not path.is_symlink():
                path.unlink(missing_ok=True)
        except (OSError, RuntimeError):
            pass

    @staticmethod
    def _encode(model, name):
        return {"name": _name(name), "gesture": posture.capture(model)}

    @staticmethod
    def _decode(data):
        if (not isinstance(data, dict) or set(data) != {"name", "gesture"}
                or not posture.valid(data["gesture"])):
            raise ValueError(tr("Dados da pose incompatíveis."))
        return {"name": _name(data["name"]), "gesture": data["gesture"]}
