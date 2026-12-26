import hashlib
import http.server
import io
import json
import os
os.environ["APD_LANG"] = "id"  # uji memeriksa pesan berbahasa Indonesia
import stat
import sys
import tarfile
import tempfile
import threading
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import apd_engine as E  # noqa: E402
import apd_setup as S  # noqa: E402

FAKE_BIN = b'''#!/bin/sh
case "$1" in
 version) echo "arduino-cli  Version: 9.9.9 Commit: abc";;
 config)
   if [ "$2" = "init" ]; then mkdir -p "$HOME/.arduino15"; echo "x: y" > "$HOME/.arduino15/arduino-cli.yaml"; echo "Config file written";
   elif [ "$2" = "get" ]; then echo "[]";
   elif [ "$2" = "add" ]; then echo "$@" >> "$HOME/cfg_log"; fi;;
 core) echo "core $2 $3" >> "$HOME/core_log"
   if [ "$2" = "list" ]; then echo '{"platforms":[]}'; fi;;
esac
'''


def buat_tar(anggota):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        for nama, isi in anggota:
            ti = tarfile.TarInfo(nama)
            ti.size = len(isi)
            ti.mode = 0o755
            t.addfile(ti, io.BytesIO(isi))
    return buf.getvalue()


class ServerPalsu:
    """Server HTTP lokal yang meniru GitHub releases."""

    def __init__(self):
        self.rute = {}
        rute = self.rute

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                r = rute.get(self.path)
                if r is None:
                    self.send_response(404)
                    self.end_headers()
                    return
                status, header, isi = r
                self.send_response(status)
                for k, v in header.items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(isi)))
                self.end_headers()
                self.wfile.write(isi)

            def log_message(self, *a):
                pass
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.httpd.server_port}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def tutup(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def tulis_exe(path, isi):
    with open(path, "w") as f:
        f.write(isi)
    os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)


class Dasar(unittest.TestCase):
    VERSI = "9.9.9"

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.env_lama = dict(os.environ)
        os.environ["HOME"] = self.tmp
        os.environ["XDG_CONFIG_HOME"] = os.path.join(self.tmp, "cfg")
        os.environ["XDG_DATA_HOME"] = os.path.join(self.tmp, "data")
        os.environ["PATH"] = "/usr/bin:/bin"
        self.srv = ServerPalsu()
        self.basis_lama = S.BASIS_GITHUB, S.BASIS_API
        S.BASIS_GITHUB = S.BASIS_API = self.srv.url
        self.s = dict(os="Linux", sistem="Linux", mesin="x86_64", arch="64bit", distro_id="debian",
                      distro_mirip="", distro="Debian GNU/Linux 13", pengelola_paket="apt-get", didukung=True)

    def tearDown(self):
        self.srv.tutup()
        S.BASIS_GITHUB, S.BASIS_API = self.basis_lama
        os.environ.clear()
        os.environ.update(self.env_lama)

    def pasang_rilis(self, biner=FAKE_BIN, hash_salah=False, tanpa_checksum=False, anggota_ekstra=()):
        arsip = buat_tar([("LICENSE.txt", b"x"), *anggota_ekstra, ("arduino-cli", biner)])
        nama = S.nama_arsip(self.VERSI, self.s)
        h = hashlib.sha256(arsip).hexdigest()
        if hash_salah:
            h = "0" * 64
        dasar = f"/arduino/arduino-cli/releases/download/v{self.VERSI}"
        self.srv.rute[f"{dasar}/{nama}"] = (200, {}, arsip)
        if not tanpa_checksum:
            self.srv.rute[f"{dasar}/{self.VERSI}-checksums.txt"] = (
                200, {}, f"{h}  {nama}\n{'1' * 64}  lain.zip\n".encode())
        self.srv.rute["/arduino/arduino-cli/releases/latest"] = (
            302, {"Location": f"/arduino/arduino-cli/releases/tag/v{self.VERSI}"}, b"")


class UjiDeteksi(unittest.TestCase):
    def cek(self, sistem, mesin, os_harap, arch_harap, maxsize=2 ** 63 - 1):
        with mock.patch("platform.system", return_value=sistem), mock.patch("platform.machine", return_value=mesin), \
                mock.patch.object(sys, "maxsize", maxsize):
            d = S.deteksi_sistem()
        self.assertEqual((d["os"], d["arch"]), (os_harap, arch_harap), d)
        return d

    def test_peta(self):
        self.assertTrue(self.cek("Linux", "x86_64", "Linux", "64bit")["didukung"])
        self.cek("Linux", "aarch64", "Linux", "ARM64")
        self.cek("Linux", "armv7l", "Linux", "ARMv7")
        self.cek("Linux", "armv6l", "Linux", "ARMv6")
        self.cek("Linux", "i686", "Linux", "32bit")
        self.cek("Darwin", "arm64", "macOS", "ARM64")
        self.cek("Windows", "AMD64", "Windows", "64bit")

    def test_userland_32bit_di_kernel_64bit(self):
        self.cek("Linux", "aarch64", "Linux", "ARMv7", maxsize=2 ** 31 - 1)
        self.cek("Linux", "x86_64", "Linux", "32bit", maxsize=2 ** 31 - 1)

    def test_tak_dikenal(self):
        d = self.cek("Linux", "riscv64", "Linux", None)
        self.assertFalse(d["didukung"])

    def test_nama_arsip(self):
        s = dict(os="Linux", arch="ARM64")
        self.assertEqual(S.nama_arsip("1.2.3", s), "arduino-cli_1.2.3_Linux_ARM64.tar.gz")
        self.assertEqual(S.nama_arsip("1.2.3", dict(os="Windows", arch="64bit")), "arduino-cli_1.2.3_Windows_64bit.zip")

    def test_os_release(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write('PRETTY_NAME="Linux Mint 22"\nID=linuxmint\nID_LIKE="ubuntu debian"\n# komentar\n')
        r = S.baca_os_release(f.name)
        self.assertEqual((r["ID"], r["ID_LIKE"]), ("linuxmint", "ubuntu debian"))
        self.assertEqual(S.baca_os_release("/tidak/ada"), {})

    def test_paket_dep_lengkap(self):
        for pengelola, paket in S.PAKET_DEP.items():
            self.assertEqual(len(paket), 3, pengelola)


class UjiUnduh(Dasar):
    def test_cari_hash(self):
        t = "aaa  file1.tar.gz\nBBB *file2.tar.gz\n"
        self.assertEqual(S.cari_hash(t, "file1.tar.gz"), "aaa")
        self.assertEqual(S.cari_hash(t, "file2.tar.gz"), "bbb")
        self.assertIsNone(S.cari_hash(t, "nol"))

    def test_versi_via_redirect(self):
        self.pasang_rilis()
        self.assertEqual(S.versi_terbaru(), "9.9.9")

    def test_versi_via_api_cadangan(self):
        self.srv.rute["/arduino/arduino-cli/releases/latest"] = (200, {}, b"halaman biasa")
        self.srv.rute["/repos/arduino/arduino-cli/releases/latest"] = (200, {}, json.dumps({"tag_name": "v8.1.0"}).encode())
        self.assertEqual(S.versi_terbaru(), "8.1.0")

    def test_versi_gagal(self):
        with self.assertRaises(S.GalatSetup) as cm:
            S.versi_terbaru()
        self.assertIn("internet", str(cm.exception))

    def test_pasang_sukses(self):
        self.pasang_rilis()
        log, prog = [], []
        path, versi = S.pasang_arduino_cli(self.s, log=log.append, progres=lambda a, b: prog.append((a, b)))
        self.assertEqual(versi, "9.9.9")
        self.assertEqual(path, os.path.join(E.folder_bin_apd(), "arduino-cli"))
        self.assertTrue(os.access(path, os.X_OK))
        self.assertTrue(prog and prog[-1][0] == prog[-1][1] > 0)
        self.assertIn("Checksum cocok", "".join(log))
        # E.cari_program menemukannya walau PATH minim
        self.assertEqual(E.cari_program("arduino-cli"), path)

    def test_checksum_salah_dibatalkan(self):
        self.pasang_rilis(hash_salah=True)
        with self.assertRaises(S.GalatSetup) as cm:
            S.pasang_arduino_cli(self.s, log=lambda t: None)
        self.assertIn("Checksum", str(cm.exception))
        self.assertFalse(os.path.exists(os.path.join(E.folder_bin_apd(), "arduino-cli")))

    def test_tanpa_checksum_ditolak(self):
        self.pasang_rilis(tanpa_checksum=True)
        with self.assertRaises(S.GalatSetup):
            S.pasang_arduino_cli(self.s, log=lambda t: None)

    def test_arsip_404(self):
        self.pasang_rilis()
        nama = S.nama_arsip(self.VERSI, self.s)
        del self.srv.rute[f"/arduino/arduino-cli/releases/download/v9.9.9/{nama}"]
        with self.assertRaises(S.GalatSetup) as cm:
            S.pasang_arduino_cli(self.s, log=lambda t: None)
        self.assertIn("404", str(cm.exception))

    def test_biner_rusak_tidak_bisa_jalan(self):
        self.pasang_rilis(biner=b"bukan program")
        with self.assertRaises(S.GalatSetup) as cm:
            S.pasang_arduino_cli(self.s, log=lambda t: None)
        self.assertIn("tidak bisa dijalankan", str(cm.exception))

    def test_ekstrak_aman_dari_path_berbahaya(self):
        self.pasang_rilis(anggota_ekstra=[("../../evil.txt", b"jahat"), ("/tmp/evil_abs.txt", b"jahat")])
        S.pasang_arduino_cli(self.s, log=lambda t: None)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "evil.txt")))
        self.assertFalse(os.path.exists(os.path.join(os.path.dirname(self.tmp), "evil.txt")))
        self.assertFalse(os.path.exists("/tmp/evil_abs.txt"))
        self.assertEqual(sorted(os.listdir(E.folder_bin_apd())), ["arduino-cli"])

    def test_arsitektur_tak_didukung(self):
        with self.assertRaises(S.GalatSetup):
            S.pasang_arduino_cli(dict(self.s, didukung=False, arch=None, mesin="riscv64"), log=lambda t: None)


class UjiRencana(Dasar):
    def test_rencana_awal_segar(self):
        langkah = S.susun_rencana(E.muat_config(), self.s)
        ids = [l["id"] for l in langkah]
        self.assertEqual(ids[:2], ["arduino_cli", "config"])
        self.assertIn("core_esp32", ids)
        self.assertTrue(S.butuh_penyiap(langkah))

    def test_windows_punya_rencana(self):
        ids = [l["id"] for l in S.susun_rencana(E.muat_config(), dict(self.s, os="Windows"))]
        self.assertIn("arduino_cli", ids)

    def test_nama_checksum_resmi(self):
        diminta = []
        with mock.patch.object(S, "_ambil_teks", lambda u, **k: diminta.append(u) or "x"):
            S.ambil_checksum("d", "1.6.1")
        self.assertEqual(diminta, ["d/1.6.1-checksums.txt"])

    def test_gangguan_sementara_diulang(self):
        n = []

        def gagal_dulu():
            n.append(1)
            if len(n) < 3:
                raise OSError("putus")
            return "ok"
        with mock.patch.object(S, "JEDA_ULANG", (0, 0)):
            self.assertEqual(S._coba(gagal_dulu, "{0}{1}", "{0}", "u"), "ok")

    def test_port_kosong_dan_nama_asli(self):
        with mock.patch.object(E.glob, "glob", lambda p: []):
            self.assertEqual(E.daftar_port_sistem(), [])
        with mock.patch.object(E.glob, "glob", lambda p: ["/dev/ttyUSB10", "/dev/ttyUSB2"] if "USB" in p else []):
            self.assertEqual(E.daftar_port_sistem(), ["/dev/ttyUSB2", "/dev/ttyUSB10"])

    def test_idf_folder_orang_tidak_dihapus(self):
        tujuan = tempfile.mkdtemp()
        tulis_exe(os.path.join(tujuan, "catatan"), "x")
        with mock.patch.object(S, "alat_idf_kurang", lambda: []):
            with self.assertRaises(S.GalatSetup):
                S.pasang_idf(self.s, log=lambda t: None, tujuan=tujuan)
        self.assertTrue(os.path.exists(os.path.join(tujuan, "catatan")))

    def test_pengguna_lama_tidak_butuh_penyiap(self):
        # arduino-cli sudah ada + konfigurasi ada => tidak ada langkah wajib
        os.makedirs(E.folder_bin_apd())
        tulis_exe(os.path.join(E.folder_bin_apd(), "arduino-cli"), FAKE_BIN.decode())
        os.makedirs(os.path.join(self.tmp, ".arduino15"))
        open(os.path.join(self.tmp, ".arduino15", "arduino-cli.yaml"), "w").write("x: y\n")
        langkah = S.susun_rencana(E.muat_config(), self.s)
        self.assertFalse(S.butuh_penyiap(langkah))

    def test_alur_penuh(self):
        self.pasang_rilis()
        log, mulai = [], []
        cfg = E.muat_config()
        hasil = S.jalankan_rencana(["arduino_cli", "config", "core_esp32"], cfg, self.s,
                                   log=log.append, mulai_langkah=mulai.append)
        self.assertEqual([(h[0], h[1]) for h in hasil],
                         [("arduino_cli", True), ("config", True), ("core_esp32", True)], hasil)
        self.assertEqual(mulai, ["arduino_cli", "config", "core_esp32"])
        self.assertTrue(os.path.isdir(S.folder_sketch_bawaan()))
        self.assertTrue(S.config_arduino_ada())
        self.assertIn(S.URL_ESP32_INDEX, open(os.path.join(self.tmp, "cfg_log")).read())
        isi_core = open(os.path.join(self.tmp, "core_log")).read()
        self.assertIn("core update-index", isi_core)
        self.assertIn("core install esp32:esp32", isi_core)
        # setelah penyiap, rencana tidak lagi punya langkah wajib
        self.assertFalse(S.butuh_penyiap(S.susun_rencana(E.muat_config(), self.s)))

    def test_gagal_unduh_menghentikan_langkah_lain(self):
        self.pasang_rilis(hash_salah=True)
        hasil = S.jalankan_rencana(["arduino_cli", "config", "core_esp32"], E.muat_config(), self.s, log=lambda t: None)
        self.assertEqual(len(hasil), 1)
        self.assertFalse(hasil[0][1])

    def test_izin_serial(self):
        with mock.patch.object(E, "grup_port_serial", return_value=("dialout", False)):
            with mock.patch("shutil.which", return_value=None):
                with self.assertRaises(S.GalatSetup) as cm:
                    S.perbaiki_izin_serial(lambda t: None)
                self.assertIn("sudo usermod -aG dialout", str(cm.exception))
            # pkexec palsu yang berhasil
            tulis_exe(os.path.join(self.tmp, "pkexec"), "#!/bin/sh\necho \"pkexec $@\" >> \"$HOME/pk_log\"\n")
            with mock.patch("shutil.which", return_value=os.path.join(self.tmp, "pkexec")):
                with mock.patch.object(S, "jalankan_blok", wraps=S.jalankan_blok) as jb:
                    # ganti perintah pkexec ke skrip palsu lewat PATH
                    os.environ["PATH"] = self.tmp + ":/usr/bin:/bin"
                    S.perbaiki_izin_serial(lambda t: None)
                self.assertEqual(jb.call_args[0][0][:3], ["pkexec", "usermod", "-aG"])
        self.assertIn("usermod -aG dialout", open(os.path.join(self.tmp, "pk_log")).read())

    def test_izin_serial_sudah_anggota(self):
        with mock.patch.object(E, "grup_port_serial", return_value=("dialout", True)):
            S.perbaiki_izin_serial(lambda t: None)  # tidak melakukan apa-apa


class UjiPenanda(Dasar):
    def test_sekali_saja(self):
        cfg = E.muat_config()
        self.assertFalse(S.sudah_selesai(cfg))
        S.tandai_selesai(cfg, self.s, "dilewati")
        cfg2 = E.muat_config()
        self.assertTrue(S.sudah_selesai(cfg2))
        self.assertEqual(cfg2["setup_info"]["status"], "dilewati")
        self.assertEqual(cfg2["setup_info"]["arch"], "64bit")
        # penanda bertahan walau pengaturan lain disimpan ulang
        cfg2["mode"] = "gelap"
        E.simpan_config(cfg2)
        self.assertTrue(S.sudah_selesai(E.muat_config()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
