# Catatan versi

## 0.4.0
- Penyiap awal otomatis (sekali saja): mengenali OS/arsitektur/distro, memasang arduino-cli resmi
  (checksum SHA-256), membuat folder dan konfigurasi, opsional board ESP32 dan izin port serial.
- Pemasang universal Linux (`apd-<versi>-linux.run`) yang mengenali apt, dnf, pacman, zypper, apk, xbps.
- Config pindah ke `~/.config/apd/config.json`.

## 0.3.0
- Mesin dipisah ke `apd_engine.py` (bisa diuji tanpa layar).
- Dukungan ESP-IDF: proyek, target chip, build/flash, menuconfig di terminal.
- Serial monitor dua arah berbasis pyserial; Stop mematikan seluruh proses anak.
- Upload memakai `compile --upload`; port diperbarui otomatis setelah upload.
- Diagnosa lingkungan, logo, paket .deb.

## 0.2
- Tema cerah/gelap, ikon, editor dengan warna sintaks, pasangan kurung otomatis, saran kata, tab banyak file.
