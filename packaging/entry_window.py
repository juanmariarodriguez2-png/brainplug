"""Brainplug.exe: the window. It has no console, so what goes wrong is written to a file and shown."""

import os
import sys
import traceback

from brainplug.desktop import data_dir, run

if __name__ == "__main__":
    folder = data_dir()
    folder.mkdir(parents=True, exist_ok=True)
    if sys.stderr is None:  # started without a console
        sys.stdout = sys.stderr = open(folder / "app.log", "w", encoding="utf-8", buffering=1)
    try:
        code = run()
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        code = 1
        if os.name == "nt":
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, f"Brainplug could not start. / Brainplug no ha podido abrirse.\n\n"
                                                f"{traceback.format_exc()[-900:]}\n{folder / 'app.log'}", "Brainplug", 0x10)
    sys.exit(code)
