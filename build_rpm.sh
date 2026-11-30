#!/usr/bin/env bash
set -euo pipefail

VERSION=$(python3 -c 'import vibepad_core; print(vibepad_core.VERSION)')
TOPDIR="$(pwd)/build_rpm"

rm -rf "$TOPDIR"
mkdir -p "$TOPDIR"/{BUILD,RPMS,SOURCES,SPECS,SRPMS}

cp vibepad.py "$TOPDIR/SOURCES/"
cp -r vibepad_core "$TOPDIR/SOURCES/"
cp -r packaging "$TOPDIR/SOURCES/"
cp -r assets "$TOPDIR/SOURCES/"
cp README.md LICENSE "$TOPDIR/SOURCES/"

sed "s/^Version:.*/Version:        ${VERSION}/" packaging/rpm/vibepad.spec > "$TOPDIR/SPECS/vibepad.spec"

rpmbuild --define "_topdir ${TOPDIR}" -bb "$TOPDIR/SPECS/vibepad.spec"
RPM_FILE=$(find "$TOPDIR/RPMS" -name "*.rpm" | head -n 1)
cp "$RPM_FILE" "./vibepad-${VERSION}-1.noarch.rpm"
echo "Successfully built vibepad-${VERSION}-1.noarch.rpm"
