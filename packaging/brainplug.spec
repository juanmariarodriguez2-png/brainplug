# The desktop app with everything it needs, Python included: pyinstaller packaging/brainplug.spec
# Two programs share one folder: the window (Brainplug) and the command line (brainplug-cli), which is what
# the assistants start. On a Mac the same recipe makes Brainplug.app; packaging/linux/appimage.sh wraps it for Linux.
import re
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
    excludes=["tkinter", "matplotlib", "pandas", "pytest", "PIL", "IPython", "PySide6.QtDataVisualization"],
)
window = Analysis([str(ROOT / "packaging" / "entry_window.py")], **shared)
cli = Analysis([str(ROOT / "packaging" / "entry_cli.py")], **shared)

if sys.platform.startswith("linux"):  # the window needs Qt's web engine, not Qt's other hundred libraries
    unused = re.compile(r"PySide6/Qt/qml/|PySide6/Qt/translations/(?!qtwebengine_locales/(en-US|es)\.pak)|libQt6("
                        r"3D|Charts|Concurrent|DataVis|Graphs|Labs|Location|Multimedia|PdfQuick|PositioningQuick|Quick3D|"
                        r"QuickControls|QuickDialogs|QuickEffects|QuickLayouts|QuickParticles|QuickShapes|QuickTemplates|QuickTest|"
                        r"QuickTimeline|QuickVector|Remote|Scxml|Sensors|ShaderTools|SpatialAudio|Sql|StateMachine|Test|TextTo|"
                        r"VirtualKeyboard|WaylandCompositor|WebChannelQuick|WebEngineQuick|WebSockets|WebView)")
    # and these are the computer's own business: its graphics driver needs its versions, not the ones from here
    system = re.compile(r"lib(stdc\+\+|gcc_s|gbm|drm|X11|X11-xcb|xcb-glx|expat|fontconfig|freetype|z)\.so")
    for part in (window, cli):
        part.binaries = [entry for entry in part.binaries if not unused.search(entry[0]) and not system.match(entry[0])]
        part.datas = [entry for entry in part.datas if not unused.search(entry[0])]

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

icon = {"win32": str(ROOT / "packaging" / "windows" / "brainplug.ico"),
        "darwin": str(ROOT / "packaging" / "mac" / "brainplug.icns")}.get(sys.platform)
window_exe = EXE(PYZ(window.pure), window.scripts, exclude_binaries=True, name="Brainplug", console=False,
                 icon=icon, version=version, upx=False)
cli_exe = EXE(PYZ(cli.pure), cli.scripts, exclude_binaries=True, name="brainplug-cli", console=True,
              icon=icon, version=version, upx=False)
folder = COLLECT(window_exe, window.binaries, window.datas, cli_exe, cli.binaries, cli.datas, name="Brainplug", upx=False)
if sys.platform == "darwin":
    BUNDLE(folder, name="Brainplug.app", icon=icon, bundle_identifier="app.brainplug.desktop", version=__version__,
           info_plist={"NSHighResolutionCapable": True, "NSHumanReadableCopyright": "Juan Rodríguez. MIT License",
                       "NSAppTransportSecurity": {"NSAllowsLocalNetworking": True}})
