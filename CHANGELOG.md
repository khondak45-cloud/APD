# Catatan versi / Changelog

## 0.7.0
- OTA: waktu pencarian board 10 detik, petunjuk saat gagal, kata sandi disamarkan di Output. / OTA: 10 s discovery, failure hints, password masked.
- Contoh program. / Example programs.
- Windows (percobaan): build .exe dan installer lewat GitHub Actions. / Experimental Windows installer.

## 0.6.2
- Perbaikan upload OTA: compile dulu, lalu `arduino-cli upload`. / Fixed OTA upload (compile, then upload).

## 0.6.1
- Upload OTA: ketik IP board di kotak port. / OTA upload: type the board IP in the port box.
- Serial Monitor: diagram batang. / Bar chart in Serial Monitor.
- Ringkasan ukuran program dan RAM dalam KB/MB. / Readable size summary.

## 0.6.0
- Lisensi berganti dari MIT ke GPL-3.0-or-later. / License changed from MIT to GPL-3.0-or-later.
- Perbaikan: penyiap gagal mengunduh arduino-cli (nama berkas checksum salah). Gangguan jaringan diulang 3 kali.
  / Fixed the arduino-cli download failing on the checksum file name; network hiccups are retried.
- Port terdeteksi otomatis, hanya nama port asli, kosong kalau tidak ada board. / Automatic port detection.
- Pemasangan ESP-IDF dari penyiap atau panel ESP-IDF. / Optional ESP-IDF installation.
- Dukungan Windows (percobaan, belum diuji di Windows asli). / Experimental Windows support.
- Tampilan dipecah ke paket `apd_ui/`. / UI code split into `apd_ui/`.

## 0.5.0
- Multi bahasa: Bahasa Indonesia dan English (`locale/*.json`, mudah menambah bahasa). Bawaan mengikuti bahasa sistem;
  pengguna lama tetap Indonesia sampai memilih sendiri. Pilihan ada di Pengaturan > Bahasa / Language.
  / Multi-language: Indonesian and English (add more via `locale/*.json`). Follows the system language by default.
- Pemasang shell (`install.sh`, `.run`) dan README dua bahasa. / Bilingual shell installers and README.
- Akhiran baris serial monitor disimpan sebagai kunci tetap (tidak tergantung bahasa).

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
