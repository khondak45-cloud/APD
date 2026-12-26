#!/bin/sh
# Membuat apd-<versi>-windows.zip
set -e
RAKIT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$RAKIT"
VERSI="$(python3 -c "import apd_engine; print(apd_engine.VERSI)")"
rm -f "apd-$VERSI-windows.zip"
zip -qr "apd-$VERSI-windows.zip" apd_*.py apd_ui/*.py locale/*.json assets/*.png assets/apd.ico packaging/pasang_windows.bat README.md README.en.md LICENSE
echo "Dibuat: $RAKIT/apd-$VERSI-windows.zip"
