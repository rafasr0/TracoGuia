"""Guias em uma camada RGBA independente. Nunca usa a camada ativa como destino."""
import json
import zlib

from PyQt5.QtCore import Qt, QUuid, QByteArray
from PyQt5.QtGui import QImage, QPainter

from .i18n import tr, variants
from . import guides

META = "tracoguia-v1"
GUIDE = "Traço Guia · construção"
INK = "Meu traço"
SCENE = "tracoguia-cena-v1"
LESSON = "tracoguia-quatro-figuras-v1"


def ink_name(doc):
    """Uma troca de idioma nunca renomeia as camadas de um desenho aberto."""
    found = lookup(doc)
    if found:
        for guide, ink in zip(variants(GUIDE), variants(INK)):
            if found[0].name() == guide:
                return ink
    return tr(INK)


def lookup(doc):
    if not doc or META not in doc.annotationTypes():
        return None
    try:
        state = json.loads(bytes(doc.annotation(META)).decode("utf-8"))
        uid = QUuid(state["id"])
        if uid.isNull() or not all(k in state for k in ("size", "pixels")):
            return None
        if "config" not in state:
            # Arquivos da versão 0.1 mantêm a guia original de busto.
            state["config"] = {k: state[k] for k in ("angle", "strap", "mirror")}
        if not guides.valid(state["config"]):
            return None
        node = doc.nodeByUniqueID(uid)
        if node and node.type() == "paintlayer" and node.name() in variants(GUIDE):
            return node, state
    except (ValueError, KeyError, TypeError, OverflowError):
        pass
    return None


def _validate(doc):
    if not doc or (doc.colorModel(), doc.colorDepth()) != ("RGBA", "U8"):
        raise ValueError(tr("Use um documento RGB/Alfa de 8 bits ou crie um novo estudo."))
    if min(doc.width(), doc.height()) < 64 or doc.width() * doc.height() > 16000000:
        raise ValueError(tr("Use pelo menos 64 px de cada lado e até 16 milhões de pixels."))
    return doc.width(), doc.height()


def render(width, height, config):
    if not guides.valid(config):
        raise ValueError(tr("A pose é inválida. Escolha uma pose inicial."))
    image = QImage(width, height, QImage.Format_ARGB32)
    if image.isNull():
        raise ValueError(tr("Memória insuficiente para a guia."))
    image.fill(Qt.transparent)
    painter = QPainter(image)
    try:
        painter.setRenderHint(QPainter.Antialiasing)
        pw, ph = guides.dimensions(config)
        scale = min(width / pw, height / ph) * .97
        painter.translate((width - pw * scale) / 2, (height - ph * scale) / 2)
        painter.scale(scale, scale)
        guides.paint(painter, config)
    finally:
        painter.end()
    return image


def _write(doc, node, image, config, opacity):
    w, h = image.width(), image.height()
    if (node.colorModel(), node.colorDepth()) != ("RGBA", "U8"):
        raise ValueError(tr("A camada da guia precisa estar em RGB/Alfa de 8 bits."))
    # Em Windows o ARGB32 é armazenado como BGRA, igual ao RGBA/U8 do Krita.
    pixels = image.constBits().asstring(w * h * 4)
    if not node.setPixelData(pixels, 0, 0, w, h):
        raise ValueError(tr("O Krita não conseguiu preencher a camada de construção."))
    node.setLocked(True)
    node.setOpacity(round(opacity * 255 / 100))
    state = dict(id=node.uniqueId().toString(), config=config, size=[w, h], pixels=zlib.crc32(pixels))
    doc.setAnnotation(META, "Traço Guia", QByteArray(json.dumps(state).encode("utf-8")))
    doc.setModified(True)
    doc.refreshProjection()


def attach(doc, config, opacity):
    w, h = _validate(doc)
    if lookup(doc):
        raise ValueError(tr("Já existe uma guia neste desenho."))
    image = render(w, h, config)
    guide = doc.createNode(tr(GUIDE), "paintlayer")
    ink = doc.createNode(tr(INK), "paintlayer")
    if not guide or not ink:
        raise ValueError(tr("Não foi possível criar as camadas de estudo."))
    root = doc.rootNode()
    if not root.addChildNode(guide, None):
        raise ValueError(tr("Não foi possível inserir a guia."))
    _write(doc, guide, image, config, opacity)
    if not root.addChildNode(ink, guide):
        raise ValueError(tr("Adicione uma camada de pintura acima da guia para desenhar."))
    doc.setActiveNode(ink)
    doc.refreshProjection()
    return guide, ink


def update(doc, config, opacity):
    w, h = _validate(doc)
    found = lookup(doc)
    if not found:
        raise ValueError(tr("Adicione uma guia a este desenho."))
    guide, state = found
    if not guide.locked() or state["size"] != [w, h]:
        raise ValueError(tr("Guia desbloqueada ou tela redimensionada. Renomeie a guia para iniciar outra."))
    if json.loads(json.dumps(config)) != state["config"]:
        doc.waitForDone()
        if zlib.crc32(guide.pixelData(0, 0, w, h)) != state["pixels"]:
            raise ValueError(tr("A guia foi editada e foi preservada. Renomeie a camada para criar outra."))
        _write(doc, guide, render(w, h, config), config, opacity)
    else:
        guide.setOpacity(round(opacity * 255 / 100))
        doc.setModified(True)
        doc.refreshProjection()


def visibility(doc, visible):
    found = lookup(doc)
    if not found:
        raise ValueError(tr("Nenhuma guia neste desenho."))
    found[0].setVisible(visible)
    doc.setModified(True)
    doc.refreshProjection()


def scene_group(doc, guide=None):
    """O identificador evita reaproveitar uma pasta do usuário com o mesmo nome."""
    if SCENE in doc.annotationTypes():
        uid = QUuid(bytes(doc.annotation(SCENE)).decode("ascii", "ignore"))
        group = None if uid.isNull() else doc.nodeByUniqueID(uid)
        if group and group.type() == "grouplayer":
            return group
    if guide is None:
        return None
    group = doc.createGroupLayer(tr("Guias da cena"))
    parent = guide.parentNode()
    neighbors = parent.childNodes()
    pos = next((i for i, n in enumerate(neighbors) if n.uniqueId() == guide.uniqueId()), 0)
    below = neighbors[pos - 1] if pos else guide
    if not group or not parent.addChildNode(group, below):
        raise ValueError(tr("Não foi possível criar o grupo de guias."))
    doc.setAnnotation(SCENE, tr("Guias da cena"), QByteArray(group.uniqueId().toString().encode("ascii")))
    return group


def save_pose(doc):
    """Guarda uma cópia 2D para transformar no Krita sem mover a guia original."""
    found = lookup(doc)
    if not found:
        raise ValueError(tr("Crie um estudo ou use a tela atual."))
    guide, state = found
    w, h = _validate(doc)
    if not guide.visible() or not guide.locked() or state["size"] != [w, h]:
        raise ValueError(tr("Mostre a guia e mantenha a camada de construção bloqueada."))
    doc.waitForDone()
    pixels = guide.pixelData(0, 0, w, h)
    if zlib.crc32(pixels) != state["pixels"]:
        raise ValueError(tr("A guia foi editada. A camada foi preservada."))
    if guide.bounds().isEmpty():
        raise ValueError(tr("Escolha pelo menos um traço para guardar."))
    group = scene_group(doc, guide)
    if group.locked() or not group.visible():
        raise ValueError(tr("Mostre e desbloqueie o grupo %s.") % group.name())
    names = {n.name() for n in group.childNodes()}
    number = 1
    while "Pose %02d" % number in names:
        number += 1
    node = doc.createNode("Pose %02d" % number, "paintlayer")
    if not node or not node.setPixelData(pixels, 0, 0, w, h):
        raise ValueError(tr("Não foi possível copiar a pose."))
    node.setOpacity(guide.opacity())
    if not group.addChildNode(node, None):
        raise ValueError(tr("Não foi possível adicionar a pose à cena."))
    guide.setVisible(False)
    doc.setActiveNode(node)
    doc.setModified(True)
    doc.refreshProjection()
    return node


def lesson_layers(doc):
    """Somente as cinco guias do exercício, sem incluir camadas do artista."""
    if not doc or LESSON not in doc.annotationTypes():
        return []
    group = scene_group(doc)
    if not group:
        return []
    ids = bytes(doc.annotation(LESSON)).decode("ascii", "ignore").splitlines()
    if len(ids) != 5 or len(set(ids)) != 5:
        return []
    children = {n.uniqueId().toString(): n for n in group.childNodes() if n.type() == "paintlayer"}
    if not all(uid in children for uid in ids):
        return []
    return [children[uid] for uid in ids]
