"""Copiar para %APPDATA%/kritarunner/pykrita e chamar -s tracoguia_prova -f run."""
def run(args):
    import os
    import runpy
    import sys
    import traceback
    from pathlib import Path
    import krita

    base = Path(os.environ["TRACOGUIA_TEST"])
    sys.path.insert(0, str(base))
    os.chdir(str(base))
    with open("local/runner.log", "w", encoding="utf-8") as out:
        try:
            app = krita.Krita.instance()
            print(app.version(), file=out, flush=True)
            runpy.run_path(str(base / "tests/runner.py"), init_globals={"report": out, "app": app})
        except Exception:
            traceback.print_exc(file=out)
