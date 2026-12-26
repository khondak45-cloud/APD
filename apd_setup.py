# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Alkha
"""apd_setup.py - Penyiap otomatis APD (tanpa Tkinter, bisa diuji).

Dijalankan SEKALI saat APD pertama kali dibuka:
  1. mengenali sistem (OS, arsitektur, distro) dan memilih build arduino-cli yang tepat
  2. mengunduh arduino-cli dari rilis resmi, memverifikasi checksum SHA-256, memasangnya di folder pengguna
  3. membuat folder dan konfigurasi arduino-cli
  4. (opsional) memasang board ESP32
  5. (opsional) memberi izin port serial
Pengguna hanya diminta menyetujui. Semua langkah berjalan tanpa hak root, kecuali izin port serial
(lewat jendela kata sandi pkexec).
"""
import getpass
import hashlib
import http.client
import importlib.util
import json
import os
import platform
import re
import shutil
import stat
import sys
import tarfile
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zipfile

import apd_engine as E
from apd_i18n import tr

BASIS_GITHUB = os.environ.get("APD_BASIS_GITHUB", "https://github.com")
BASIS_API = os.environ.get("APD_BASIS_API", "https://api.github.com")
URL_ESP32_INDEX = "https://espressif.github.io/arduino-esp32/package_esp32_index.json"
UA = "APD/" + E.VERSI
BATAS_BIN = 300 * 1024 * 1024  # biner arduino-cli tidak mungkin lebih besar dari ini


class GalatSetup(Exception):
    """Kesalahan yang pesannya sudah ramah untuk ditampilkan ke pengguna."""


# =========================================================================
# 1. MENGENALI SISTEM
# =========================================================================
PETA_ARCH = {"x86_64": "64bit", "amd64": "64bit", "aarch64": "ARM64", "arm64": "ARM64",
             "armv7l": "ARMv7", "armv8l": "ARMv7", "armv7": "ARMv7", "armv6l": "ARMv6",
             "i386": "32bit", "i686": "32bit", "x86": "32bit"}
PETA_OS = {"Linux": "Linux", "Darwin": "macOS", "Windows": "Windows"}

# Paket sistem yang dibutuhkan APD per pengelola paket: (tkinter, zenity, pyserial)
PAKET_DEP = {
    "apt-get": ["python3-tk", "zenity", "python3-serial"],
    "dnf": ["python3-tkinter", "zenity", "python3-pyserial"],
    "pacman": ["tk", "zenity", "python-pyserial"],
    "zypper": ["python3-tk", "zenity", "python3-pyserial"],
    "apk": ["py3-tkinter", "zenity", "py3-serial"],
    "xbps-install": ["python3-tkinter", "zenity", "python3-pyserial"],
}


def baca_os_release(path="/etc/os-release"):
    hasil = {}
    try:
        with open(path, encoding="utf-8") as f:
            for baris in f:
                if "=" in baris and not baris.startswith("#"):
                    k, v = baris.rstrip("\n").split("=", 1)
                    hasil[k] = v.strip().strip('"')
    except OSError:
        pass
    return hasil


def deteksi_sistem():
    """Kamus: os, mesin, arch (nama build arduino-cli), distro, pengelola_paket, didukung."""
    sistem = platform.system()
    mesin = platform.machine().lower()
    arch = PETA_ARCH.get(mesin)
    # userland 32-bit di atas kernel 64-bit (mis. Raspberry Pi OS 32-bit): pakai build 32-bit
    if sys.maxsize <= 2 ** 32:
        if arch == "ARM64":
            arch = "ARMv7"
        elif arch == "64bit":
            arch = "32bit"
    os_nama = PETA_OS.get(sistem)
    rel = baca_os_release() if sistem == "Linux" else {}
    pengelola = next((p for p in PAKET_DEP if shutil.which(p)), None)
    return dict(os=os_nama, sistem=sistem, mesin=mesin, arch=arch,
                distro_id=rel.get("ID", ""), distro_mirip=rel.get("ID_LIKE", ""),
                distro=rel.get("PRETTY_NAME") or sistem, pengelola_paket=pengelola,
                didukung=bool(os_nama and arch))


def ringkas_sistem(s):
    return tr("{0} · {1}").format(s['distro'], s['mesin']) + (tr(" · build arduino-cli: {0}_{1}").format(s['os'], s['arch']) if s["didukung"] else "")


def nama_arsip(versi, s):
    ekstensi = "zip" if s["os"] == "Windows" else "tar.gz"
    return f"arduino-cli_{versi}_{s['os']}_{s['arch']}.{ekstensi}"


# =========================================================================
# 2. MENGUNDUH arduino-cli
# =========================================================================
JEDA_ULANG = (1, 3)  # detik; tiga kali percobaan


def _coba(fungsi, pesan_http, pesan_lain, url):
    """Ulangi kalau gangguan sementara (jaringan putus, server 5xx). 404 dsb. langsung dilaporkan."""
    for jeda in (*JEDA_ULANG, None):
        try:
            return fungsi()
        except urllib.error.HTTPError as e:
            if jeda is None or not (e.code >= 500 or e.code == 429):
                raise GalatSetup(pesan_http.format(e.code, url)) from e
        except (urllib.error.URLError, http.client.HTTPException, OSError) as e:
            if jeda is None:
                raise GalatSetup(pesan_lain.format(e)) from e
        time.sleep(jeda)


def _ambil_teks(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA})

    def ambil():
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", "replace")
    return _coba(ambil, tr("Gagal mengambil data (HTTP {0}): {1}"), tr("Tidak bisa terhubung ke internet: {0}"), url)


class _TanpaRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def versi_terbaru(repo="arduino/arduino-cli"):
    """Versi rilis terbaru: dari pengalihan 'releases/latest' (tanpa batas API), cadangan: API GitHub."""
    try:
        req = urllib.request.Request(f"{BASIS_GITHUB}/{repo}/releases/latest", headers={"User-Agent": UA})
        urllib.request.build_opener(_TanpaRedirect).open(req, timeout=20)
    except urllib.error.HTTPError as e:
        m = re.search(r"/tag/v?([0-9][^/\s?]*)$", e.headers.get("Location", "") or "")
        if m:
            return m.group(1)
    except (urllib.error.URLError, OSError):
        pass
    try:
        tag = json.loads(_ambil_teks(f"{BASIS_API}/repos/{repo}/releases/latest")).get("tag_name", "")
        if tag:
            return tag.lstrip("v")
    except (GalatSetup, json.JSONDecodeError):
        pass
    raise GalatSetup(tr("Tidak bisa menentukan versi arduino-cli terbaru. Periksa koneksi internet."))


def cari_hash(teks_checksum, nama):
    for baris in teks_checksum.splitlines():
        bagian = baris.split()
        if len(bagian) >= 2 and bagian[-1].lstrip("*") == nama:
            return bagian[0].lower()
    return None


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    return h.hexdigest()


def unduh(url, tujuan, progres=None, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA})

    def ambil():
        with urllib.request.urlopen(req, timeout=timeout) as r, open(tujuan, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            terima = 0
            while True:
                blok = r.read(65536)
                if not blok:
                    break
                f.write(blok)
                terima += len(blok)
                if progres:
                    progres(terima, total)
        if total and terima < total:
            raise OSError(tr("unduhan terputus"))
    _coba(ambil, tr("Unduhan gagal (HTTP {0}): {1}"), tr("Unduhan gagal: {0}"), url)


def ambil_checksum(dasar, versi):
    """Nama berkas checksum resmi: '<versi>-checksums.txt'. Nama lama dipakai sebagai cadangan."""
    galat = None
    for nama in (f"{versi}-checksums.txt", f"arduino-cli_{versi}_checksums.txt"):
        try:
            return _ambil_teks(f"{dasar}/{nama}")
        except GalatSetup as e:
            galat = galat or e
    raise GalatSetup(tr("{0}\nAlternatif: pasang arduino-cli manual dari arduino.github.io/arduino-cli, "
                        "lalu isi lokasinya di Pengaturan.").format(galat))


def ekstrak_biner(arsip, tujuan):
    """Ambil HANYA berkas 'arduino-cli' dari arsip (nama anggota lain, termasuk '../', diabaikan)."""
    nama_biner = "arduino-cli.exe" if arsip.endswith(".zip") else "arduino-cli"
    sementara = tujuan + ".baru"
    try:
        if arsip.endswith(".zip"):
            with zipfile.ZipFile(arsip) as z:
                anggota = next((i for i in z.infolist() if os.path.basename(i.filename) == nama_biner), None)
                if not anggota or anggota.file_size > BATAS_BIN:
                    raise GalatSetup(tr("Arsip tidak berisi arduino-cli."))
                with z.open(anggota) as src, open(sementara, "wb") as dst:
                    shutil.copyfileobj(src, dst)
        else:
            with tarfile.open(arsip) as t:
                anggota = next((m for m in t.getmembers()
                                if m.isfile() and os.path.basename(m.name) == nama_biner), None)
                if not anggota or anggota.size > BATAS_BIN:
                    raise GalatSetup(tr("Arsip tidak berisi arduino-cli."))
                with t.extractfile(anggota) as src, open(sementara, "wb") as dst:
                    shutil.copyfileobj(src, dst)
        os.chmod(sementara, 0o755)
        os.replace(sementara, tujuan)
    except (tarfile.TarError, zipfile.BadZipFile, EOFError) as e:
        raise GalatSetup(tr("Arsip rusak: {0}").format(e)) from e
    finally:
        if os.path.exists(sementara):
            os.remove(sementara)


def pasang_arduino_cli(s, folder_bin=None, progres=None, log=print, versi=None):
    """Unduh, verifikasi, dan pasang arduino-cli. Mengembalikan (path, versi)."""
    if not s["didukung"]:
        raise GalatSetup(tr("Arsitektur {0} belum didukung penyiap otomatis. Pasang arduino-cli manual dari arduino.github.io/arduino-cli.").format(s['mesin']))
    folder_bin = folder_bin or E.folder_bin_apd()
    log(tr("Mencari versi arduino-cli terbaru...\n"))
    versi = versi or versi_terbaru()
    nama = nama_arsip(versi, s)
    dasar = f"{BASIS_GITHUB}/arduino/arduino-cli/releases/download/v{versi}"
    log(tr("Versi {0}, build {1}_{2}\nMengambil checksum resmi...\n").format(versi, s['os'], s['arch']))
    hash_resmi = cari_hash(ambil_checksum(dasar, versi), nama)
    if not hash_resmi:
        raise GalatSetup(tr("Checksum untuk {0} tidak ditemukan di rilis {1}.").format(nama, versi))
    tmp = tempfile.mkdtemp(prefix="apd_setup_")
    try:
        arsip = os.path.join(tmp, nama)
        log(tr("Mengunduh {0}...\n").format(nama))
        unduh(f"{dasar}/{nama}", arsip, progres)
        if sha256_file(arsip) != hash_resmi:
            raise GalatSetup(tr("Checksum SHA-256 tidak cocok. Unduhan dibatalkan demi keamanan."))
        log(tr("Checksum cocok.\n"))
        os.makedirs(folder_bin, exist_ok=True)
        tujuan = os.path.join(folder_bin, "arduino-cli.exe" if s["os"] == "Windows" else "arduino-cli")
        ekstrak_biner(arsip, tujuan)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    uji = E.jalankan_teks([tujuan, "version"], timeout=20)
    if not uji or "arduino-cli" not in uji.lower():
        raise GalatSetup(tr("arduino-cli terunduh tetapi tidak bisa dijalankan di sistem ini."))
    log(tr("Terpasang: {0}\n").format(tujuan))
    return tujuan, versi


# =========================================================================
# 3. FOLDER, KONFIGURASI, CORE, IZIN
# =========================================================================
def folder_sketch_bawaan():
    return os.path.join(os.path.expanduser("~"), "Arduino")


def config_arduino_ada():
    home = os.path.expanduser("~")
    folder = [os.path.join(home, ".arduino15")]
    if E.ON_WINDOWS:
        folder.append(os.path.join(os.environ.get("LOCALAPPDATA") or home, "Arduino15"))
    return any(os.path.isfile(os.path.join(d, "arduino-cli.yaml")) for d in folder)


def siapkan_folder():
    for d in (E.folder_data(), E.folder_bin_apd(), folder_sketch_bawaan()):
        os.makedirs(d, exist_ok=True)


def jalankan_blok(cmd, log, env=None, batas=3600):
    """Jalankan perintah dan tunggu selesai (dipanggil dari thread pekerja). Mengembalikan kode keluar."""
    selesai, hasil = threading.Event(), {}
    pr = E.Proses(cmd, env=env)
    try:
        pr.mulai(log, lambda k: (hasil.setdefault("k", k), selesai.set()))
    except OSError as e:
        raise GalatSetup(tr("Tidak bisa menjalankan {0}: {1}").format(cmd[0], e)) from e
    if not selesai.wait(batas):
        pr.hentikan()
        raise GalatSetup(tr("Waktu habis."))
    return hasil["k"]


def config_init(exe, log, env=None):
    if config_arduino_ada():
        log(tr("Konfigurasi arduino-cli sudah ada.\n"))
        return
    kode = jalankan_blok([exe, "config", "init"], log, env, batas=60)
    if kode != 0:
        raise GalatSetup(tr("'arduino-cli config init' gagal (kode {0}).").format(kode))


def tambah_url_esp32(exe, log, env=None):
    teks = E.jalankan_teks([exe, "config", "get", "board_manager.additional_urls"], env=env) or ""
    if URL_ESP32_INDEX in teks:
        return
    kode = jalankan_blok([exe, "config", "add", "board_manager.additional_urls", URL_ESP32_INDEX], log, env, batas=60)
    if kode != 0:
        raise GalatSetup(tr("Gagal menambahkan alamat indeks board ESP32."))


def pasang_core_esp32(exe, log, env=None):
    tambah_url_esp32(exe, log, env)
    log(tr("Memperbarui indeks board...\n"))
    if jalankan_blok([exe, "core", "update-index"], log, env, batas=600) != 0:
        raise GalatSetup(tr("Gagal memperbarui indeks board. Cek koneksi internet."))
    log(tr("Memasang core esp32:esp32 (unduhan besar, mohon sabar)...\n"))
    if jalankan_blok([exe, "core", "install", "esp32:esp32"], log, env, batas=7200) != 0:
        raise GalatSetup(tr("Gagal memasang core esp32:esp32."))


def perbaiki_izin_serial(log):
    grup, anggota = E.grup_port_serial()
    if not grup or anggota:
        return
    user = getpass.getuser()
    if not shutil.which("pkexec"):
        raise GalatSetup(tr("Jalankan di terminal: sudo usermod -aG {0} {1}  (lalu login ulang)").format(grup, user))
    log(tr("Meminta izin untuk menambahkan {0} ke grup {1}...\n").format(user, grup))
    kode = jalankan_blok(["pkexec", "usermod", "-aG", grup, user], log, batas=300)
    if kode != 0:
        raise GalatSetup(tr("Izin tidak diberikan atau gagal (kode {0}). Alternatif: sudo usermod -aG {1} {2}").format(kode, grup, user))
    log(tr("Berhasil. Logout lalu login lagi agar izin port serial berlaku.\n"))


# =========================================================================
# ESP-IDF
# =========================================================================
URL_IDF = "https://github.com/espressif/esp-idf.git"
CHIP_IDF = "esp32,esp32s2,esp32s3,esp32c3,esp32c6"
RUANG_IDF = 5 * 1024 ** 3
PERINTAH_ALAT = {
    "apt-get": "sudo apt install git cmake ninja-build flex bison gperf python3-venv libffi-dev libssl-dev dfu-util libusb-1.0-0",
    "dnf": "sudo dnf install git cmake ninja-build flex bison gperf python3 libffi-devel openssl-devel dfu-util libusb1",
    "pacman": "sudo pacman -S --needed git cmake ninja flex bison gperf python dfu-util libusb",
}


def folder_idf_bawaan():
    return os.path.join(os.path.expanduser("~"), "esp", "esp-idf")


def alat_idf_kurang():
    """Program sistem yang harus ada sebelum ESP-IDF bisa dipasang."""
    if E.ON_WINDOWS:
        return [] if shutil.which("git") else ["git"]
    kurang = [n for n in ("git", "cmake", "flex", "bison", "gperf") if not shutil.which(n)]
    if not (shutil.which("ninja") or shutil.which("ninja-build")):
        kurang.append("ninja")
    if not (importlib.util.find_spec("venv") and importlib.util.find_spec("ensurepip")):
        kurang.append("python3-venv")
    return kurang


def _hapus_folder(path):
    def paksa(fungsi, p, _):  # git di Windows membuat berkas hanya-baca
        os.chmod(p, stat.S_IWRITE)
        fungsi(p)
    if os.path.isdir(path):
        shutil.rmtree(path, onerror=paksa)


def pasang_idf(s, log=print, env=None, tujuan=None, versi=None):
    """Unduh (kalau belum ada) lalu pasang ESP-IDF rilis terbaru. Mengembalikan foldernya."""
    tujuan = tujuan or folder_idf_bawaan()
    kurang = alat_idf_kurang()
    if kurang:
        saran = PERINTAH_ALAT.get(s.get("pengelola_paket"), "")
        if E.ON_WINDOWS:
            saran = "https://git-scm.com/download/win"
        raise GalatSetup(tr("Program berikut belum ada: {0}\nPasang dulu, lalu coba lagi:\n{1}").format(", ".join(kurang), saran))
    if not E._idf_valid(tujuan):
        if os.path.exists(tujuan) and (not os.path.isdir(tujuan) or os.listdir(tujuan)):
            raise GalatSetup(tr("Folder {0} sudah ada tetapi bukan ESP-IDF yang utuh. Pindahkan dulu folder itu.").format(tujuan))
        induk = os.path.dirname(tujuan)
        os.makedirs(induk, exist_ok=True)
        if shutil.disk_usage(induk).free < RUANG_IDF:
            raise GalatSetup(tr("Ruang disk kurang. ESP-IDF butuh sekitar 5 GB kosong."))
        versi = versi or versi_terbaru("espressif/esp-idf")
        sementara = tujuan + ".parsial"
        _hapus_folder(sementara)
        log(tr("Mengunduh ESP-IDF v{0} (besar, bisa lama)...\n").format(versi))
        try:
            kode = jalankan_blok(["git", "clone", "--depth", "1", "--branch", f"v{versi}", "--recursive",
                                  "--shallow-submodules", URL_IDF, sementara], log, env, batas=7200)
            if kode != 0:
                raise GalatSetup(tr("Unduhan ESP-IDF gagal (kode {0}). Cek koneksi internet lalu coba lagi.").format(kode))
            if os.path.isdir(tujuan):
                os.rmdir(tujuan)
            os.rename(sementara, tujuan)
        finally:
            _hapus_folder(sementara)
    log(tr("Memasang alat ESP-IDF...\n"))
    perintah = (["cmd", "/d", "/c", os.path.join(tujuan, "install.bat"), CHIP_IDF] if E.ON_WINDOWS
                else ["bash", os.path.join(tujuan, "install.sh"), CHIP_IDF])
    if jalankan_blok(perintah, log, env, batas=7200) != 0:
        raise GalatSetup(tr("Pemasangan alat ESP-IDF gagal. Lihat catatan di atas, lalu coba lagi."))
    return tujuan


def langkah_idf(bawaan=False):
    return dict(id="esp_idf", wajib=False, bawaan=bawaan, judul=tr("Pasang ESP-IDF"),
                ket=tr("Unduhan beberapa GB ke {0}. Hanya perlu untuk proyek ESP-IDF.").format(folder_idf_bawaan()))


def susun_rencana(cfg, s):
    """Daftar langkah yang berlaku untuk sistem ini. 'wajib': tanpa ini APD belum bisa dipakai."""
    if not s["os"]:
        return []
    exe = E.ArduinoCLI(cfg.get("arduino_cli", "")).exe
    langkah = []
    if not exe:
        langkah.append(dict(id="arduino_cli", wajib=True, judul=tr("Pasang arduino-cli"),
                            ket=(tr("Mengunduh build resmi ") + (tr("{0}_{1}").format(s['os'], s['arch']) if s["didukung"] else tr("(arsitektur belum didukung)"))
                                 + tr(" (±15 MB), diverifikasi SHA-256, disimpan di ") + E.folder_bin_apd())))
    if not config_arduino_ada():
        langkah.append(dict(id="config", wajib=True, judul=tr("Buat folder dan konfigurasi"),
                            ket=tr("Membuat {0} dan konfigurasi arduino-cli.").format(folder_sketch_bawaan())))
    esp32_ada = False
    if exe:
        data, _ = E.jalankan_json([exe, "core", "list", "--format", "json"], timeout=30, env=E.lingkungan(cfg))
        esp32_ada = data is not None and any(p["nama"] == "esp32:esp32" for p in E.parse_core(data))
    if not esp32_ada:
        langkah.append(dict(id="core_esp32", wajib=False, judul=tr("Pasang board ESP32"),
                            ket=tr("Core esp32:esp32. Unduhan besar (ratusan MB), butuh internet yang lancar.")))
    if not E.cari_idf(cfg.get("idf_path", "")):
        langkah.append(langkah_idf())
    grup, anggota = E.grup_port_serial()
    if grup and not anggota:
        langkah.append(dict(id="izin_serial", wajib=False, judul=tr("Izin port serial"),
                            ket=tr("Menambahkan Anda ke grup {0} supaya bisa upload ke board (minta kata sandi).").format(grup)))
    return langkah


def butuh_penyiap(langkah):
    return any(l["wajib"] for l in langkah)


def jalankan_rencana(ids, cfg, s, log=print, progres=None, mulai_langkah=None):
    """Jalankan langkah terpilih berurutan. Mengembalikan daftar (id, berhasil, pesan)."""
    hasil = []
    exe = E.ArduinoCLI(cfg.get("arduino_cli", "")).exe
    env = E.lingkungan(cfg)
    for id_ in ("arduino_cli", "config", "core_esp32", "esp_idf", "izin_serial"):
        if id_ not in ids:
            continue
        if mulai_langkah:
            mulai_langkah(id_)
        try:
            if id_ == "arduino_cli":
                exe, _ = pasang_arduino_cli(s, progres=progres, log=log)
                env = E.lingkungan(cfg)
            elif id_ == "config":
                siapkan_folder()
                if not exe:
                    raise GalatSetup(tr("arduino-cli belum terpasang."))
                config_init(exe, log, env)
            elif id_ == "core_esp32":
                if not exe:
                    raise GalatSetup(tr("arduino-cli belum terpasang."))
                pasang_core_esp32(exe, log, env)
            elif id_ == "esp_idf":
                cfg["idf_path"] = pasang_idf(s, log=log, env=env)
                E.simpan_config(cfg)
            elif id_ == "izin_serial":
                perbaiki_izin_serial(log)
            hasil.append((id_, True, ""))
        except (GalatSetup, OSError) as e:
            log(tr("\n✘ {0}\n").format(e))
            hasil.append((id_, False, str(e)))
            if id_ == "arduino_cli":  # langkah lain bergantung padanya
                break
    return hasil


# =========================================================================
# 5. PENANDA "SEKALI SAJA"
# =========================================================================
def sudah_selesai(cfg):
    return bool(cfg.get("setup_selesai"))


def tandai_selesai(cfg, s, status):
    """status: 'selesai' | 'dilewati' | 'sudah_lengkap'. Setelah ini penyiap tidak muncul lagi."""
    cfg["setup_selesai"] = True
    cfg["setup_info"] = dict(status=status, versi_apd=E.VERSI, os=s.get("os"), arch=s.get("arch"),
                             distro=s.get("distro"), waktu=time.strftime("%Y-%m-%d %H:%M:%S"))
    E.simpan_config(cfg)
