# APD — Awing Personal Developer

**Bahasa Indonesia** · [English](README.en.md)

<div align="center">
  <img src="assets/apd-128.png" alt="APD official logo" width="112">
  <p><strong>IDE ringan untuk Arduino, ESP32, dan ESP-IDF.</strong></p>
</div>

APD adalah lingkungan pengembangan ringan untuk mengedit proyek, melakukan compile dan upload, serta memantau komunikasi serial melalui satu antarmuka. APD ditulis dengan Python dan Tkinter, dengan fokus pada alur kerja yang praktis untuk pengembangan embedded.

## Fitur utama

- Editor kode dan pengelolaan file proyek.
- Integrasi Arduino CLI untuk compile dan upload.
- Dukungan alur kerja ESP-IDF.
- Pemilihan board dan port serial.
- Serial Monitor dan panel Output.
- Antarmuka Bahasa Indonesia dan English.

## Unduh

Unduh paket yang tersedia melalui [GitHub Releases](https://github.com/khondak45-cloud/APD/releases).

## Instalasi Windows

Paket Windows yang disiapkan untuk versi 0.7.0 adalah **apd-windows-installer.zip**, yang berisi installer **apd-0.7.0-setup.exe**.

1. Buka [GitHub Releases](https://github.com/khondak45-cloud/APD/releases).
2. Unduh `apd-windows-installer.zip`.
3. Ekstrak ZIP ke folder pilihan.
4. Jalankan `apd-0.7.0-setup.exe`.
5. Ikuti instruksi installer hingga selesai, lalu buka APD dari shortcut atau lokasi instalasinya.

**Penting:** paket Windows yang benar berisi installer `.exe`, bukan source code proyek. Arsip ZIP yang sebelumnya sempat diunggah keliru karena berisi source code. Unggahan tersebut diperbaiki dengan paket ZIP installer yang benar.

### Toolchain untuk compile dan upload

APD merupakan antarmuka pengembangan; toolchain yang diperlukan tetap harus tersedia sesuai jenis proyek:

- Arduino: Arduino CLI dan core board yang sesuai.
- ESP32: paket board ESP32 yang sesuai.
- ESP-IDF: instalasi ESP-IDF; Git mungkin diperlukan oleh setup yang digunakan.
- Driver USB-to-serial sesuai chip pada board mungkin perlu dipasang di Windows.

Port board biasanya muncul sebagai nama COM, misalnya `COM3` atau `COM4`.

## Mengapa Windows 0.7.0 tersedia sebelum Linux 0.6.0?

Paket Windows 0.7.0 dapat disiapkan lebih awal karena ada beberapa perubahan kecil dan optimasi pada proses pengembangan serta packaging Windows. Perubahan tersebut memungkinkan paket Windows dipersiapkan tanpa menunggu seluruh pembaruan Linux selesai.

Nomor versi menunjukkan kesiapan paket pada masing-masing platform; karena itu, nomor versi Windows dan Linux tidak selalu harus dirilis bersamaan.

## Instalasi Linux

Unduh paket Linux yang sesuai dari [GitHub Releases](https://github.com/khondak45-cloud/APD/releases). Untuk paket universal `.run`, jalankan:

```bash
sh ./nama-paket-apd.run
```

Untuk paket Debian `.deb`:

```bash
sudo apt install ./nama-paket-apd.deb
```

Ganti nama contoh dengan nama file paket yang benar-benar diunduh.

## Penggunaan dasar

1. Buat atau buka sketch/proyek.
2. Pilih board dan port yang sesuai.
3. Edit kode di editor.
4. Jalankan Compile untuk membangun program.
5. Jalankan Upload untuk mengirim program ke board.
6. Gunakan Serial Monitor untuk melihat keluaran serial.

## Pintasan keyboard

| Pintasan | Fungsi |
|---|---|
| `Ctrl+N` / `Ctrl+O` / `Ctrl+S` | Sketch baru / Buka / Simpan semua |
| `Ctrl+Shift+N` | File baru di proyek |
| `Ctrl+R` / `Ctrl+U` / `Ctrl+Shift+U` | Compile / Upload / Upload + Monitor |
| `Ctrl+Space` | Saran kata |
| `Ctrl+D`, `Alt+Atas/Bawah`, `Ctrl+/` | Duplikat baris, pindah baris, komentar |
| `Ctrl+F`, `Ctrl+W` | Cari, tutup tab |

Klik dua kali baris `error` di tab Output untuk menuju baris terkait.

## Bahasa

APD menyediakan Bahasa Indonesia dan English. Pengaturan bahasa tersedia melalui **Pengaturan > Bahasa / Language** dan berlaku setelah aplikasi dibuka ulang.

## Kontribusi

Laporan bug, saran fitur, perbaikan dokumentasi, dan pull request dipersilakan.

- [Repository](https://github.com/khondak45-cloud/APD)
- [Issues](https://github.com/khondak45-cloud/APD/issues)
- [Releases](https://github.com/khondak45-cloud/APD/releases)

Saat melaporkan masalah, sertakan versi APD, sistem operasi, board, pesan error, dan langkah untuk mereproduksi masalah. Jangan sertakan kredensial atau informasi pribadi.

## Lisensi

GNU GPL v3 atau yang lebih baru (GPL-3.0-or-later). Lihat [LICENSE](LICENSE) untuk ketentuan lengkap.
