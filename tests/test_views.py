"""Geometria da câmera livre e das vistas ortográficas sem Qt nem Krita."""
from math import dist
import unittest

if __package__:
    from .test_rig3d import rig3d
else:
    from test_rig3d import rig3d
from _geometry.camera import Camera


class ViewTests(unittest.TestCase):
    def test_round_trip_and_framing(self):
        for index in range(5):
            points = rig3d.preset(index)
            for yaw, pitch, flat in ((37, -24, False), (0, 0, True), (90, 0, True), (0, 90, True)):
                cam = Camera(points, yaw, pitch, orthographic=flat)
                left, top, right, bottom = cam.bounds
                for p in points.values():
                    x, y, z = cam.project(p)
                    self.assertTrue(left <= x <= right and top <= y <= bottom)
                    self.assertLess(dist(p, cam.unproject(x, y, z)), 1e-7)

    def test_drag_plane(self):
        # O eixo que aponta para o observador deve permanecer idêntico.
        original = (133., 271., -215.)
        for yaw, pitch, expected in ((0, 0, (7, 11, 0)), (90, 0, (0, 11, -7)), (0, 90, (7, 0, 11))):
            cam = Camera(rig3d.preset(), yaw, pitch, orthographic=True)
            x, y, z = cam.project(original)
            moved = cam.unproject(x + 7*cam.scale, y + 11*cam.scale, z)
            self.assertLess(dist(moved, tuple(a+b for a, b in zip(original, expected))), 1.e-7)

    def test_only_camera_has_perspective(self):
        def size(cam, z):
            return dist(cam.project((30, 20, z))[:2], cam.project((100, 20, z))[:2])
        flat = Camera(rig3d.preset(), orthographic=True)
        camera = Camera(rig3d.preset())
        self.assertAlmostEqual(size(flat, 100), size(flat, -100))
        self.assertGreater(size(camera, 100), size(camera, -100))


if __name__ == "__main__":
    unittest.main()
