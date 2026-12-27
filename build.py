"""Monta o arquivo no formato exigido pelo importador Python do Krita."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

root = Path(__file__).resolve().parent
target = root / "dist" / "TracoGuia-0.18.0.zip"
target.parent.mkdir(exist_ok=True)
with ZipFile(target, "w", compression=ZIP_DEFLATED) as out:
    out.write(root / "tracoguia.desktop", "tracoguia.desktop")
    out.mkdir("tracoguia/")
    for filename in ("__init__.py", "i18n.py", "translations.py", "language.py", "controls.py",
                     "panel.py", "pose.py", "layers.py", "references.py",
                     "rig.py", "figure.py", "clothes.py", "editor.py", "guides.py",
                     "camera.py", "rig3d.py", "body3d.py", "clothes3d.py", "render3d.py",
                     "floor3d.py", "sections.py", "scene3d.py", "proportions.py", "measure_ui.py",
                     "library.py", "shelf.py", "gallery.py", "previews.py", "pose_samples.py",
                     "quad.py", "motion.py", "locks.py", "posture.py", "space3d.py",
                     "collision.py", "anatomy.py", "grounding.py", "Manual.html"):
        source = root / "tracoguia" / filename
        if source.suffix == ".py":
            compile(source.read_text(encoding="utf-8"), str(source), "exec")
        out.write(source, "tracoguia/" + filename)
with ZipFile(target) as package:
    assert package.testzip() is None
    print(target, package.namelist())
