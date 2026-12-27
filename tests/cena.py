"""Estudo por planos. Todas as medidas estão em unidades de uma prancha de 1024."""

from math import atan2, degrees, hypot

from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QColor, QImage, QPainter, QPainterPath, QPen


class Construction:
    def __init__(self, p, color, weight):
        self.p = p
        self.color = color
        self.weight = weight

    def path(self, a, *segments, style='line'):
        curve = QPainterPath(QPointF(*a))
        for step in segments:
            if len(step) == 2:
                curve.lineTo(*step)
            elif len(step) == 4:
                curve.quadTo(*step)
            else:
                curve.cubicTo(*step)
        self.paint(curve, style)

    def paint(self, curve, style):
        tint = QColor(self.color)
        if style in ('body', 'joint'):
            self.p.fillPath(curve, QColor(255, 253, 249, 244 if style == 'body' else 150))
        tint.setAlpha({'axis': 139, 'soft': 96, 'joint': 171}.get(style, 232))
        w = self.weight * {'soft': .62, 'axis': .69, 'joint': .78}.get(style, 1)
        pen = QPen(tint, w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        if style == 'axis':
            pen.setDashPattern([5, 3.7])
        self.p.strokePath(curve, pen)

    def oval(self, x, y, rx, ry, tilt=0, style='soft'):
        self.p.save()
        self.p.translate(x, y)
        self.p.rotate(tilt)
        shape = QPainterPath()
        shape.addEllipse(QPointF(), rx, ry)
        self.paint(shape, style)
        self.p.restore()

    def tube(self, a, b, start, end, fullness=.12):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = hypot(dx, dy)
        self.p.save()
        self.p.translate(*a)
        self.p.rotate(degrees(atan2(-dx, dy)))
        waist = start * (1 + fullness)
        self.path((-start, 0), (0, -.86*start, start, 0),
                  (waist, .35*length, end, length), (0, length+.8*end, -end, length),
                  (-waist, .32*length, -start, 0), style='body')
        self.path((0, -6), (0, length+6), style='axis')
        self.oval(0, length*.32, .48*start + .43*waist + .09*end, start*.32)
        self.p.restore()

    def limb(self, a, b, c, d, widths):
        u, v, w = widths
        self.tube(a, b, u, v)
        self.oval(*a, u, u, style='joint')
        self.tube(b, c, v, w, .34)
        self.oval(*b, v, v, style='joint')
        if d:
            self.tube(c, d, w*1.04, w*.68, .79)
            self.oval(*c, w, w*.86, style='joint')

    def head(self, x, y, r, tilt):
        self.p.save()
        self.p.translate(x, y)
        self.p.rotate(tilt)
        self.p.scale(r/54, r/54)
        self.path((-53, 4), (-59, -29, -37, -55, 0, -55),
                  (37, -55, 58, -32, 52, 9), (48, 37, 22, 52, -16, 64),
                  (-26, 66, -43, 46), (-52, 23, -53, 4), style='body')
        self.oval(0, -2, 53, 52)
        self.path((-62, 8), (-38, 32, 13, 26, 60, 3), style='axis')
        self.path((0, -61), (-32, -28, -30, 28, -15, 71), style='axis')
        self.oval(34, 16, 7, 11, 19)
        self.p.restore()

    def torso(self, chest, hip, width, tilt):
        x, y = chest
        u, v = hip
        h = width*.84
        self.tube((x, y+26), (u, v-11), width*.76, h*.79, -.39)
        self.oval(u, v, h, h*.68, -tilt, 'body')
        self.oval(u, v+8, h, h*.24, -tilt)
        self.oval(x, y+37, width, width*1.08, tilt, 'body')
        self.oval(x, y+48, width*.98, width*.31, tilt)
        self.path((x-16, y-65), (x-42, y+59, u-10, v+59), style='axis')
        self.path((x-width, y), (x, y+30, x+width, y-10), style='soft')

    def perspective(self):
        for x in (-680, -230, 230, 610, 1130, 1570, 1990):
            self.path((355, -1150), (x, 1030), style='soft')
        self.path((162, 168), (585, -6), style='soft')
        self.path((247, 385), (875, 85), style='axis')
        self.path((247, 385), (654, 236), style='axis')
        self.path((247, 385), (461, 282), style='axis')
        self.path((0, 874), (1024, 874), style='axis')
        # As massas iniciais ficam embaixo das guias individuais.
        old = self.color
        self.color = '#955446'
        self.oval(138, 354, 149, 149, 0, 'line')
        self.oval(719, 943, 60, 66, 32, 'line')
        self.path((409, 1082), (510, 990, 629, 923, 719, 943), (873, 1099))
        self.path((143, 505), (270, 624, 142, 820, 188, 1065))
        self.path((259, 273), (270, 395, 304, 520), style='axis')
        self.path((67, 429), (172, 424, 285, 366), style='axis')
        self.color = '#356c87'
        for x, y, r, a, b, pelvis, end in (
            (464, 276, 50, (375, 385), (521, 361), (459, 576), (467, 1060)),
            (655, 233, 52, (563, 375), (751, 357), (650, 555), (650, 953)),
            (861, 90, 61, (770, 261), (974, 204), (865, 476), (949, 1067))):
            self.oval(x, y, r, r, 0, 'line')
            self.path(a, b)
            self.path((x, y+r), pelvis, end, style='axis')
        self.color = old

    def staff(self):
        self.limb((427, 593), (380, 824), (375, 1064), None, (48, 36, 27))
        self.limb((496, 598), (506, 830), (531, 1066), None, (49, 36, 28))
        self.torso((448, 370), (459, 576), 83, -4)
        self.tube((451, 312), (446, 363), 25, 29)
        self.head(464, 276, 51, 12)
        self.path((267, 134), (273, 133), (379, 786), (370, 787), (267, 134), style='body')
        self.oval(276, 135, 43, 50, 19)
        self.path((266, 94), (305, 208), style='axis')
        self.limb((378, 385), (360, 490), (350, 549), (337, 583), (30, 24, 18))
        self.oval(338, 565, 22, 29, -11, 'joint')
        self.limb((522, 388), (532, 472), (490, 382), (465, 337), (30, 24, 17))
        self.oval(475, 348, 19, 26, -18, 'joint')

    def center(self):
        self.limb((617, 578), (626, 805), (612, 1067), None, (55, 39, 29))
        self.limb((699, 575), (729, 805), (739, 1065), None, (54, 39, 29))
        self.torso((655, 346), (659, 571), 90, 2)
        self.tube((655, 273), (654, 326), 26, 29)
        self.head(655, 233, 55, -9)
        self.limb((579, 365), (553, 484), (582, 545), (607, 569), (28, 22, 17))
        self.limb((733, 354), (792, 479), (737, 535), (708, 561), (29, 22, 17))

    def crossed(self):
        self.limb((841, 523), (839, 766), (863, 1060), None, (62, 46, 37))
        self.limb((917, 514), (970, 760), (1063, 1060), None, (66, 48, 36))
        self.torso((892, 212), (878, 488), 105, -9)
        self.tube((878, 130), (898, 206), 31, 36)
        self.head(861, 90, 62, -18)
        self.limb((808, 240), (774, 325), (906, 245), (955, 232), (36, 32, 21))
        self.limb((982, 198), (935, 272), (812, 268), (783, 304), (41, 34, 23))

    def foreground(self):
        self.path((79, 1060), (90, 840, 69, 687, 128, 596),
                  (193, 493, 289, 541, 323, 650), (330, 680, 485, 689, 470, 840),
                  (469, 887, 427, 908, 410, 922), (446, 1000, 438, 1060), style='body')
        self.oval(288, 796, 178, 143, 29)
        self.path((228, 554), (240, 698, 515, 777, 392, 933), (401, 985, 420, 1040), style='axis')
        self.path((142, 784), (186, 885, 345, 935, 445, 875), style='soft')
        self.path((109, 434), (136, 476, 155, 516, 116, 586),
                  (160, 607, 219, 600), (198, 529, 235, 476), style='body')
        self.path((-24, 345), (-12, 245, 92, 183, 189, 212),
                  (244, 228, 281, 273, 277, 336), (265, 383, 285, 407, 307, 420),
                  (303, 439), (293, 463), (302, 523), (301, 552, 253, 539),
                  (189, 512, 138, 449), (36, 454, -24, 399), style='body')
        self.oval(138, 354, 149, 149)
        self.oval(180, 411, 27, 52, -31, 'joint')
        self.path((252, 237), (271, 310, 241, 424, 311, 538), style='axis')
        self.path((-21, 440), (31, 461, 208, 422, 291, 350), style='axis')
        self.path((211, 438), (250, 436, 308, 417), style='soft')
        self.path((179, 392), (246, 350, 273, 358), style='soft')
        self.path((55, 1055), (92, 923, 108, 758, 132, 650),
                  (153, 542, 235, 513, 280, 591), (315, 656, 282, 861, 303, 1055), style='body')
        self.oval(212, 635, 87, 105, 17, 'joint')
        self.oval(201, 731, 94, 40, -12)
        self.path((222, 569), (195, 716, 187, 848, 166, 1050), style='axis')
        self.tube((944, 1222), (726, 948), 86, 74)
        self.path((361, 1081), (532, 994, 648, 895, 701, 881),
                  (764, 863, 790, 928, 768, 969), (730, 1043, 710, 1081), style='body')
        self.oval(719, 943, 60, 66, 32, 'joint')
        self.path((455, 1085), (688, 981, 737, 913), style='axis')
        self.oval(638, 1003, 39, 95, -34)


def make_guides(size=2048):
    layers = []
    for name, draw, color, weight, opacity in (
        ('Perspectiva e olhares', 'perspective', '#997544', 2, 183),
        ('Gesto do cajado', 'staff', '#4b8295', 1.95, 240),
        ('Mãos na cintura', 'center', '#497e88', 2, 242),
        ('Braços cruzados', 'crossed', '#456c96', 2.2, 247),
        ('Primeiro plano · perfil e joelho', 'foreground', '#955446', 2.6, 255),
    ):
        layer = QImage(size, size, QImage.Format_ARGB32)
        layer.fill(Qt.transparent)
        painter = QPainter(layer)
        try:
            painter.setRenderHint(QPainter.Antialiasing)
            painter.scale(size/1024, size/1024)
            getattr(Construction(painter, color, weight), draw)()
        finally:
            painter.end()
        layers.append((name, layer, opacity))
    return layers
