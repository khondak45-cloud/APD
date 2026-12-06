#!/bin/sh
# Membuat pemasang universal Linux satu berkas: apd-<versi>-linux.run
# Isinya skrip pemasang + arsip program. Jalan di distro apa pun yang punya sh, tar, dan python3.
set -e
RAKIT="$(cd "$(dirname "$0")/.." && pwd)"
VERSI="$(python3 -c "import sys; sys.path.insert(0,'$RAKIT'); import apd_engine; print(apd_engine.VERSI)")"
TMP="$(mktemp -d)"
STAGE="$TMP/apd-$VERSI"
mkdir -p "$STAGE/assets" "$STAGE/packaging"
cp "$RAKIT/apd_app.py" "$RAKIT/apd_engine.py" "$RAKIT/apd_setup.py" "$RAKIT/README.md" "$RAKIT/LICENSE" "$STAGE/"
cp "$RAKIT"/assets/*.png "$RAKIT"/assets/apd.svg "$RAKIT"/assets/apd.ico "$STAGE/assets/"
cp "$RAKIT/packaging/install.sh" "$RAKIT/packaging/uninstall.sh" "$RAKIT/packaging/apd.desktop" "$STAGE/packaging/"
tar -C "$TMP" -czf "$TMP/muatan.tar.gz" "apd-$VERSI"
SHA="$(sha256sum "$TMP/muatan.tar.gz" | cut -d' ' -f1)"
KELUAR="$RAKIT/apd-$VERSI-linux.run"

cat > "$KELUAR" <<HEADER
#!/bin/sh
# APD $VERSI - pemasang universal Linux (semua distro)
#   sh apd-$VERSI-linux.run              pasang (tanya dulu sebelum memasang paket sistem)
#   sh apd-$VERSI-linux.run --ya         setuju semuanya
#   sh apd-$VERSI-linux.run --ekstrak    hanya ekstrak ke folder saat ini
SHA256="$SHA"
HEADER
cat >> "$KELUAR" <<'BADAN'
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
AWAL="$(grep -a -n '^__ARSIP_DI_BAWAH__$' "$0" | head -n 1 | cut -d: -f1)"
AWAL=$((AWAL + 1))
tail -n +"$AWAL" "$0" > "$TMP/muatan.tar.gz"
if command -v sha256sum >/dev/null 2>&1; then
    [ "$(sha256sum "$TMP/muatan.tar.gz" | cut -d' ' -f1)" = "$SHA256" ] || { echo "Berkas rusak (checksum tidak cocok). Unduh ulang."; exit 1; }
fi
if [ "$1" = "--ekstrak" ]; then
    tar -xzf "$TMP/muatan.tar.gz" -C "$PWD" && echo "Diekstrak ke $PWD"
    exit 0
fi
tar -xzf "$TMP/muatan.tar.gz" -C "$TMP" || { echo "Gagal mengekstrak."; exit 1; }
sh "$TMP"/apd-*/packaging/install.sh "$@"
exit $?
__ARSIP_DI_BAWAH__
BADAN
cat "$TMP/muatan.tar.gz" >> "$KELUAR"
chmod +x "$KELUAR"
rm -rf "$TMP"
echo "Dibuat: $KELUAR"
