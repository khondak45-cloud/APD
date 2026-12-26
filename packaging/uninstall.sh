#!/bin/sh
# Remove APD installed by install.sh / the .run installer. / Hapus APD yang dipasang dengan install.sh atau .run.
#   sh uninstall.sh           remove the program only / hapus program saja
#   sh uninstall.sh --bersih  also remove APD data (~/.local/share/apd) and settings (~/.config/apd) (--purge)
case "${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}" in id*|in_*) BHS=id ;; *) BHS=en ;; esac
m() { if [ "$BHS" = id ]; then echo "$1"; else echo "$2"; fi; }
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
rm -rf "$DATA/apd/app" "$HOME/.local/bin/apd" "$DATA/applications/apd.desktop"
for u in 16 24 32 48 64 128 256 512; do rm -f "$DATA/icons/hicolor/${u}x${u}/apps/apd.png"; done
rm -f "$DATA/icons/hicolor/scalable/apps/apd.svg"
if [ "$1" = "--bersih" ] || [ "$1" = "--purge" ]; then
    rm -rf "$DATA/apd" "${XDG_CONFIG_HOME:-$HOME/.config}/apd"
    m "APD dihapus beserta data dan pengaturannya." "APD removed together with its data and settings."
else
    m "APD dihapus. arduino-cli unduhan ada di $DATA/apd/bin, pengaturan di ~/.config/apd." \
      "APD removed. The downloaded arduino-cli is in $DATA/apd/bin, settings are in ~/.config/apd."
    m "Hapus semuanya dengan: sh uninstall.sh --bersih" "Remove everything with: sh uninstall.sh --purge"
fi
