"""The Microsoft Store package, from the app that pyinstaller left in dist/Brainplug (on Windows, needs pillow):

    python packaging/windows/msix.py        # dist/Brainplug-Store.msix

It is not signed: the Store signs it. Who publishes it is in store.json, copied from Partner Center ›
Product identity; until the name is reserved it holds test values, which the Store refuses.
"""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FOLDER, OUT = ROOT / "dist" / "msix", ROOT / "dist" / "Brainplug-Store.msix"

MANIFEST = """<?xml version="1.0" encoding="utf-8"?>
<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"
  xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10"
  xmlns:uap5="http://schemas.microsoft.com/appx/manifest/uap/windows10/5"
  xmlns:desktop4="http://schemas.microsoft.com/appx/manifest/desktop/windows10/4"
  xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"
  IgnorableNamespaces="uap uap5 desktop4 rescap">
  <Identity Name="{name}" Publisher="{publisher}" Version="{version}" ProcessorArchitecture="x64" />
  <Properties>
    <DisplayName>Brainplug</DisplayName>
    <PublisherDisplayName>{publisherDisplayName}</PublisherDisplayName>
    <Logo>Assets\\StoreLogo.png</Logo>
  </Properties>
  <Dependencies>
    <TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.19041.0" MaxVersionTested="10.0.26100.0" />
  </Dependencies>
  <Resources>
    <Resource Language="en-us" />
    <Resource Language="es-es" />
  </Resources>
  <Applications>
    <Application Id="Brainplug" Executable="Brainplug.exe" EntryPoint="Windows.FullTrustApplication">
      <uap:VisualElements DisplayName="Brainplug" Description="Your notes and chats as a 3D brain, on your computer"
        BackgroundColor="transparent" Square150x150Logo="Assets\\Square150x150Logo.png"
        Square44x44Logo="Assets\\Square44x44Logo.png" />
      <Extensions>
        <uap5:Extension Category="windows.appExecutionAlias" Executable="Brainplug.exe" EntryPoint="Windows.FullTrustApplication">
          <uap5:AppExecutionAlias><uap5:ExecutionAlias Alias="Brainplug.exe" /></uap5:AppExecutionAlias>
        </uap5:Extension>
      </Extensions>
    </Application>
    <!-- what the assistants start: the alias is a path that stays the same from one version to the next -->
    <Application Id="CommandLine" Executable="brainplug-cli.exe" EntryPoint="Windows.FullTrustApplication"
      desktop4:SupportsMultipleInstances="true">
      <uap:VisualElements DisplayName="Brainplug (command line)" Description="Brainplug for your AI assistants"
        BackgroundColor="transparent" AppListEntry="none" Square150x150Logo="Assets\\Square150x150Logo.png"
        Square44x44Logo="Assets\\Square44x44Logo.png" />
      <Extensions>
        <uap5:Extension Category="windows.appExecutionAlias" Executable="brainplug-cli.exe" EntryPoint="Windows.FullTrustApplication">
          <uap5:AppExecutionAlias desktop4:Subsystem="console"><uap5:ExecutionAlias Alias="brainplug-cli.exe" /></uap5:AppExecutionAlias>
        </uap5:Extension>
      </Extensions>
    </Application>
  </Applications>
  <Capabilities>
    <rescap:Capability Name="runFullTrust" />
  </Capabilities>
</Package>
"""


def store_version(version: str) -> str:
    """The Store wants four numbers, the first not 0 and the last 0: 0.8.1 is 1.8.1.0 there, and 1.0.0, 2.0.0.0."""
    major, minor, patch = (int(n) for n in re.findall(r"\d+", version)[:3])
    return f"{major + 1}.{minor}.{patch}.0"


def tool(name: str) -> str:
    found = sorted(Path(r"C:\Program Files (x86)\Windows Kits\10\bin").glob(f"10.*/x64/{name}"))
    if not found:
        raise SystemExit(f"{name} is missing: install the Windows SDK")
    return str(found[-1])


def run(*command: str) -> None:
    done = subprocess.run(command, capture_output=True)
    if done.returncode:  # these tools say what is wrong in what they print, some of them in UTF-16
        said = (done.stdout + done.stderr).replace(b"\0", b"").decode("utf-8", "replace")
        raise SystemExit(f"{Path(command[0]).name} failed:\n{said[-3000:]}")


def images(folder: Path) -> None:
    folder.mkdir()
    logo = Image.open(HERE / "store-logo.png").convert("RGBA")

    def save(name: str, size: int) -> None:
        logo.resize((size, size), Image.LANCZOS).save(folder / f"{name}.png")

    for name, size in (("StoreLogo", 50), ("Square150x150Logo", 150), ("Square44x44Logo", 44)):
        for scale in (100, 150, 200, 400):
            save(f"{name}.scale-{scale}", size * scale // 100)
    for size in (16, 24, 32, 48, 256):  # the taskbar and the Start menu, without a coloured square behind
        save(f"Square44x44Logo.targetsize-{size}", size)
        save(f"Square44x44Logo.targetsize-{size}_altform-unplated", size)


def main() -> None:
    sys.path.insert(0, str(ROOT))
    from brainplug import __version__
    who = {k: escape(v, {'"': "&quot;"}) for k, v in json.loads((HERE / "store.json").read_text(encoding="utf-8")).items()}
    shutil.rmtree(FOLDER, ignore_errors=True)
    shutil.copytree(ROOT / "dist" / "Brainplug", FOLDER)
    images(FOLDER / "Assets")
    (FOLDER / "AppxManifest.xml").write_text(MANIFEST.format(version=store_version(__version__), **who), encoding="utf-8")
    config = ROOT / "dist" / "priconfig.xml"
    run(tool("makepri.exe"), "createconfig", "/cf", str(config), "/dq", "en-US", "/o")
    # one index with every size: the kind that a package in several parts needs would leave some out
    config.write_text(re.sub(r"(?s)<packaging>.*?</packaging>", "", config.read_text(encoding="utf-8-sig")), encoding="utf-8")
    run(tool("makepri.exe"), "new", "/pr", str(FOLDER), "/cf", str(config), "/of", str(FOLDER / "resources.pri"),
        "/mn", str(FOLDER / "AppxManifest.xml"), "/o")
    run(tool("makeappx.exe"), "pack", "/d", str(FOLDER), "/p", str(OUT), "/o")
    print(OUT, f"{OUT.stat().st_size / 1e6:.0f} MB, version {store_version(__version__)}")


if __name__ == "__main__":
    main()
