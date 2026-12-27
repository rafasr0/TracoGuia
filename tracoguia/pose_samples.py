"""Exemplos da galeria. Somente as orientações dos segmentos são transferidas."""
from functools import lru_cache

from . import floor3d, grounding, posture, rig3d
from .i18n import tr


# Posições dos exemplos de chute e agachamento da suíte de integração.
_KICK = {
    "head": (243.29114, 113.5727, -69.47198),
    "neck": (238.44787, 187.22314, -78.2558),
    "chest": (241.22597, 259.98812, -44.58771),
    "waist": (245, 360, -21),
    "pelvis": (245, 423, -18),
    "l_shoulder": (154.2989, 211.44382, -74.47308),
    "l_elbow": (165.93361, 287.90497, 29.33119),
    "l_wrist": (206, 212, 109.0),
    "l_hand": (226.72152, 173.53568, 150.77457),
    "l_hip": (193, 426, -18),
    "l_knee": (199.28795, 593.18486, 36.84237),
    "l_ankle": (215, 756, 0),
    "l_foot": (166, 797, 62),
    "r_shoulder": (324.18059, 205.11146, -74.80496),
    "r_elbow": (395.06959, 282.92572, 0.53885),
    "r_wrist": (326, 200, 46),
    "r_hand": (290.40083, 157.63445, 70.32815),
    "r_hip": (297, 426, -18),
    "r_knee": (299.91984, 370.65937, 149.1134),
    "r_ankle": (304, 355, 316),
    "r_foot": (341.7416, 280.11005, 345.88424),
}
_SQUAT = {
    "head": (300, 261.17467, 29.3893),
    "neck": (300, 333.94932, 14.26151),
    "chest": (300, 407.29477, -18.24149),
    "waist": (300, 491.05533, -77.88349),
    "pelvis": (300, 548, -105),
    "l_shoulder": (215, 350.56892, 0.81573),
    "l_elbow": (194.70024, 357.56691, 128.47131),
    "l_wrist": (197.08577, 342.47362, 244.57688),
    "l_hand": (197.08577, 337.00089, 304.77695),
    "l_hip": (248, 551, -105),
    "l_knee": (224.03445, 600.56971, 62.23186),
    "l_ankle": (215, 756, 0),
    "l_foot": (166, 797, 62),
    "r_shoulder": (385, 350.56892, 0.81573),
    "r_elbow": (405.29976, 357.56691, 128.47131),
    "r_wrist": (402.91423, 342.47362, 244.57688),
    "r_hand": (402.91423, 337.00089, 304.77695),
    "r_hip": (352, 551, -105),
    "r_knee": (375.96555, 600.56971, 62.23186),
    "r_ankle": (385, 756, 0),
    "r_foot": (434, 797, 62),
}


@lru_cache(maxsize=1)
def _gestures():
    kneel = grounding.kneel(rig3d.preset(), (0, 0, 0), {})
    fours = grounding.on_fours(kneel, floor3d.ground_y(kneel), (0, 0, 0), {})
    poses = (rig3d.preset(1), _KICK, _SQUAT, kneel, fours, rig3d.preset(3))
    return tuple(posture.capture({"points": p}) for p in poses)


def examples():
    names = (tr("Passo"), tr("Chute"), tr("Agachar"), tr("De joelhos"),
             tr("Quatro apoios"), tr("Sentada"))
    return [("example-%d" % i, {"name": name, "gesture": gesture})
            for i, (name, gesture) in enumerate(zip(names, _gestures()))]
