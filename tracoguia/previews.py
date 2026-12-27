"""Renderização das prévias da galeria e miniaturas descartáveis das poses."""
from hashlib import sha256
import json
import stat

from PyQt5.QtCore import QIODevice, QSaveFile, QSize
from PyQt5.QtGui import QColor, QImage, QImageReader, QPainter

from . import body3d, clothes3d, guides, posture, scene3d

PAPER = "#fcfbf7"
THUMB_SIZE = QSize(244, 202)
THUMB_ANGLE = (40, 10)
_CACHE_VERSION = 1


def render(models, index, angles, size, floor=True):
    """Isole a figura na projeção original, sem cortar o rosto ou as extremidades."""
    view = scene3d.View(models, *angles)
    model, camera = models[index], view.views[index]
    t = camera.transform
    mesh = body3d.build(model["points"], shape=t.shape, proportions=t.proportions)
    if model["top"] or model["bottom"]:
        mesh += clothes3d.build(model["points"], model["top"], model["bottom"], t.shape, t.proportions)
    projected = [camera.project(p) for part in mesh for ring in part["rings"] for p in ring]
    xs, ys, _ = zip(*projected)
    left, right, top, bottom = min(xs), max(xs), min(ys), max(ys)
    w, h = size.width(), size.height()
    scale = .89 * min(w / max(1., right-left), h / max(1., bottom-top))
    image = QImage(size, QImage.Format_RGB32)
    if image.isNull():
        raise ValueError("QImage")
    image.fill(QColor(PAPER))
    p = QPainter(image)
    try:
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(w/2, h/2)
        p.scale(scale, scale)
        p.translate(-(left+right)/2, -(top+bottom)/2)
        view.paint(p, models, True, False, floor, indices=(index,))
    finally:
        p.end()
    return image


def local_model(source, points, level):
    # As vistas de comparação são relativas ao corpo, independente da posição
    # e rotação na cena. Não incluir a mesa, que sai ao aplicar a pose.
    model = dict(source, points=points, floor_level=level, x=0, y=0, z=0, turn=0, scale=100)
    model.pop("table", None)
    return model


def _cached(path, signature):
    try:
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or not 33 <= info.st_size <= 512 * 1024:
            return None
        reader = QImageReader(str(path), b"png")
        reader.setAutoDetectImageFormat(False)
        if reader.size() == THUMB_SIZE:
            image = reader.read()
            if not image.isNull() and image.text("TracoGuia") == signature:
                return image
    except OSError:
        pass
    return None


def _put(path, image):
    try:
        path.parent.mkdir(exist_ok=True)
        if path.is_symlink() or (path.exists() and not path.is_file()):
            return
        output = QSaveFile(str(path))
        if output.open(QIODevice.WriteOnly):
            if image.save(output, "PNG"):
                output.commit()
            else:
                output.cancelWriting()
    except OSError:
        # Biblioteca somente leitura ou cheia. A prévia em memória continua útil.
        pass


def thumbnail(gesture, source, path=None):
    """A mesma orientação para cada item. Refaça a miniatura se o corpo mudar."""
    try:
        points, level = posture.transfer(gesture, source)
    except ValueError:
        # Uma pose pode não caber no personagem selecionado. Mantenha o
        # gesto identificável na lista para usá-lo em outro personagem.
        source = scene3d.model(guides.default())
        points, level = posture.transfer(gesture, source)
    model = local_model(source, points, level)
    model.update(top=0, bottom=0)
    if path is not None:
        # Ignore o nome, a câmera, a posição na cena e erros de arredondamento
        # nos segmentos. Não gravar dados do desenho ou do personagem no PNG.
        coords = {k: [round(n, 4) for n in xyz] for k, xyz in points.items()}
        shape = [model.get(k, 0) for k in ("base", "fat", "muscle")]
        key = [_CACHE_VERSION, coords, round(level, 4), shape, model.get("proportions", {})]
        signature = sha256(json.dumps(key, sort_keys=True).encode("ascii")).hexdigest()
        hit = _cached(path, signature)
        if hit is not None:
            return hit
    image = render([model], 0, THUMB_ANGLE, THUMB_SIZE)
    if path is not None:
        image.setText("TracoGuia", signature)
        _put(path, image)
    return image
