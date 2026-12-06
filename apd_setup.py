"""apd_setup.py - Penyiap otomatis APD (tanpa Tkinter, bisa diuji).

Dijalankan SEKALI saat APD pertama kali dibuka:
  1. mengenali sistem (OS, arsitektur, distro) dan memilih build arduino-cli yang tepat
  2. mengunduh arduino-cli dari rilis resmi, memverifikasi checksum SHA-256, memasangnya di folder pengguna
  3. membuat folder dan konfigurasi arduino-cli
  4. (opsional) memasang board ESP32
  5. (opsional) memberi izin port serial
Pengguna hanya diminta menyetujui. Semua langkah berjalan tanpa hak root, kecuali izin port serial
(lewat jendela kata sandi pkexec). Windows menyusul.
"""
import getpass
import hashlib
import json
import os
import platform
import re
import shutil
import sys
import tarfile
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zipfile

import apd_engine as E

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
                didukung=bool(os_nama in ("Linux", "macOS") and arch))


def ringkas_sistem(s):
    return f"{s['distro']} · {s['mesin']}" + (f" · build arduino-cli: {s['os']}_{s['arch']}" if s["didukung"] else "")


def nama_arsip(versi, s):
    ekstensi = "zip" if s["os"] == "Windows" else "tar.gz"
    return f"arduino-cli_{versi}_{s['os']}_{s['arch']}.{ekstensi}"


# =========================================================================
# 2. MENGUNDUH arduino-cli
# =========================================================================
def _ambil_teks(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        raise GalatSetup(f"Gagal mengambil data (HTTP {e.code}): {url}") from e
    except (urllib.error.URLError, OSError) as e:
        raise GalatSetup(f"Tidak bisa terhubung ke internet: {e}") from e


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
    raise GalatSetup("Tidak bisa menentukan versi arduino-cli terbaru. Periksa koneksi internet.")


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
    try:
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
    except urllib.error.HTTPError as e:
        raise GalatSetup(f"Unduhan gagal (HTTP {e.code}): {url}") from e
    except (urllib.error.URLError, OSError) as e:
        raise GalatSetup(f"Unduhan gagal: {e}") from e


def ekstrak_biner(arsip, tujuan):
    """Ambil HANYA berkas 'arduino-cli' dari arsip (nama anggota lain, termasuk '../', diabaikan)."""
    nama_biner = "arduino-cli.exe" if arsip.endswith(".zip") else "arduino-cli"
    sementara = tujuan + ".baru"
    try:
        if arsip.endswith(".zip"):
            with zipfile.ZipFile(arsip) as z:
                anggota = next((i for i in z.infolist() if os.path.basename(i.filename) == nama_biner), None)
                if not anggota or anggota.file_size > BATAS_BIN:
                    raise GalatSetup("Arsip tidak berisi arduino-cli.")
                with z.open(anggota) as src, open(sementara, "wb") as dst:
                    shutil.copyfileobj(src, dst)
        else:
            with tarfile.open(arsip) as t:
                anggota = next((m for m in t.getmembers()
                                if m.isfile() and os.path.basename(m.name) == nama_biner), None)
                if not anggota or anggota.size > BATAS_BIN:
                    raise GalatSetup("Arsip tidak berisi arduino-cli.")
                with t.extractfile(anggota) as src, open(sementara, "wb") as dst:
                    shutil.copyfileobj(src, dst)
        os.chmod(sementara, 0o755)
        os.replace(sementara, tujuan)
    except (tarfile.TarError, zipfile.BadZipFile, EOFError) as e:
        raise GalatSetup(f"Arsip rusak: {e}") from e
    finally:
        if os.path.exists(sementara):
            os.remove(sementara)


def pasang_arduino_cli(s, folder_bin=None, progres=None, log=print, versi=None):
    """Unduh, verifikasi, dan pasang arduino-cli. Mengembalikan (path, versi)."""
    if s["os"] == "Windows":
        raise GalatSetup("Penyiap untuk Windows menyusul.")
    if not s["didukung"]:
        raise GalatSetup(f"Arsitektur {s['mesin']} belum didukung penyiap otomatis. "
                         "Pasang arduino-cli manual dari arduino.github.io/arduino-cli.")
    folder_bin = folder_bin or E.folder_bin_apd()
    log("Mencari versi arduino-cli terbaru...\n")
    versi = versi or versi_terbaru()
    nama = nama_arsip(versi, s)
    dasar = f"{BASIS_GITHUB}/arduino/arduino-cli/releases/download/v{versi}"
    log(f"Versi {versi}, build {s['os']}_{s['arch']}\nMengambil checksum resmi...\n")
    hash_resmi = cari_hash(_ambil_teks(f"{dasar}/arduino-cli_{versi}_checksums.txt"), nama)
    if not hash_resmi:
        raise GalatSetup(f"Checksum untuk {nama} tidak ditemukan di rilis {versi}.")
    tmp = tempfile.mkdtemp(prefix="apd_setup_")
    try:
        arsip = os.path.join(tmp, nama)
        log(f"Mengunduh {nama}...\n")
        unduh(f"{dasar}/{nama}", arsip, progres)
        if sha256_file(arsip) != hash_resmi:
            raise GalatSetup("Checksum SHA-256 tidak cocok. Unduhan dibatalkan demi keamanan.")
        log("Checksum cocok.\n")
        os.makedirs(folder_bin, exist_ok=True)
        tujuan = os.path.join(folder_bin, "arduino-cli.exe" if s["os"] == "Windows" else "arduino-cli")
        ekstrak_biner(arsip, tujuan)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    uji = E.jalankan_teks([tujuan, "version"], timeout=20)
    if not uji or "arduino-cli" not in uji.lower():
        raise GalatSetup("arduino-cli terunduh tetapi tidak bisa dijalankan di sistem ini.")
    log(f"Terpasang: {tujuan}\n")
    return tujuan, versi


# =========================================================================
# 3. FOLDER, KONFIGURASI, CORE, IZIN
# =========================================================================
def folder_sketch_bawaan():
    return os.path.join(os.path.expanduser("~"), "Arduino")


def config_arduino_ada():
    return os.path.isfile(os.path.join(os.path.expanduser("~"), ".arduino15", "arduino-cli.yaml"))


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
        raise GalatSetup(f"Tidak bisa menjalankan {cmd[0]}: {e}") from e
    if not selesai.wait(batas):
        pr.hentikan()
        raise GalatSetup("Waktu habis.")
    return hasil["k"]


def config_init(exe, log, env=None):
    if config_arduino_ada():
        log("Konfigurasi arduino-cli sudah ada.\n")
        return
    kode = jalankan_blok([exe, "config", "init"], log, env, batas=60)
    if kode != 0:
        raise GalatSetup(f"'arduino-cli config init' gagal (kode {kode}).")


def tambah_url_esp32(exe, log, env=None):
    teks = E.jalankan_teks([exe, "config", "get", "board_manager.additional_urls"], env=env) or ""
    if URL_ESP32_INDEX in teks:
        return
    kode = jalankan_blok([exe, "config", "add", "board_manager.additional_urls", URL_ESP32_INDEX], log, env, batas=60)
    if kode != 0:
        raise GalatSetup("Gagal menambahkan alamat indeks board ESP32.")


def pasang_core_esp32(exe, log, env=None):
    tambah_url_esp32(exe, log, env)
    log("Memperbarui indeks board...\n")
    if jalankan_blok([exe, "core", "update-index"], log, env, batas=600) != 0:
        raise GalatSetup("Gagal memperbarui indeks board. Cek koneksi internet.")
    log("Memasang core esp32:esp32 (unduhan besar, mohon sabar)...\n")
    if jalankan_blok([exe, "core", "install", "esp32:esp32"], log, env, batas=7200) != 0:
        raise GalatSetup("Gagal memasang core esp32:esp32.")


def perbaiki_izin_serial(log):
    grup, anggota = E.grup_port_serial()
    if not grup or anggota:
        return
    user = getpass.getuser()
    if not shutil.which("pkexec"):
        raise GalatSetup(f"Jalankan di terminal: sudo usermod -aG {grup} {user}  (lalu login ulang)")
    log(f"Meminta izin untuk menambahkan {user} ke grup {grup}...\n")
    kode = jalankan_blok(["pkexec", "usermod", "-aG", grup, user], log, batas=300)
    if kode != 0:
        raise GalatSetup(f"Izin tidak diberikan atau gagal (kode {kode}). Alternatif: sudo usermod -aG {grup} {user}")
    log("Berhasil. Logout lalu login lagi agar izin port serial berlaku.\n")


# =========================================================================
# 4. RENCANA & PELAKSANAAN
# =========================================================================
def susun_rencana(cfg, s):
    """Daftar langkah yang berlaku untuk sistem ini. 'wajib': tanpa ini APD belum bisa dipakai."""
    if s["os"] == "Windows" or not s["os"]:
        return []
    exe = E.ArduinoCLI(cfg.get("arduino_cli", "")).exe
    langkah = []
    if not exe:
        langkah.append(dict(id="arduino_cli", wajib=True, judul="Pasang arduino-cli",
                            ket=("Mengunduh build resmi " + (f"{s['os']}_{s['arch']}" if s["didukung"] else "(arsitektur belum didukung)")
                                 + " (±15 MB), diverifikasi SHA-256, disimpan di " + E.folder_bin_apd())))
    if not config_arduino_ada():
        langkah.append(dict(id="config", wajib=True, judul="Buat folder dan konfigurasi",
                            ket=f"Membuat {folder_sketch_bawaan()} dan konfigurasi arduino-cli."))
    esp32_ada = False
    if exe:
        data, _ = E.jalankan_json([exe, "core", "list", "--format", "json"], timeout=30, env=E.lingkungan(cfg))
        esp32_ada = data is not None and any(p["nama"] == "esp32:esp32" for p in E.parse_core(data))
    if not esp32_ada:
        langkah.append(dict(id="core_esp32", wajib=False, judul="Pasang board ESP32",
                            ket="Core esp32:esp32. Unduhan besar (ratusan MB), butuh internet yang lancar."))
    grup, anggota = E.grup_port_serial()
    if grup and not anggota:
        langkah.append(dict(id="izin_serial", wajib=False, judul="Izin port serial",
                            ket=f"Menambahkan Anda ke grup {grup} supaya bisa upload ke board (minta kata sandi)."))
    return langkah


def butuh_penyiap(langkah):
    return any(l["wajib"] for l in langkah)


def jalankan_rencana(ids, cfg, s, log=print, progres=None, mulai_langkah=None):
    """Jalankan langkah terpilih berurutan. Mengembalikan daftar (id, berhasil, pesan)."""
    hasil = []
    exe = E.ArduinoCLI(cfg.get("arduino_cli", "")).exe
    env = E.lingkungan(cfg)
    for id_ in ("arduino_cli", "config", "core_esp32", "izin_serial"):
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
                    raise GalatSetup("arduino-cli belum terpasang.")
                config_init(exe, log, env)
            elif id_ == "core_esp32":
                if not exe:
                    raise GalatSetup("arduino-cli belum terpasang.")
                pasang_core_esp32(exe, log, env)
            elif id_ == "izin_serial":
                perbaiki_izin_serial(log)
            hasil.append((id_, True, ""))
        except (GalatSetup, OSError) as e:
            log(f"\n✘ {e}\n")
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
