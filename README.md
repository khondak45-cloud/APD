# APD - Awing Personal Developer

**Bahasa Indonesia** · [English](README.en.md)

![logo](assets/apd-128.png)

**IDE ringan untuk Arduino dan ESP32** di Linux (Windows: percobaan). Compile dan upload sketch lewat **arduino-cli**,
bangun proyek **ESP-IDF**, dan pantau board dengan **Serial Monitor**. Alternatif ringan Arduino IDE untuk laptop lama,
ditulis dengan Python + Tkinter. Mendukung ESP32, ESP32-S3, ESP32-C3, dan board Arduino.

![Tampilan APD](docs/tampilan.png)

## Permohonan maaf

Saya sempat salah paham soal versi Windows: berkas `apd-*-windows.zip` ternyata masih source code mentah, bukan aplikasi siap pakai. Python harus dipasang dulu, lalu jalankan `packaging\pasang_windows.bat`. Mohon maaf kalau membingungkan. Installer `.exe` sedang disiapkan dan belum diuji. — Alkha

## Baru di 0.7.0

- OTA: pencarian board 10 detik, petunjuk saat gagal, kata sandi disamarkan di Output.
- Contoh program (panel **Berkas > Contoh program...**): Blink, HaloSerial, PindaiWiFi, DasarOTA.
- Installer Windows lewat GitHub Actions (percobaan).

## Upload OTA

Upload sketch yang berisi ArduinoOTA lewat USB sekali. Setelah itu ketik IP board di kotak port, klik Upload, lalu masukkan kata sandi OTA.

## Memperbarui

Pasang versi baru di atas versi lama: `sudo apt install ./apd_0.7.0_all.deb` atau `sh apd-0.7.0-linux.run`. Pakai cara yang sama dengan pemasangan pertama.

## Build installer Windows

Push ke GitHub, buka tab **Actions > windows**, lalu unduh artifact `apd-windows-installer`.

## Memasang (semua distro Linux)

Unduh `apd-0.6.2-linux.run`, lalu:

```
sh apd-0.6.2-linux.run
```

Pemasang mengenali distro Anda (apt, dnf, pacman, zypper, apk, xbps) dan menawarkan memasang paket sistem yang
kurang (Tkinter, zenity, pyserial). APD sendiri dipasang di folder Anda, **tanpa root**.
Opsi: `--ya` (setuju semuanya), `--tanpa-dep` (jangan sentuh paket sistem), `--ekstrak`.

Alternatif untuk keluarga Debian/Ubuntu/Mint: `sudo apt install ./apd_0.6.2_all.deb`.
Hapus: `sh packaging/uninstall.sh` (tambahkan `--bersih` untuk menghapus juga data dan pengaturan).

## Penyiap otomatis (sekali saja)

Saat APD pertama kali dibuka, ia mengenali sistem Anda (OS, arsitektur, distro) lalu menawarkan:

1. memasang **arduino-cli** build resmi yang cocok (Linux 64bit / ARM64 / ARMv7 / ARMv6 / 32bit), diverifikasi SHA-256,
   disimpan di `~/.local/share/apd/bin` tanpa root
2. membuat folder dan konfigurasi arduino-cli (`~/Arduino`, `~/.arduino15`)
3. (opsional) memasang board ESP32 (unduhan besar)
4. (opsional) memasang ESP-IDF (beberapa GB, tidak dicentang secara bawaan; bisa juga lewat panel **ESP-IDF**)
5. (opsional) izin port serial (grup `dialout`/`uucp`, meminta kata sandi lewat pkexec)

Anda hanya menyetujui. Setelah selesai atau dilewati, penyiap **tidak muncul lagi**. Pengguna lama yang
arduino-cli-nya sudah lengkap tidak ditanya apa pun. Kalau ada langkah gagal (mis. tidak ada internet), APD
bertanya lagi pada pembukaan berikutnya sampai berhasil atau Anda memilih Lewati.
Menjalankannya manual: **Pengaturan > Jalankan penyiap awal lagi**. 
## Port serial

Board terdeteksi otomatis saat dicolok atau dicabut. Daftar port hanya berisi nama aslinya (mis. `/dev/ttyUSB0`, `COM3`)
dan kosong kalau tidak ada board.

## Windows (percobaan)

Belum diuji di Windows asli. pasang Python 3 (dengan tcl/tk), ekstrak `apd-0.6.2-windows.zip`, lalu jalankan `packaging\pasang_windows.bat`. Untuk ESP-IDF juga perlu Git.

## Bahasa

APD tersedia dalam **Bahasa Indonesia** dan **English**. Secara bawaan mengikuti bahasa sistem; ubah di
**Pengaturan > Bahasa / Language** (berlaku setelah APD dibuka ulang). Menambah bahasa lain: salin
`locale/en.json` menjadi `locale/<kode>.json`, terjemahkan nilainya, lalu jalankan `python3 tests/cek_terjemahan.py`.
Pengguna lama tetap berbahasa Indonesia sampai mereka memilih sendiri.

## Yang dibutuhkan

| Keperluan | Cara |
|---|---|
| Sketch Arduino | `arduino-cli` + core board (mis. `arduino-cli core install esp32:esp32`) |
| Proyek ESP-IDF | ESP-IDF terpasang (`./install.sh` di folder ESP-IDF, mis. `~/esp/esp-idf`) |
| Izin port serial | `sudo usermod -aG dialout $USER`, lalu logout dan login |

Tidak yakin apa yang kurang? Buka **Pengaturan > Diagnosa**.

## Memakai ESP-IDF

1. Buka panel **ESP-IDF** di samping. Kalau ESP-IDF tidak ditemukan otomatis, pilih foldernya (yang berisi `export.sh`).
2. **Proyek ESP-IDF baru...** membuat kerangka proyek (CMakeLists.txt + main/main.c), atau **Buka proyek ESP-IDF...**.
   Membuka file apa pun di dalam proyek ESP-IDF juga otomatis mengaktifkan mode ESP-IDF.
3. Pilih chip lalu **Set target**. **Konfigurasi (menuconfig)** terbuka di jendela terminal.
4. Tombol di toolbar: **Compile** = build, **Upload** = flash, **Jalankan** = flash lalu buka Serial Monitor.
5. File `.c`/`.cpp` baru di `main/` otomatis didaftarkan ke `main/CMakeLists.txt`.

## Tombol dan pintasan

| | |
|---|---|
| Ctrl+N / Ctrl+O / Ctrl+S | Sketch baru / Buka / Simpan semua |
| Ctrl+Shift+N | File baru di proyek |
| Ctrl+R / Ctrl+U / Ctrl+Shift+U | Compile / Upload / Upload + Monitor |
| Ctrl+Space | Saran kata |
| Ctrl+D, Alt+Atas/Bawah, Ctrl+/ | Duplikat baris, pindah baris, komentar |
| Ctrl+F, Ctrl+W | Cari, tutup tab (klik tengah pada tab juga bisa) |

Klik dua kali baris `error` di tab Output untuk loncat ke barisnya.

## Susunan kode

```
apd_engine.py   mesin: config, proses, arduino-cli, ESP-IDF, serial (tanpa Tkinter, ada uji unit)
apd_setup.py    penyiap awal: deteksi sistem, unduh arduino-cli terverifikasi, setup (ada uji unit)
apd_i18n.py     terjemahan antarmuka (katalog di locale/*.json)
apd_app.py      jendela utama Tkinter
apd_ui/         editor, panel, penyiap, ikon, tema, widget
assets/         logo (SVG, PNG, ICO)
packaging/      .desktop, install.sh (universal), buat_run.sh, buat_deb.sh
tests/          test_engine.py, test_setup.py, test_i18n.py, cek_terjemahan.py, cek_nama.py
tools/          alat pembungkus teks terjemahan
buat_ikon.py    pembuat logo
```

Pengaturan disimpan di `~/.config/apd/config.json`.

## Rencana

- Menguji dan merapikan dukungan Windows
- Logo saat ini sementara; ganti file di `assets/` lalu jalankan `sh packaging/buat_deb.sh`
- Paket AppImage / Flatpak / RPM

## Lisensi

GNU GPL v3 atau yang lebih baru (GPL-3.0-or-later). Lihat berkas [LICENSE](LICENSE). Hak cipta (c) 2026 Alkha.
Versi 0.5.0 dan sebelumnya yang sudah dirilis dengan MIT tetap berlisensi MIT.
