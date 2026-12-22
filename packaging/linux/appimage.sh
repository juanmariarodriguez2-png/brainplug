#!/bin/sh
# Wraps dist/Brainplug (made by PyInstaller) in one file that runs on most Linux desktops:
#   packaging/linux/appimage.sh path/to/appimagetool dist/Brainplug-Linux.AppImage
set -eu
root="$(cd "$(dirname "$0")/../.." && pwd)"
app="$(mktemp -d)/Brainplug.AppDir"
mkdir -p "$app/usr/lib"
cp -a "$root/dist/Brainplug" "$app/usr/lib/brainplug"
cp "$root/packaging/linux/AppRun" "$root/packaging/linux/brainplug.desktop" "$app/"
cp "$root/packaging/brainplug.svg" "$app/brainplug.svg"
chmod +x "$app/AppRun"
ARCH=x86_64 "$1" --appimage-extract-and-run --no-appstream "$app" "$2"
