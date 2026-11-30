#!/usr/bin/env bash
set -euo pipefail

VERSION=$(python3 -c 'import vibepad_core; print(vibepad_core.VERSION)')
PKG="vibepad_${VERSION}"
BUILD="build_deb/${PKG}"

python3 assets/generate_icons.py

rm -rf build_deb
mkdir -p \
  "$BUILD/DEBIAN" \
  "$BUILD/usr/bin" \
  "$BUILD/usr/share/vibepad/vibepad_core" \
  "$BUILD/usr/share/vibepad/assets" \
  "$BUILD/usr/share/applications" \
  "$BUILD/usr/share/icons/hicolor/scalable/apps" \
  "$BUILD/usr/share/icons/hicolor/256x256/apps" \
  "$BUILD/usr/share/doc/vibepad"

install -m 0755 vibepad.py "$BUILD/usr/bin/vibepad"
install -m 0644 vibepad_core/*.py "$BUILD/usr/share/vibepad/vibepad_core/"
install -m 0644 assets/vibepad.png "$BUILD/usr/share/vibepad/assets/vibepad.png"
install -m 0644 packaging/debian/vibepad.desktop "$BUILD/usr/share/applications/vibepad.desktop"
install -m 0644 assets/vibepad.svg "$BUILD/usr/share/icons/hicolor/scalable/apps/vibepad.svg"
install -m 0644 assets/vibepad.png "$BUILD/usr/share/icons/hicolor/256x256/apps/vibepad.png"
install -m 0644 README.md "$BUILD/usr/share/doc/vibepad/README.md"
install -m 0644 LICENSE "$BUILD/usr/share/doc/vibepad/copyright"

sed "s/@VERSION@/${VERSION}/g" packaging/debian/control.in > "$BUILD/DEBIAN/control"

dpkg-deb --build --root-owner-group "$BUILD" "${PKG}_all.deb"
echo "Successfully built ${PKG}_all.deb"
