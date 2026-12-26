#!/bin/sh
# APD installer for every Linux distro / Pemasang APD untuk semua distro Linux.
# Installed in your own folder (no root). Missing system packages (Tkinter, zenity, pyserial)
# are installed only after you agree. / Dipasang di folder pengguna (tanpa root); paket sistem
# yang kurang dipasang setelah Anda setuju.
#
#   sh install.sh               ask before installing system packages / tanya dulu
#   sh install.sh --ya          agree to everything / setuju semuanya (--yes)
#   sh install.sh --tanpa-dep   do not touch system packages / jangan sentuh paket sistem
set -e

case "${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}" in id*|in_*) BHS=id ;; *) BHS=en ;; esac
m() { if [ "$BHS" = id ]; then echo "$1"; else echo "$2"; fi; }

SUMBER="$(cd "$(dirname "$0")/.." && pwd)"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
APP="$DATA/apd/app"
BIN="$HOME/.local/bin"
YA=0
DEP=1
for a in "$@"; do
    case "$a" in
        --ya|--yes|-y) YA=1 ;;
        --tanpa-dep|--no-deps) DEP=0 ;;
        -h|--help) sed -n '2,10p' "$0"; exit 0 ;;
    esac
done

tanya() {
    [ "$YA" = 1 ] && return 0
    [ -t 0 ] || return 1
    printf '%s [Y/n] ' "$1"
    read -r jawab || return 1
    case "$jawab" in n|N|t|T) return 1 ;; *) return 0 ;; esac
}

# ---------- distro package manager ----------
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

# ---------- what is missing ----------
KURANG=""
command -v python3 >/dev/null 2>&1 || KURANG="$KURANG $P_PY"
tk_ok  || KURANG="$KURANG $P_TK"
ada_zenity || KURANG="$KURANG $P_ZEN"
ser_ok || KURANG="$KURANG $P_SER"
KURANG="$(echo $KURANG)"

if [ -n "$KURANG" ] && [ "$DEP" = 1 ]; then
    if [ -z "$PM" ]; then
        m "Pengelola paket tidak dikenali. Pasang manual: python3, Tkinter, zenity, pyserial." \
          "Package manager not recognized. Install manually: python3, Tkinter, zenity, pyserial."
    else
        m "Paket sistem yang kurang: $KURANG" "Missing system packages: $KURANG"
        if tanya "$(m "Pasang sekarang dengan '$PM' (butuh kata sandi administrator)?" "Install now with '$PM' (needs the administrator password)?")"; then
            SUDO=""
            if [ "$(id -u)" != 0 ]; then
                if command -v sudo >/dev/null 2>&1; then SUDO=sudo
                elif command -v doas >/dev/null 2>&1; then SUDO=doas
                else m "sudo tidak ada. Jalankan sebagai root: $PASANG $KURANG" "sudo not found. Run as root: $PASANG $KURANG"; fi
            fi
            [ "$PM" = apt-get ] && { $SUDO apt-get update || true; }
            # install together; if that fails (e.g. one package missing), try one by one
            $SUDO $PASANG $KURANG || { for p in $KURANG; do $SUDO $PASANG "$p" || m "  (lewati $p)" "  (skipping $p)"; done; }
        else
            m "Dilewati. Perintahnya kalau mau memasang sendiri:  sudo $PASANG $KURANG" \
              "Skipped. Command if you want to install them yourself:  sudo $PASANG $KURANG"
        fi
    fi
fi

command -v python3 >/dev/null 2>&1 || { m "python3 belum ada. APD tidak bisa dipasang." "python3 is missing. APD cannot be installed."; exit 1; }
tk_ok || { m "Tkinter belum ada. Pasang paket '${P_TK:-python3-tk}' lalu jalankan pemasang ini lagi." \
             "Tkinter is missing. Install the package '${P_TK:-python3-tk}' and run this installer again."; exit 1; }

# ---------- copy files ----------
mkdir -p "$APP/assets" "$APP/locale" "$BIN" "$DATA/applications"
# clean the old layout (0.3.x put files directly in $DATA/apd)
rm -f "$DATA/apd/apd_app.py" "$DATA/apd/apd_engine.py"; rm -rf "$DATA/apd/assets"
cp "$SUMBER/apd_app.py" "$SUMBER/apd_engine.py" "$SUMBER/apd_setup.py" "$SUMBER/apd_i18n.py" "$APP/"
rm -rf "$APP/apd_ui"; mkdir -p "$APP/apd_ui"
cp "$SUMBER"/apd_ui/*.py "$APP/apd_ui/"
cp "$SUMBER"/locale/*.json "$APP/locale/"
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
m "APD terpasang di $APP" "APD installed in $APP"
m "Cari 'APD' di menu aplikasi, atau jalankan: $BIN/apd" "Look for 'APD' in the application menu, or run: $BIN/apd"
case ":$PATH:" in *":$BIN:"*) ;; *) m "Catatan: $BIN belum ada di PATH (menu aplikasi tetap berfungsi)." "Note: $BIN is not in your PATH (the application menu still works).";; esac
m "Saat pertama dibuka, APD menawarkan penyiapan otomatis (arduino-cli, folder, dsb.)." \
  "On first launch, APD offers an automatic setup (arduino-cli, folders, etc.)."
