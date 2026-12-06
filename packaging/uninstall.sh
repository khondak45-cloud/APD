#!/bin/sh
# Hapus APD yang dipasang dengan install.sh / pemasang .run.
#   sh uninstall.sh           hapus program saja (arduino-cli unduhan dan pengaturan tetap ada)
#   sh uninstall.sh --bersih  hapus juga data APD (~/.local/share/apd) dan pengaturan (~/.config/apd)
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
rm -rf "$DATA/apd/app" "$HOME/.local/bin/apd" "$DATA/applications/apd.desktop"
for u in 16 24 32 48 64 128 256 512; do rm -f "$DATA/icons/hicolor/${u}x${u}/apps/apd.png"; done
rm -f "$DATA/icons/hicolor/scalable/apps/apd.svg"
if [ "$1" = "--bersih" ]; then
    rm -rf "$DATA/apd" "${XDG_CONFIG_HOME:-$HOME/.config}/apd"
    echo "APD dihapus beserta data dan pengaturannya."
else
    echo "APD dihapus. arduino-cli unduhan ada di $DATA/apd/bin, pengaturan di ~/.config/apd."
    echo "Hapus semuanya dengan: sh uninstall.sh --bersih"
fi
