# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Alkha
"""apd_engine.py - Mesin APD (tidak memakai Tkinter, jadi bisa diuji tanpa layar).

Isi:
  - Konfigurasi (disimpan di ~/.config/apd/config.json, aman ditulis, ada migrasi dari versi lama)
  - Pencarian program (arduino-cli, ESP-IDF) walau PATH aplikasi desktop minim
  - Proses: menjalankan perintah di thread, bisa dihentikan beserta anak-anaknya
  - ArduinoCLI: pembuat perintah dan pengurai JSON
  - ESP-IDF: deteksi proyek/instalasi, perintah idf.py (lewat export.sh), menuconfig di terminal
  - MonitorSerial: pyserial bila ada (dua arah, ganti baud langsung), cadangan: arduino-cli monitor
  - diagnosa(): memeriksa kelengkapan sistem supaya masalah gampang dilacak
"""
import codecs
import glob
import json
import os
import re
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading

from apd_i18n import tr

try:  # pyserial itu opsional
    import serial as _serial
    import serial.tools.list_ports as _list_ports
    ADA_PYSERIAL = True
except Exception:  # noqa: BLE001 - paket tidak ada / rusak
    _serial = None
    _list_ports = None
    ADA_PYSERIAL = False

VERSI = "0.7.0"
ON_WINDOWS = os.name == "nt"

# =========================================================================
# KONFIGURASI
# =========================================================================
CONFIG_DEFAULT = {
    "fqbn": "esp32:esp32:esp32",    # board dasar (3 bagian)
    "opsi": {},                      # konfigurasi board, contoh {"CDCOnBoot": "cdc"}
    "port": "",
    "sketch": "",                    # file utama terakhir yang dibuka
    "baud": 115200,
    "folder_induk": "",
    "terbaru": [],
    "favorit": [],
    "mode": "cerah",                 # cerah / gelap
    "aksen": "biru",                 # biru / hijau
    "font": 11,
    "verbose_compile": False,
    "verbose_upload": False,
    "warnings": "default",           # none / default / more / all
    "akhiran": "Newline",
    "autoscroll": True,
    "timestamp": False,
    "arduino_cli": "",               # kosong = cari otomatis
    "idf_path": "",                  # kosong = cari otomatis
    "idf_tools_path": "",
    "idf_baud": 460800,
    "bahasa": "auto",                # auto (ikut sistem) / id / en / ...
    "setup_selesai": False,          # penyiap awal: sekali selesai/dilewati, tidak muncul lagi
    "setup_info": {},                # catatan hasil penyiap (status, OS, arsitektur, waktu)
}


def folder_config():
    if ON_WINDOWS:
        dasar = os.environ.get("APPDATA") or os.path.expanduser("~")
    else:
        dasar = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(dasar, "apd")


def file_config():
    return os.path.join(folder_config(), "config.json")


def folder_data():
    """Data milik APD (mis. arduino-cli yang diunduh penyiap). Terpisah dari kode aplikasi."""
    if ON_WINDOWS:
        dasar = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    else:
        dasar = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(dasar, "apd")


def folder_bin_apd():
    return os.path.join(folder_data(), "bin")


def _legacy_config():
    """Lokasi config versi lama (apd_config.json di samping skrip)."""
    daftar = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "apd_config.json"),
              os.path.join(os.getcwd(), "apd_config.json"),
              os.path.join(os.path.expanduser("~"), "apd_config.json")]
    return [p for p in daftar if os.path.isfile(p)]


def _tipe_cocok(nilai, default):
    if isinstance(default, bool):
        return isinstance(nilai, bool)
    if isinstance(default, int):
        return isinstance(nilai, int) and not isinstance(nilai, bool)
    if isinstance(default, str):
        return isinstance(nilai, str)
    if isinstance(default, list):
        return isinstance(nilai, list)
    if isinstance(default, dict):
        return isinstance(nilai, dict)
    return True


def rapikan_config(data):
    """Gabungkan dengan nilai bawaan dan buang nilai yang tipenya salah."""
    hasil = {}
    for k, default in CONFIG_DEFAULT.items():
        nilai = data.get(k, default) if isinstance(data, dict) else default
        hasil[k] = nilai if _tipe_cocok(nilai, default) else (list(default) if isinstance(default, list)
                                                               else dict(default) if isinstance(default, dict)
                                                               else default)
    return hasil


def muat_config(path=None):
    path = path or file_config()
    kandidat = [path] + ([] if path != file_config() else _legacy_config())
    for p in kandidat:
        try:
            with open(p, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError):
            continue
        hasil = rapikan_config(data)
        if isinstance(data, dict) and "bahasa" not in data:
            hasil["bahasa"] = "id"  # pengguna lama: tampilan tetap Indonesia sampai mereka memilih sendiri
        return hasil
    return rapikan_config({})


def simpan_config(cfg, path=None):
    """Tulis atomik: file lama tidak rusak walau aplikasi mati di tengah penulisan."""
    path = path or file_config()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
        os.replace(tmp, path)
        return True
    except OSError:
        return False


# =========================================================================
# MENCARI PROGRAM
# =========================================================================
def _bisa_jalan(p):
    return os.path.isfile(p) and os.access(p, os.X_OK)


def folder_tambahan_path():
    home = os.path.expanduser("~")
    daftar = [folder_bin_apd(), os.path.join(home, "bin"), os.path.join(home, ".local", "bin"), "/usr/local/bin",
              "/opt/arduino-cli", os.path.join(home, "arduino-cli"), os.path.join(home, "go", "bin"),
              os.path.join(home, "Arduino", "bin")]
    if ON_WINDOWS:
        for v in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            if os.environ.get(v):
                daftar.append(os.path.join(os.environ[v], "Arduino CLI"))
    return [d for d in daftar if os.path.isdir(d)]


def cari_program(nama, kustom=""):
    """Cari program di lokasi pilihan pengguna, PATH, lalu folder-folder umum."""
    ekstensi = ".exe" if ON_WINDOWS else ""
    if kustom:
        k = os.path.expanduser(kustom)
        if os.path.isdir(k):
            k = os.path.join(k, nama + ekstensi)
        if _bisa_jalan(k):
            return k
    ketemu = shutil.which(nama)
    if ketemu:
        return ketemu
    for d in folder_tambahan_path():
        p = os.path.join(d, nama + ekstensi)
        if _bisa_jalan(p):
            return p
    return None


def lingkungan(cfg=None):
    """Variabel lingkungan untuk proses anak. PATH diperluas supaya aplikasi yang dibuka
    dari menu desktop (PATH minim) tetap menemukan arduino-cli."""
    cfg = cfg or {}
    env = dict(os.environ)
    tambahan = folder_tambahan_path()
    exe = cari_program("arduino-cli", cfg.get("arduino_cli", ""))
    if exe:
        tambahan.insert(0, os.path.dirname(exe))
    env["PATH"] = os.pathsep.join(tambahan + [env.get("PATH", "")])
    if cfg.get("idf_tools_path"):
        env["IDF_TOOLS_PATH"] = os.path.expanduser(cfg["idf_tools_path"])
    return env


# =========================================================================
# PROSES
# =========================================================================
class Proses:
    """Jalankan perintah di thread. Teks keluarannya dikirim ke di_teks(str) segera (tanpa
    menunggu baris penuh). hentikan() mematikan seluruh kelompok proses (compiler, esptool, dll)."""

    def __init__(self, cmd, cwd=None, env=None, stdin=False):
        self.cmd, self.cwd, self.env, self.pakai_stdin = cmd, cwd, env, stdin
        self.p = None
        self._t = None
        self.diminta_berhenti = False

    def mulai(self, di_teks, di_selesai):
        kw = dict(stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0, cwd=self.cwd, env=self.env,
                  stdin=subprocess.PIPE if self.pakai_stdin else subprocess.DEVNULL)
        if ON_WINDOWS:
            kw["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | getattr(subprocess, "CREATE_NO_WINDOW", 0)
        else:
            kw["start_new_session"] = True
        self.p = subprocess.Popen(self.cmd, **kw)  # FileNotFoundError / OSError dibiarkan naik
        self._t = threading.Thread(target=self._baca, args=(di_teks, di_selesai), daemon=True)
        self._t.start()
        return self

    def _baca(self, di_teks, di_selesai):
        dec = codecs.getincrementaldecoder("utf-8")(errors="replace")
        fd = self.p.stdout.fileno()
        try:
            while True:
                data = os.read(fd, 4096)
                if not data:
                    break
                teks = dec.decode(data)
                if teks:
                    di_teks(teks)
        except OSError:
            pass
        kode = self.p.wait()
        di_selesai(kode)

    @property
    def aktif(self):
        return self.p is not None and self.p.poll() is None

    def kirim(self, data):
        if not self.aktif or not self.pakai_stdin:
            raise OSError(tr("proses tidak aktif"))
        self.p.stdin.write(data)
        self.p.stdin.flush()

    def hentikan(self, tunggu=2.0):
        p = self.p
        self.diminta_berhenti = True
        if p is None or p.poll() is not None:
            return
        try:
            if ON_WINDOWS:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
            else:
                os.killpg(os.getpgid(p.pid), signal.SIGTERM)
        except (OSError, ProcessLookupError):
            try:
                p.terminate()
            except OSError:
                pass
        try:
            p.wait(timeout=tunggu)
        except subprocess.TimeoutExpired:
            try:
                if ON_WINDOWS:
                    p.kill()
                else:
                    os.killpg(os.getpgid(p.pid), signal.SIGKILL)
            except (OSError, ProcessLookupError):
                p.kill()
            try:
                p.wait(timeout=2)
            except subprocess.TimeoutExpired:
                pass
        try:
            if p.stdin:
                p.stdin.close()
        except OSError:
            pass


def jalankan_json(cmd, timeout=180, env=None, cwd=None):
    """Jalankan perintah lalu urai keluarannya sebagai JSON. Mengembalikan (data, galat)."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=timeout, stdin=subprocess.DEVNULL, env=env, cwd=cwd)
    except FileNotFoundError:
        return None, tr("Program tidak ditemukan: {0}").format(cmd[0])
    except subprocess.TimeoutExpired:
        return None, tr("Waktu habis.")
    except OSError as e:
        return None, str(e)
    if r.returncode != 0:
        return None, (r.stderr.strip() or r.stdout.strip() or tr("kode {0}").format(r.returncode))
    teks = r.stdout.strip()
    if not teks:
        return [], None
    try:
        data = json.loads(teks)
    except json.JSONDecodeError:
        return None, tr("Format hasil tidak dikenali.")
    return ([] if data is None else data), None


def jalankan_teks(cmd, timeout=20, env=None, cwd=None):
    """Jalankan perintah singkat, kembalikan teks keluarannya (atau None kalau gagal)."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=timeout, stdin=subprocess.DEVNULL, env=env, cwd=cwd)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return (r.stdout or r.stderr or "").strip()


# =========================================================================
# ARDUINO-CLI
# =========================================================================
class ArduinoCLI:
    def __init__(self, kustom=""):
        self.kustom = kustom

    @property
    def exe(self):
        return cari_program("arduino-cli", self.kustom)

    def ada(self):
        return self.exe is not None

    def cmd(self, *args):
        return [self.exe or "arduino-cli", *args]

    def versi(self, env=None):
        teks = jalankan_teks(self.cmd("version"), env=env)
        return teks.splitlines()[0] if teks else None

    def compile(self, fqbn, folder, verbose=False, warnings="default", port=None):
        """Compile; kalau 'port' diisi sekaligus upload (seperti tombol Upload di Arduino IDE)."""
        args = ["compile", "--fqbn", fqbn]
        if verbose:
            args.append("--verbose")
        if warnings and warnings != "default":
            args += ["--warnings", warnings]
        if port:
            args += ["--upload", "-p", port]
        args.append(folder)
        return self.cmd(*args)

    def upload_ota(self, fqbn, folder, alamat, sandi, verbose=False):
        """Upload hasil compile lewat jaringan. --upload-field hanya ada di 'upload', bukan 'compile'."""
        args = ["upload", "--fqbn", fqbn, "-p", alamat, "--protocol", "network",
                "--discovery-timeout", "10s", "--upload-field", "password=" + sandi]
        if verbose:
            args.append("--verbose")
        args.append(folder)
        return self.cmd(*args)

    def monitor(self, port, baud):
        return self.cmd("monitor", "-p", port, "-c", f"baudrate={baud}", "--quiet")


def alamat_jaringan(port):
    """True kalau 'port' adalah alamat IPv4 atau nama .local (upload OTA)."""
    s = (port or "").strip()
    if re.fullmatch(r"[A-Za-z0-9-]+\.local", s):
        return True
    return bool(re.fullmatch(r"(\d{1,3}\.){3}\d{1,3}", s)) and all(int(x) < 256 for x in s.split("."))


def ukuran(n):
    """Byte menjadi teks yang enak dibaca (1 KB = 1024 byte, sama seperti Arduino)."""
    if n >= 1024 * 1024:
        return f"{n / 1048576:.2f} MB"
    if n >= 1024:
        return f"{n / 1024:.1f} KB"
    return f"{n} B"


def ringkas_ukuran(teks):
    """Ambil ukuran program dan RAM dari keluaran compile: [(jenis, terpakai, maksimum)]."""
    teks = re.sub(r"\x1b\[[0-9;]*m", "", teks)
    hasil = []
    for jenis, pola in (("program", r"Sketch uses (\d+) bytes[^\n]*?Maximum is (\d+) bytes"),
                        ("ram", r"Global variables use (\d+) bytes[^\n]*?Maximum is (\d+) bytes")):
        m = re.search(pola, teks)
        if m and int(m.group(2)) > 0:
            hasil.append((jenis, int(m.group(1)), int(m.group(2))))
    return hasil


def angka_baris(baris):
    """Baris 'suhu:28.5,lembap:70' atau '1 2 3' menjadi [(label, nilai)]; selain itu None."""
    bagian = [b for b in re.split(r"[,;\t ]+", re.sub(r":\s+", ":", baris.strip())) if b]
    hasil = []
    for i, b in enumerate(bagian[:12]):
        label, _, angka = b.rpartition(":")
        if not re.fullmatch(r"[-+]?(\d+(\.\d*)?|\.\d+)", angka):
            return None
        hasil.append((label or str(i + 1), float(angka)))
    return hasil or None


def parse_port(data):
    """Daftar port serial dari 'board list --format json' (format baru maupun lama)."""
    ports = data.get("detected_ports", []) if isinstance(data, dict) else (data or [])
    hasil = []
    for p in ports or []:
        port = p.get("port", p) or {}
        alamat = port.get("address") or ""
        protokol = port.get("protocol") or "serial"
        if not alamat or protokol != "serial":
            continue
        boards = p.get("matching_boards") or p.get("boards") or []
        hasil.append(dict(alamat=alamat,
                          nama=(boards[0].get("name", "") if boards else ""),
                          fqbn=(boards[0].get("fqbn", "") if boards else "")))
    return hasil


POLA_PORT = {"linux": ("/dev/ttyUSB*", "/dev/ttyACM*"), "darwin": ("/dev/cu.usb*", "/dev/cu.wch*", "/dev/cu.SLAB*")}


def _urut_port(nama):
    return [int(b) if b.isdigit() else b for b in re.split(r"(\d+)", nama)]


def _port_windows():
    """Port COM dari registry. Port serial bawaan papan induk (\\Device\\Serial0) tidak ikut."""
    hasil = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DEVICEMAP\SERIALCOMM") as k:
            for i in range(winreg.QueryInfoKey(k)[1]):
                perangkat, port, _ = winreg.EnumValue(k, i)
                if not re.match(r"\\Device\\Serial\d", perangkat):
                    hasil.append(str(port))
    except (ImportError, OSError):
        pass
    return hasil


def daftar_port_sistem():
    """Nama port USB serial yang benar-benar terpasang (tanpa keterangan). Kosong kalau tidak ada."""
    if ON_WINDOWS:
        hasil = _port_windows()
    else:
        pola = POLA_PORT["darwin" if sys.platform == "darwin" else "linux"]
        hasil = [p for pl in pola for p in glob.glob(pl)]
    return sorted(set(hasil), key=_urut_port)


def gabung_port(*daftar):
    """Gabungkan beberapa daftar port tanpa duplikat, urutan pertama dipertahankan."""
    keluar = []
    for d in daftar:
        for p in d:
            if p not in keluar:
                keluar.append(p)
    return keluar


def parse_board_listall(data):
    boards = data.get("boards", []) if isinstance(data, dict) else (data or [])
    hasil = []
    for b in boards or []:
        fqbn = b.get("fqbn", "")
        if not fqbn:
            continue
        plat = b.get("platform", {}) or {}
        pid = ":".join(fqbn.split(":")[:2])
        nama_plat = ((plat.get("release", {}) or {}).get("name")
                     or (plat.get("metadata", {}) or {}).get("name") or pid)
        hasil.append(dict(nama=b.get("name", fqbn), fqbn=fqbn, pid=pid, plat=nama_plat))
    hasil.sort(key=lambda x: x["nama"].lower())
    return hasil


def parse_board_details(data):
    """Opsi konfigurasi board: list of dict(option, label, values=[(nilai, label)], default)."""
    hasil = []
    for op in (data.get("config_options", []) if isinstance(data, dict) else []) or []:
        vals = op.get("values", []) or []
        default = next((v.get("value") for v in vals if v.get("selected")),
                       vals[0].get("value") if vals else "")
        hasil.append(dict(option=op.get("option", ""), label=op.get("option_label", op.get("option", "")),
                          values=[(v.get("value", ""), v.get("value_label", v.get("value", ""))) for v in vals],
                          default=default))
    return [h for h in hasil if h["option"]]


def parse_lib(data):
    """Library terpasang (list/installed_libraries) atau hasil pencarian (libraries)."""
    out = []
    if isinstance(data, dict) and "installed_libraries" in data:
        items = [(it.get("library", it)) for it in (data.get("installed_libraries") or [])]
        for lib in items:
            out.append(dict(nama=lib.get("name", ""), versi=lib.get("version", ""), info=lib.get("sentence", "") or ""))
    elif isinstance(data, dict):
        for lib in data.get("libraries", []) or []:
            last = lib.get("latest", {}) or {}
            out.append(dict(nama=lib.get("name", ""), versi=last.get("version", ""), info=last.get("sentence", "") or ""))
    elif isinstance(data, list):
        for it in data:
            lib = it.get("library", it)
            out.append(dict(nama=lib.get("name", ""), versi=lib.get("version", ""), info=lib.get("sentence", "") or ""))
    out = [o for o in out if o["nama"]]
    out.sort(key=lambda o: o["nama"].lower())
    return out


def parse_core(data, mode="terpasang"):
    items = data.get("platforms", []) if isinstance(data, dict) else (data or [])
    out = []
    for p in items or []:
        pid = p.get("id", "")
        inst = p.get("installed_version") or p.get("installed") or ""
        last = p.get("latest_version") or p.get("latest") or ""
        nama = p.get("name") or ""
        if not nama:
            rel = (p.get("releases", {}) or {}).get(inst or last, {}) or {}
            nama = rel.get("name", "")
        info = nama
        if inst and last and inst != last:
            info += tr("  (terbaru {0})").format(last)
        elif inst and mode == "cari":
            info += tr("  (terpasang)")
        out.append(dict(nama=pid, versi=inst or last, info=info))
    out = [o for o in out if o["nama"]]
    out.sort(key=lambda o: o["nama"].lower())
    return out


# =========================================================================
# ESP-IDF
# =========================================================================
IDF_TARGET = ["esp32", "esp32s2", "esp32s3", "esp32c2", "esp32c3", "esp32c5", "esp32c6", "esp32h2", "esp32p4"]
NAMA_FILE_IDF = {"CMakeLists.txt", "sdkconfig", "sdkconfig.defaults", "partitions.csv",
                 "Kconfig.projbuild", "idf_component.yml"}


def _idf_valid(p):
    return bool(p) and os.path.isfile(os.path.join(p, "tools", "idf.py")) and \
        os.path.isfile(os.path.join(p, "export.bat" if ON_WINDOWS else "export.sh"))


def cari_idf(kustom=""):
    """Cari folder instalasi ESP-IDF (yang berisi export.sh). Mengembalikan path atau None."""
    home = os.path.expanduser("~")
    langsung = [kustom and os.path.expanduser(kustom), os.environ.get("IDF_PATH"),
                os.path.join(home, "esp", "esp-idf"), os.path.join(home, "esp-idf"),
                "/opt/esp-idf", "/opt/esp/esp-idf", r"C:\esp\esp-idf"]
    for p in langsung:
        if _idf_valid(p):
            return p
    # ~/esp/v5.3/esp-idf, ~/esp/esp-idf-v5.3, dll: pilih versi terbaru
    pola = [os.path.join(home, "esp", "*", "esp-idf"), os.path.join(home, "esp", "esp-idf*"),
            os.path.join(home, "esp-idf*")]
    ketemu = []
    for pl in pola:
        ketemu += [p for p in glob.glob(pl) if _idf_valid(p)]
    return sorted(set(ketemu), reverse=True)[0] if ketemu else None


def versi_idf(idf_path, git=False):
    """Versi ESP-IDF dari version.txt. git=True: tanya git (lambat, jangan dipanggil dari UI)."""
    try:
        with open(os.path.join(idf_path, "version.txt"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        pass
    if git:
        teks = jalankan_teks(["git", "-C", idf_path, "describe", "--tags", "--always"], timeout=8)
        return teks or "?"
    return ""


def adalah_proyek_idf(folder):
    cm = os.path.join(folder, "CMakeLists.txt")
    try:
        with open(cm, encoding="utf-8", errors="replace") as f:
            return "project.cmake" in f.read()
    except OSError:
        return False


def akar_proyek_idf(path):
    """Naik dari 'path' sampai ketemu folder proyek ESP-IDF; None kalau bukan bagian proyek IDF."""
    if not path:
        return None
    d = path if os.path.isdir(path) else os.path.dirname(path)
    d = os.path.abspath(d)
    for _ in range(8):
        if adalah_proyek_idf(d):
            return d
        induk = os.path.dirname(d)
        if induk == d:
            break
        d = induk
    return None


def target_proyek(proyek):
    """Chip target yang tercatat di sdkconfig proyek (mis. 'esp32s3'), atau None."""
    try:
        with open(os.path.join(proyek, "sdkconfig"), encoding="utf-8", errors="replace") as f:
            m = re.search(r'^CONFIG_IDF_TARGET="([^"]+)"', f.read(), re.M)
        return m.group(1) if m else None
    except OSError:
        return None


def file_utama_proyek(proyek):
    """File yang pertama dibuka saat proyek ESP-IDF dibuka."""
    folder = os.path.join(proyek, "main")
    for nama in ("main.c", "main.cpp"):
        if os.path.isfile(os.path.join(folder, nama)):
            return os.path.join(folder, nama)
    try:
        for nama in sorted(os.listdir(folder)):
            if nama.lower().endswith((".c", ".cpp", ".cc")):
                return os.path.join(folder, nama)
    except OSError:
        pass
    cm = os.path.join(proyek, "CMakeLists.txt")
    return cm if os.path.isfile(cm) else None


def cmd_idf(idf_path, args):
    """Perintah 'idf.py ...' yang dibungkus supaya export.sh dimuat dulu.
    Argumen dikirim sebagai parameter posisi (tidak lewat string), jadi aman dari spasi/karakter khusus."""
    if ON_WINDOWS:
        return ["cmd", "/d", "/c", _bat_idf(), idf_path, *args]
    skrip = ('IDF="$1"; PESAN="$2"; shift 2; ARGS=("$@"); set --; '
             '. "$IDF/export.sh" >/dev/null || { echo "$PESAN" >&2; exit 127; }; '
             'exec idf.py "${ARGS[@]}"')
    pesan = tr("Gagal memuat ESP-IDF (export.sh). Jalankan ./install.sh di folder ESP-IDF dulu.")
    return ["bash", "-c", skrip, "apd-idf", idf_path, pesan, *args]


def _bat_idf():
    """Pembungkus Windows: muat export.bat lalu jalankan idf.py. Argumen pertama = folder ESP-IDF."""
    path = os.path.join(folder_data(), "apd_idf.bat")
    os.makedirs(folder_data(), exist_ok=True)
    with open(path, "w", encoding="ascii", newline="\r\n") as f:
        f.write('@echo off\ncall "%~1\\export.bat" >nul\nif errorlevel 1 exit /b 127\n'
                "idf.py %2 %3 %4 %5 %6 %7 %8 %9\n")
    return path


def idf_args_flash(port, baud=None):
    args = ["-p", port]
    if baud:
        args += ["-b", str(baud)]
    args.append("flash")
    return args


def template_idf_main():
    """Isi main.c proyek ESP-IDF baru (pesan lognya mengikuti bahasa aplikasi)."""
    return tr("""#include <stdio.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_log.h"

static const char *TAG = "main";

void app_main(void)
{
    int hitungan = 0;
    while (1) {
        ESP_LOGI(TAG, "Halo dari ESP-IDF! hitungan = %d", hitungan++);
        vTaskDelay(pdMS_TO_TICKS(1000));
    }
}
""")


def buat_proyek_idf(folder, nama):
    """Buat kerangka proyek ESP-IDF minimal (CMakeLists.txt, main/main.c). Mengembalikan path main.c."""
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_-]{0,62}", nama):
        raise ValueError(tr("Nama hanya boleh huruf, angka, garis bawah (_), dan strip (-)."))
    akar = os.path.join(folder, nama)
    if os.path.exists(akar):
        raise FileExistsError(akar)
    os.makedirs(os.path.join(akar, "main"))
    with open(os.path.join(akar, "CMakeLists.txt"), "w", encoding="utf-8") as f:
        f.write("cmake_minimum_required(VERSION 3.16)\n"
                "include($ENV{IDF_PATH}/tools/cmake/project.cmake)\n"
                f"project({nama})\n")
    with open(os.path.join(akar, "main", "CMakeLists.txt"), "w", encoding="utf-8") as f:
        f.write('idf_component_register(SRCS "main.c"\n                       INCLUDE_DIRS ".")\n')
    utama = os.path.join(akar, "main", "main.c")
    with open(utama, "w", encoding="utf-8") as f:
        f.write(template_idf_main())
    with open(os.path.join(akar, ".gitignore"), "w", encoding="utf-8") as f:
        f.write("build/\nsdkconfig.old\n")
    return utama


def tambah_ke_cmake(folder_main, nama_file):
    """Daftarkan file .c/.cpp baru ke SRCS di CMakeLists.txt komponen (main/). True kalau diubah."""
    cm = os.path.join(folder_main, "CMakeLists.txt")
    try:
        with open(cm, encoding="utf-8") as f:
            isi = f.read()
    except OSError:
        return False
    if re.search(r'"' + re.escape(nama_file) + r'"', isi):
        return False
    m = re.search(r'(SRCS\s+)((?:"[^"]*"\s*)+)', isi)
    if not m:
        return False
    daftar = m.group(2).rstrip()
    baru = isi[:m.start(2)] + daftar + f' "{nama_file}"' + isi[m.start(2) + len(daftar):]
    with open(cm, "w", encoding="utf-8") as f:
        f.write(baru)
    return True


TERMINAL = [("x-terminal-emulator", "-e"), ("lxterminal", "-e"), ("qterminal", "-e"),
            ("xfce4-terminal", "-x"), ("gnome-terminal", "--"), ("konsole", "-e"), ("xterm", "-e")]


def cari_terminal():
    for nama, bendera in TERMINAL:
        p = shutil.which(nama)
        if p:
            return [p, bendera]
    return None


def buka_di_terminal(idf_path, proyek, args_idf, env=None):
    """Jalankan idf.py (mis. menuconfig) di jendela terminal, karena butuh layar interaktif.
    Mengembalikan Popen, atau None kalau tidak ada emulator terminal."""
    if ON_WINDOWS:
        return subprocess.Popen(["cmd", "/d", "/k", _bat_idf(), idf_path, *args_idf], cwd=proyek, env=env,
                                creationflags=subprocess.CREATE_NEW_CONSOLE)
    term = cari_terminal()
    if not term:
        return None
    gagal = shlex.quote(tr("Gagal memuat ESP-IDF. Tekan Enter untuk menutup..."))
    selesai = shlex.quote(tr("Selesai (kode {0}). Tekan Enter untuk menutup...")).replace("{0}", "'\"$kode\"'")
    isi = ("#!/bin/bash\n"
           f"cd {shlex.quote(proyek)} || exit 1\n"
           f". {shlex.quote(os.path.join(idf_path, 'export.sh'))} >/dev/null || "
           f"{{ read -r -p {gagal} _; exit 1; }}\n"
           f"idf.py {' '.join(shlex.quote(a) for a in args_idf)}\n"
           "kode=$?\necho\n"
           f"read -r -p {selesai} _\n"
           'rm -f -- "$0"\n')
    fd, path = tempfile.mkstemp(prefix="apd_idf_", suffix=".sh")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(isi)
    os.chmod(path, stat.S_IRWXU)
    return subprocess.Popen(term + [path], env=env, start_new_session=True,
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# =========================================================================
# MONITOR SERIAL
# =========================================================================
def sensor_sandi(teks):
    """Samarkan kata sandi OTA di teks keluaran."""
    return re.sub(r"(--auth=|password=)[^\s\"']+", r"\1***", teks)


def petunjuk_ota(teks):
    if "port not found" in teks:
        return tr("Board tidak ditemukan di jaringan. Cek IP, WiFi, dan ArduinoOTA.handle().")
    if "Authentication Failed" in teks:
        return tr("Kata sandi OTA salah.")
    if "Broken pipe" in teks or "Connection reset" in teks:
        return tr("Transfer terputus. Coba upload lagi.")
    return ""


def pesan_galat_port(e):
    teks = str(e)
    if isinstance(e, PermissionError) or "Permission denied" in teks or "Errno 13" in teks:
        return (tr("Tidak ada izin membuka port.\nJalankan di terminal:\n  sudo usermod -aG dialout $USER\n"
                "lalu logout dan login lagi."))
    if "busy" in teks.lower() or "Errno 16" in teks:
        return tr("Port sedang dipakai program lain (mungkin monitor lain atau proses upload).")
    if "No such file" in teks or "Errno 2" in teks:
        return tr("Port tidak ditemukan. Cabut dan pasang lagi kabel USB, lalu klik refresh port.")
    return teks


class MonitorSerial:
    """Monitor serial dua arah. Memakai pyserial bila terpasang (andal untuk ESP32-S3 USB CDC,
    baudrate bisa diganti tanpa memutus koneksi); kalau tidak, memakai 'arduino-cli monitor'."""

    def __init__(self, port, baud, arduino, di_teks, di_selesai, env=None):
        self.port, self.baud = port, int(baud)
        self.arduino, self.di_teks, self.di_selesai, self.env = arduino, di_teks, di_selesai, env
        self._ser = None
        self._proses = None
        self._henti = threading.Event()
        self._t = None
        self.mode = None

    @property
    def aktif(self):
        if self._ser is not None:
            return self._t is not None and self._t.is_alive() and not self._henti.is_set()
        return self._proses is not None and self._proses.aktif

    def mulai(self):
        """Buka koneksi. Melempar OSError (pesan sudah ramah) kalau gagal."""
        if ADA_PYSERIAL:
            self._mulai_pyserial()
        else:
            self._mulai_arduino()

    def _mulai_pyserial(self):
        try:
            s = _serial.Serial()
            s.port, s.baudrate, s.timeout, s.write_timeout = self.port, self.baud, 0.1, 2
            s.dtr = False  # jangan me-reset board tiap monitor dibuka
            s.rts = False
            s.open()
        except OSError as e:
            raise OSError(pesan_galat_port(e)) from e
        self._ser = s
        self.mode = "pyserial"
        self._t = threading.Thread(target=self._baca_ser, daemon=True)
        self._t.start()

    def _baca_ser(self):
        dec = codecs.getincrementaldecoder("utf-8")(errors="replace")
        ser = self._ser
        try:
            while not self._henti.is_set():
                try:
                    data = ser.read(ser.in_waiting or 1)
                except (OSError, ValueError):
                    break  # kabel dicabut / port ditutup
                if data:
                    teks = dec.decode(data)
                    if teks:
                        self.di_teks(teks)
        finally:
            try:
                ser.close()
            except OSError:
                pass
            if not self._henti.is_set():
                self._henti.set()
                self.di_selesai(1)

    def _mulai_arduino(self):
        if not self.arduino.ada():
            raise OSError(tr("arduino-cli tidak ditemukan dan pyserial belum terpasang."))
        pr = Proses(self.arduino.monitor(self.port, self.baud), env=self.env, stdin=True)

        def selesai(kode):
            if not pr.diminta_berhenti:
                self.di_selesai(kode)
        try:
            pr.mulai(self.di_teks, selesai)
        except OSError as e:
            raise OSError(pesan_galat_port(e)) from e
        self._proses = pr
        self.mode = "arduino-cli"

    def kirim(self, data):
        if isinstance(data, str):
            data = data.encode("utf-8")
        if self._ser is not None:
            try:
                self._ser.write(data)
            except OSError as e:
                raise OSError(pesan_galat_port(e)) from e
        elif self._proses is not None:
            self._proses.kirim(data)
        else:
            raise OSError(tr("monitor belum berjalan"))

    def ganti_baud(self, baud):
        """True kalau diganti langsung; False kalau monitor harus dimulai ulang."""
        self.baud = int(baud)
        if self._ser is not None:
            try:
                self._ser.baudrate = self.baud
                return True
            except (OSError, ValueError):
                return False
        return False

    def hentikan(self):
        self._henti.set()
        if self._proses is not None:
            self._proses.hentikan()
        if self._t is not None:
            self._t.join(timeout=1.5)
        if self._ser is not None:
            try:
                self._ser.close()
            except OSError:
                pass


# =========================================================================
# IZIN PORT SERIAL
# =========================================================================
def grup_port_serial():
    """(nama_grup, sudah_anggota). Debian/Fedora memakai 'dialout', Arch memakai 'uucp'.
    (None, True) kalau tidak relevan (Windows atau grupnya tidak ada)."""
    if ON_WINDOWS:
        return None, True
    try:
        import grp
    except ImportError:
        return None, True
    for nama in ("dialout", "uucp"):
        try:
            gid = grp.getgrnam(nama).gr_gid
        except KeyError:
            continue
        return nama, gid in os.getgroups()
    return None, True


# =========================================================================
# DIAGNOSA
# =========================================================================
def diagnosa(cfg):
    """Daftar (nama, baik?, keterangan) untuk membantu melacak masalah lingkungan."""
    hasil = []
    ac = ArduinoCLI(cfg.get("arduino_cli", ""))
    env = lingkungan(cfg)
    if ac.ada():
        hasil.append((tr("arduino-cli"), True, tr("{0}  ({1})").format(ac.exe, ac.versi(env) or tr('versi tidak terbaca'))))
    else:
        hasil.append((tr("arduino-cli"), False, tr("tidak ditemukan. Pasang atau isi lokasinya di Pengaturan.")))
    idf = cari_idf(cfg.get("idf_path", ""))
    if idf:
        hasil.append((tr("ESP-IDF"), True, tr("{0}  ({1})").format(idf, versi_idf(idf, git=True) or tr('versi tidak terbaca'))))
    else:
        hasil.append((tr("ESP-IDF"), False, tr("tidak ditemukan (opsional, hanya untuk proyek ESP-IDF).")))
    hasil.append(("pyserial", ADA_PYSERIAL,
                  tr("terpasang (monitor serial dua arah penuh)") if ADA_PYSERIAL
                  else tr("belum ada, monitor memakai arduino-cli. Disarankan: sudo apt install python3-serial")))
    dialog = shutil.which("zenity") or shutil.which("qarma") or shutil.which("kdialog")
    hasil.append((tr("dialog file sistem"), bool(dialog),
                  dialog or tr("tidak ada. Disarankan: sudo apt install zenity")))
    term = cari_terminal()
    hasil.append((tr("terminal (untuk menuconfig)"), bool(term), term[0] if term else tr("tidak ditemukan")))
    grup, anggota = grup_port_serial()
    if grup:
        hasil.append((tr("izin port serial"), anggota,
                      tr("pengguna ada di grup {0}").format(grup) if anggota else
                      tr("pengguna belum di grup {0}: sudo usermod -aG {1} $USER (lalu login ulang)").format(grup, grup)))
    hasil.append(("config", True, file_config()))
    return hasil
