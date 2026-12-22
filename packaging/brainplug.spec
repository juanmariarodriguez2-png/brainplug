# The desktop app with everything it needs, Python included: pyinstaller packaging/brainplug.spec
# Two programs share one folder: the window (Brainplug) and the command line (brainplug-cli), which is what
# the assistants start. On a Mac the same recipe makes Brainplug.app.
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

ROOT = Path(SPECPATH).parent
sys.path.insert(0, str(ROOT))
from brainplug import __version__  # noqa: E402

shared = dict(
    pathex=[str(ROOT)],
    datas=[(str(ROOT / "brainplug" / "templates" / "*.html"), "brainplug/templates"),
           (str(ROOT / "brainplug" / "vendor"), "brainplug/vendor"),
           (str(ROOT / "LICENSE"), "."),
           *copy_metadata("mcp"), *collect_data_files("tzdata")],
    hiddenimports=collect_submodules("brainplug") + collect_submodules("mcp.server") + collect_submodules("mcp.client"),
    excludes=["tkinter", "matplotlib", "pandas", "pytest", "PIL", "IPython"],
)
window = Analysis([str(ROOT / "packaging" / "entry_window.py")], **shared)
cli = Analysis([str(ROOT / "packaging" / "entry_cli.py")], **shared)

version = None
if sys.platform == "win32":
    from PyInstaller.utils.win32 import versioninfo as v
    numbers = tuple(int(n) for n in __version__.split(".")[:3]) + (0,)
    version = v.VSVersionInfo(
        ffi=v.FixedFileInfo(filevers=numbers, prodvers=numbers),
        kids=[v.StringFileInfo([v.StringTable("040904B0", [
            v.StringStruct("ProductName", "Brainplug"), v.StringStruct("FileDescription", "Brainplug"),
            v.StringStruct("CompanyName", "Juan Rodríguez"), v.StringStruct("LegalCopyright", "MIT License"),
            v.StringStruct("FileVersion", __version__), v.StringStruct("ProductVersion", __version__)])]),
            v.VarFileInfo([v.VarStruct("Translation", [1033, 1200])])])

icon = str(ROOT / "packaging" / "windows" / "brainplug.ico") if sys.platform == "win32" else None
window_exe = EXE(PYZ(window.pure), window.scripts, exclude_binaries=True, name="Brainplug", console=False,
                 icon=icon, version=version, upx=False)
cli_exe = EXE(PYZ(cli.pure), cli.scripts, exclude_binaries=True, name="brainplug-cli", console=True,
              icon=icon, version=version, upx=False)
folder = COLLECT(window_exe, window.binaries, window.datas, cli_exe, cli.binaries, cli.datas, name="Brainplug", upx=False)
if sys.platform == "darwin":
    BUNDLE(folder, name="Brainplug.app", bundle_identifier="app.brainplug.desktop", version=__version__)
