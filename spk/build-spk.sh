#!/bin/sh
# Samler .spk-filen. Kør på NAS'en (eller hvor som helst med sh og tar).
#   build-spk.sh <mappe med bygget program-træ (out/target)> <resultatmappe> [version]
# Programtræet skal være bygget med PREFIX=/var/packages/Mailpack/target (se build/Dockerfile).
set -e
TREE=${1:?mappe med bygget program-træ}
OUTDIR=${2:?resultatmappe}
VERSION=${3:-1.0.0-0001}
HERE=$(cd "$(dirname "$0")" && pwd)
W=$(mktemp -d)

# 1) package.tgz = alt, der ender i pakkens "target"-mappe
mkdir -p "$W/pkg"
cp -a "$TREE/." "$W/pkg/"
cp -a "$HERE/package/overlay/." "$W/pkg/"
mkdir -p "$W/pkg/ui"
cp -a "$HERE/package/spk/ui/." "$W/pkg/ui/"
cp "$HERE/package/spk/PACKAGE_ICON_256.PNG" "$W/pkg/ui/PACKAGE_ICON_256.PNG"
chmod 755 "$W"/pkg/bin/* "$W"/pkg/hook/* 2>/dev/null || true
( cd "$W/pkg" && tar -czf "$W/package.tgz" $(ls -A) )
EXTRACT=$(du -sk "$W/pkg" | cut -f1)

# 2) selve .spk: INFO, scripts, conf, installationsguide og package.tgz
mkdir -p "$W/spk"
sed -e "s|@VERSION@|$VERSION|" "$HERE/package/spk/INFO.in" > "$W/spk/INFO"
echo "extractsize=\"$EXTRACT\"" >> "$W/spk/INFO"
cp -a "$HERE/package/spk/scripts" "$HERE/package/spk/conf" "$HERE/package/spk/WIZARD_UIFILES" "$W/spk/"
chmod 755 "$W"/spk/scripts/*
for icon in PACKAGE_ICON.PNG PACKAGE_ICON_256.PNG; do
  [ -f "$HERE/package/spk/$icon" ] && cp "$HERE/package/spk/$icon" "$W/spk/"
done
mv "$W/package.tgz" "$W/spk/package.tgz"

mkdir -p "$OUTDIR"
# filnavnene må ikke starte med "./" (DSM afviser det som ugyldigt format)
( cd "$W/spk" && tar -cf "$OUTDIR/Mailpack-$VERSION.spk" INFO $(ls -A | grep -v '^INFO$') )
rm -rf "$W"
ls -la "$OUTDIR/Mailpack-$VERSION.spk"
