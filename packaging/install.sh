#!/bin/sh
# Pemasang APD untuk semua distro Linux. Dipasang di folder pengguna (tanpa root).
# Paket sistem yang kurang (Tkinter, zenity, pyserial) dipasang setelah Anda setuju.
#
#   sh install.sh            tanya dulu sebelum memasang paket sistem
#   sh install.sh --ya       setuju semuanya (tanpa pertanyaan)
#   sh install.sh --tanpa-dep   jangan menyentuh paket sistem
set -e

SUMBER="$(cd "$(dirname "$0")/.." && pwd)"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
APP="$DATA/apd/app"
BIN="$HOME/.local/bin"
YA=0
DEP=1
for a in "$@"; do
    case "$a" in
        --ya|-y) YA=1 ;;
        --tanpa-dep) DEP=0 ;;
        -h|--help) sed -n '2,8p' "$0"; exit 0 ;;
    esac
done

tanya() {
    [ "$YA" = 1 ] && return 0
    [ -t 0 ] || return 1
    printf '%s [Y/n] ' "$1"
    read -r jawab || return 1
    case "$jawab" in n|N|t|T) return 1 ;; *) return 0 ;; esac
}

# ---------- pengelola paket distro ----------
PM=""
for pm in apt-get dnf pacman zypper apk xbps-install; do
    if command -v "$pm" >/dev/null 2>&1; then PM="$pm"; break; fi
done
case "$PM" in
    apt-get)      P_PY=python3; P_TK=python3-tk;      P_ZEN=zenity; P_SER=python3-serial;   PASANG="apt-get install -y" ;;
    dnf)          P_PY=python3; P_TK=python3-tkinter; P_ZEN=zenity; P_SER=python3-pyserial; PASANG="dnf install -y" ;;
    pacman)       P_PY=python;  P_TK=tk;              P_ZEN=zenity; P_SER=python-pyserial;  PASANG="pacman -S --noconfirm --needed" ;;
    zypper)       P_PY=python3; P_TK=python3-tk;      P_ZEN=zenity; P_SER=python3-pyserial; PASANG="zypper --non-interactive install" ;;
    apk)          P_PY=python3; P_TK=py3-tkinter;     P_ZEN=zenity; P_SER=py3-serial;       PASANG="apk add" ;;
    xbps-install) P_PY=python3; P_TK=python3-tkinter; P_ZEN=zenity; P_SER=python3-pyserial; PASANG="xbps-install -y" ;;
esac

ada_zenity() { command -v zenity >/dev/null 2>&1 || command -v qarma >/dev/null 2>&1 || command -v kdialog >/dev/null 2>&1; }
tk_ok() { command -v python3 >/dev/null 2>&1 && python3 -c "import tkinter" 2>/dev/null; }
ser_ok() { command -v python3 >/dev/null 2>&1 && python3 -c "import serial" 2>/dev/null; }

# ---------- periksa yang kurang ----------
KURANG=""
command -v python3 >/dev/null 2>&1 || KURANG="$KURANG $P_PY"
tk_ok  || KURANG="$KURANG $P_TK"
ada_zenity || KURANG="$KURANG $P_ZEN"
ser_ok || KURANG="$KURANG $P_SER"
KURANG="$(echo $KURANG)"

if [ -n "$KURANG" ] && [ "$DEP" = 1 ]; then
    if [ -z "$PM" ]; then
        echo "Pengelola paket tidak dikenali. Pasang manual: python3, Tkinter, zenity, pyserial."
    else
        echo "Paket sistem yang kurang: $KURANG"
        if tanya "Pasang sekarang dengan '$PM' (butuh kata sandi administrator)?"; then
            SUDO=""
            if [ "$(id -u)" != 0 ]; then
                if command -v sudo >/dev/null 2>&1; then SUDO=sudo
                elif command -v doas >/dev/null 2>&1; then SUDO=doas
                else echo "sudo tidak ada. Jalankan sebagai root: $PASANG $KURANG"; fi
            fi
            [ "$PM" = apt-get ] && { $SUDO apt-get update || true; }
            # pasang sekaligus; kalau gagal (mis. satu paket tidak ada), coba satu per satu
            $SUDO $PASANG $KURANG || { for p in $KURANG; do $SUDO $PASANG "$p" || echo "  (lewati $p)"; done; }
        else
            echo "Dilewati. Perintahnya kalau mau memasang sendiri:  sudo $PASANG $KURANG"
        fi
    fi
fi

command -v python3 >/dev/null 2>&1 || { echo "python3 belum ada. APD tidak bisa dipasang."; exit 1; }
tk_ok || { echo "Tkinter belum ada. Pasang paket '${P_TK:-python3-tk}' lalu jalankan pemasang ini lagi."; exit 1; }

# ---------- salin berkas ----------
mkdir -p "$APP/assets" "$BIN" "$DATA/applications"
# bersihkan tata letak lama (versi 0.3.x menaruh berkas langsung di $DATA/apd)
rm -f "$DATA/apd/apd_app.py" "$DATA/apd/apd_engine.py"; rm -rf "$DATA/apd/assets"
cp "$SUMBER/apd_app.py" "$SUMBER/apd_engine.py" "$SUMBER/apd_setup.py" "$APP/"
cp "$SUMBER"/assets/*.png "$SUMBER"/assets/apd.svg "$SUMBER"/assets/apd.ico "$APP/assets/"

for u in 16 24 32 48 64 128 256 512; do
    mkdir -p "$DATA/icons/hicolor/${u}x${u}/apps"
    cp "$SUMBER/assets/apd-$u.png" "$DATA/icons/hicolor/${u}x${u}/apps/apd.png"
done
mkdir -p "$DATA/icons/hicolor/scalable/apps"
cp "$SUMBER/assets/apd.svg" "$DATA/icons/hicolor/scalable/apps/apd.svg"

cat > "$BIN/apd" <<LAUNCHER
#!/bin/sh
exec python3 "$APP/apd_app.py" "\$@"
LAUNCHER
chmod +x "$BIN/apd"

sed "s|^Exec=apd|Exec=$BIN/apd|" "$SUMBER/packaging/apd.desktop" > "$DATA/applications/apd.desktop"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$DATA/applications" 2>/dev/null || true
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q -t -f "$DATA/icons/hicolor" 2>/dev/null || true

echo
echo "APD terpasang di $APP"
echo "Cari 'APD' di menu aplikasi, atau jalankan: $BIN/apd"
case ":$PATH:" in *":$BIN:"*) ;; *) echo "Catatan: $BIN belum ada di PATH (menu aplikasi tetap berfungsi).";; esac
echo "Saat pertama dibuka, APD menawarkan penyiapan otomatis (arduino-cli, folder, dsb.)."
