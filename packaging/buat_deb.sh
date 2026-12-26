#!/bin/sh
# Membuat paket .deb: sh packaging/buat_deb.sh   ->  apd_<versi>_all.deb
set -e
RAKIT="$(cd "$(dirname "$0")/.." && pwd)"
VERSI="$(python3 -c "import sys; sys.path.insert(0,'$RAKIT'); import apd_engine; print(apd_engine.VERSI)")"
PKG="$(mktemp -d)/apd_${VERSI}_all"
SHARE="$PKG/usr/share"

mkdir -p "$PKG/DEBIAN" "$PKG/usr/bin" "$SHARE/apd/assets" "$SHARE/applications" "$SHARE/doc/apd"
cp "$RAKIT/apd_app.py" "$RAKIT/apd_engine.py" "$RAKIT/apd_setup.py" "$RAKIT/apd_i18n.py" "$SHARE/apd/"
mkdir -p "$SHARE/apd/apd_ui"
cp "$RAKIT"/apd_ui/*.py "$SHARE/apd/apd_ui/"
mkdir -p "$SHARE/apd/locale"
cp "$RAKIT"/locale/*.json "$SHARE/apd/locale/"
cp "$RAKIT"/assets/*.png "$RAKIT"/assets/apd.svg "$RAKIT"/assets/apd.ico "$SHARE/apd/assets/"
for u in 16 24 32 48 64 128 256 512; do
    mkdir -p "$SHARE/icons/hicolor/${u}x${u}/apps"
    cp "$RAKIT/assets/apd-$u.png" "$SHARE/icons/hicolor/${u}x${u}/apps/apd.png"
done
mkdir -p "$SHARE/icons/hicolor/scalable/apps"
cp "$RAKIT/assets/apd.svg" "$SHARE/icons/hicolor/scalable/apps/apd.svg"
cp "$RAKIT/packaging/apd.desktop" "$SHARE/applications/apd.desktop"
cp "$RAKIT/README.md" "$RAKIT/README.en.md" "$RAKIT/LICENSE" "$SHARE/doc/apd/"
printf 'APD - Awing Personal Developer\nHak cipta (c) 2026 Alkha. Lisensi: GPL-3.0-or-later (lihat /usr/share/doc/apd/LICENSE).\n' > "$SHARE/doc/apd/copyright"

printf '#!/bin/sh\nexec python3 /usr/share/apd/apd_app.py "$@"\n' > "$PKG/usr/bin/apd"
chmod 755 "$PKG/usr/bin/apd"

cat > "$PKG/DEBIAN/control" <<CTRL
Package: apd
Version: $VERSI
Section: devel
Priority: optional
Architecture: all
Depends: python3 (>= 3.8), python3-tk
Recommends: zenity, python3-serial
Suggests: xterm
Maintainer: Alkha <alkha@localhost>
Description: APD - Awing Personal Developer, IDE ringan untuk Arduino dan ESP-IDF
 Editor kode dengan warna sintaks, compile dan upload lewat arduino-cli,
 proyek ESP-IDF, manajer board/library/core, dan serial monitor dua arah.
CTRL

cat > "$PKG/DEBIAN/postinst" <<'POST'
#!/bin/sh
set -e
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q /usr/share/applications || true
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor || true
exit 0
POST
cp "$PKG/DEBIAN/postinst" "$PKG/DEBIAN/postrm"
chmod 755 "$PKG/DEBIAN/postinst" "$PKG/DEBIAN/postrm"

find "$PKG/usr" -type d -exec chmod 755 {} +
find "$PKG/usr" -type f ! -path "*/usr/bin/*" -exec chmod 644 {} +
dpkg-deb --root-owner-group --build "$PKG" "$RAKIT/apd_${VERSI}_all.deb" >/dev/null
echo "Dibuat: $RAKIT/apd_${VERSI}_all.deb"
