# APD - Awing Personal Developer

![logo](assets/apd-128.png)

IDE ringan untuk **Arduino** (lewat arduino-cli) dan **ESP-IDF**, ditulis dengan Python + Tkinter.

## Memasang (semua distro Linux)

Unduh `apd-0.4.0-linux.run`, lalu:

```
sh apd-0.4.0-linux.run
```

Pemasang mengenali distro Anda (apt, dnf, pacman, zypper, apk, xbps) dan menawarkan memasang paket sistem yang
kurang (Tkinter, zenity, pyserial). APD sendiri dipasang di folder Anda, **tanpa root**.
Opsi: `--ya` (setuju semuanya), `--tanpa-dep` (jangan sentuh paket sistem), `--ekstrak`.

Alternatif untuk keluarga Debian/Ubuntu/Mint: `sudo apt install ./apd_0.4.0_all.deb`.
Hapus: `sh packaging/uninstall.sh` (tambahkan `--bersih` untuk menghapus juga data dan pengaturan).

## Penyiap otomatis (sekali saja)

Saat APD pertama kali dibuka, ia mengenali sistem Anda (OS, arsitektur, distro) lalu menawarkan:

1. memasang **arduino-cli** build resmi yang cocok (Linux 64bit / ARM64 / ARMv7 / ARMv6 / 32bit), diverifikasi SHA-256,
   disimpan di `~/.local/share/apd/bin` tanpa root
2. membuat folder dan konfigurasi arduino-cli (`~/Arduino`, `~/.arduino15`)
3. (opsional) memasang board ESP32 (unduhan besar)
4. (opsional) izin port serial (grup `dialout`/`uucp`, meminta kata sandi lewat pkexec)

Anda hanya menyetujui. Setelah selesai atau dilewati, penyiap **tidak muncul lagi**. Pengguna lama yang
arduino-cli-nya sudah lengkap tidak ditanya apa pun. Kalau ada langkah gagal (mis. tidak ada internet), APD
bertanya lagi pada pembukaan berikutnya sampai berhasil atau Anda memilih Lewati.
Menjalankannya manual: **Pengaturan > Jalankan penyiap awal lagi**. Windows menyusul.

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
apd_app.py      tampilan Tkinter
assets/         logo (SVG, PNG, ICO)
packaging/      .desktop, install.sh (universal), buat_run.sh, buat_deb.sh
tests/          python3 tests/test_engine.py  dan  tests/test_setup.py
buat_ikon.py    pembuat logo
```

Pengaturan disimpan di `~/.config/apd/config.json`.

## Rencana

- Versi Windows (mesin sudah disiapkan lintas-platform, dukungan ESP-IDF Windows menyusul)
- Logo saat ini sementara; ganti file di `assets/` lalu jalankan `sh packaging/buat_deb.sh`
- Paket AppImage / Flatpak / RPM

## Lisensi

MIT. Lihat berkas [LICENSE](LICENSE). Hak cipta (c) 2026 Alkha.
