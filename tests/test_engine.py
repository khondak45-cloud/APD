import json
import os
os.environ["APD_LANG"] = "id"  # uji memeriksa pesan berbahasa Indonesia
import stat
import sys
import tempfile
import threading
import time
import types
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import apd_engine as E  # noqa: E402

FAKE_ARDUINO = r'''#!/usr/bin/env python3
import json, os, sys, time, subprocess
a = sys.argv[1:]
log = os.environ.get("FAKE_LOG")
if log:
    open(log, "a").write(" ".join(a) + "\n")
if a[:1] == ["version"]:
    print("arduino-cli  Version: 1.2.0 Commit: abc Date: 2026-01-01")
elif a[:2] == ["board", "list"]:
    print(json.dumps({"detected_ports": [
        {"port": {"address": "/dev/ttyACM0", "protocol": "serial", "label": "ttyACM0"},
         "matching_boards": [{"name": "ESP32S3 Dev Module", "fqbn": "esp32:esp32:esp32s3"}]},
        {"port": {"address": "192.168.1.5", "protocol": "network"}}]}))
elif a[:1] == ["compile"]:
    for i in range(3):
        print("langkah", i, flush=True)
    sys.exit(0)
elif a[:1] == ["monitor"]:
    print("ready", flush=True)
    for baris in sys.stdin:
        print("echo:" + baris.rstrip("\n"), flush=True)
elif a[:1] == ["sleepy"]:
    subprocess.Popen(["sleep", "30"])
    time.sleep(30)
elif a[:1] == ["rusak"]:
    print("bukan json")
elif a[:1] == ["gagal"]:
    sys.stderr.write("kesalahan buatan\n"); sys.exit(2)
'''


def tulis_exe(path, isi):
    with open(path, "w") as f:
        f.write(isi)
    os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)


class DasarUji(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.home_lama = os.environ.get("HOME")
        self.path_lama = os.environ["PATH"]
        os.environ["HOME"] = self.tmp
        os.environ["XDG_CONFIG_HOME"] = os.path.join(self.tmp, "cfg")
        os.environ.pop("IDF_PATH", None)
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(self.bin)
        tulis_exe(os.path.join(self.bin, "arduino-cli"), FAKE_ARDUINO)
        self.log = os.path.join(self.tmp, "arg.log")
        os.environ["FAKE_LOG"] = self.log

    def tearDown(self):
        os.environ["HOME"] = self.home_lama or ""
        os.environ["PATH"] = self.path_lama
        os.environ.pop("FAKE_LOG", None)


class UjiConfig(DasarUji):
    def test_default_dan_tipe_salah(self):
        c = E.rapikan_config({"baud": "cepat", "font": True, "favorit": {}, "mode": "gelap", "asing": 1})
        self.assertEqual(c["baud"], 115200)
        self.assertEqual(c["font"], 11)
        self.assertEqual(c["favorit"], [])
        self.assertEqual(c["mode"], "gelap")
        self.assertNotIn("asing", c)

    def test_simpan_muat_dan_atomik(self):
        c = E.muat_config()
        c["mode"] = "gelap"
        self.assertTrue(E.simpan_config(c))
        self.assertFalse(os.path.exists(E.file_config() + ".tmp"))
        self.assertEqual(E.muat_config()["mode"], "gelap")

    def test_file_rusak_tidak_menjatuhkan(self):
        os.makedirs(E.folder_config())
        with open(E.file_config(), "w") as f:
            f.write("{ rusak")
        self.assertEqual(E.muat_config()["mode"], "cerah")

    def test_migrasi_config_lama(self):
        lama = os.path.join(self.tmp, "apd_config.json")
        with open(lama, "w") as f:
            json.dump({"fqbn": "esp32:esp32:esp32s3", "baud": 9600}, f)
        c = E.muat_config()
        self.assertEqual(c["fqbn"], "esp32:esp32:esp32s3")
        self.assertEqual(c["baud"], 9600)


class UjiProgram(DasarUji):
    def test_cari_di_folder_umum_walau_path_minim(self):
        os.environ["PATH"] = "/usr/bin:/bin"
        self.assertEqual(E.cari_program("arduino-cli"), os.path.join(self.bin, "arduino-cli"))

    def test_kustom_folder_dan_file(self):
        os.environ["PATH"] = "/usr/bin:/bin"
        self.assertEqual(E.cari_program("arduino-cli", self.bin), os.path.join(self.bin, "arduino-cli"))
        self.assertIsNone(E.cari_program("tidak-ada-program-ini"))

    def test_lingkungan_memperluas_path(self):
        os.environ["PATH"] = "/usr/bin:/bin"
        env = E.lingkungan({})
        self.assertIn(self.bin, env["PATH"].split(os.pathsep))


class UjiParser(unittest.TestCase):
    def test_port_format_baru_dan_lama(self):
        baru = {"detected_ports": [
            {"port": {"address": "/dev/ttyUSB0", "protocol": "serial"},
             "matching_boards": [{"name": "X", "fqbn": "a:b:c"}]},
            {"port": {"address": "1.2.3.4", "protocol": "network"}}]}
        self.assertEqual([p["alamat"] for p in E.parse_port(baru)], ["/dev/ttyUSB0"])
        lama = [{"address": "/dev/ttyACM0", "protocol": "serial", "boards": [{"name": "Uno", "fqbn": "arduino:avr:uno"}]}]
        h = E.parse_port(lama)
        self.assertEqual(h[0]["alamat"], "/dev/ttyACM0")
        self.assertEqual(h[0]["fqbn"], "arduino:avr:uno")
        self.assertEqual(E.parse_port(None), [])

    def test_board_listall_dan_details(self):
        d = {"boards": [{"name": "Zed", "fqbn": "esp32:esp32:zed", "platform": {"release": {"name": "esp32"}}},
                        {"name": "Alpha", "fqbn": "esp32:esp32:alpha"}, {"name": "tanpa fqbn"}]}
        h = E.parse_board_listall(d)
        self.assertEqual([b["nama"] for b in h], ["Alpha", "Zed"])
        self.assertEqual(h[1]["plat"], "esp32")
        self.assertEqual(h[0]["pid"], "esp32:esp32")
        det = {"config_options": [{"option": "CDCOnBoot", "option_label": "USB CDC",
                                   "values": [{"value": "default", "value_label": "Off", "selected": True},
                                              {"value": "cdc", "value_label": "On"}]}]}
        o = E.parse_board_details(det)
        self.assertEqual(o[0]["default"], "default")
        self.assertEqual(o[0]["values"][1], ("cdc", "On"))
        self.assertEqual(E.parse_board_details({}), [])

    def test_lib_dan_core(self):
        terpasang = {"installed_libraries": [{"library": {"name": "B", "version": "1", "sentence": "s"}},
                                             {"library": {"name": "A", "version": "2"}}]}
        self.assertEqual([x["nama"] for x in E.parse_lib(terpasang)], ["A", "B"])
        cari = {"libraries": [{"name": "Z", "latest": {"version": "3", "sentence": "z"}}]}
        self.assertEqual(E.parse_lib(cari)[0]["versi"], "3")
        self.assertEqual(E.parse_lib([]), [])
        core = {"platforms": [{"id": "esp32:esp32", "installed_version": "3.0.0", "latest_version": "3.1.0",
                               "releases": {"3.0.0": {"name": "esp32"}}}]}
        c = E.parse_core(core)
        self.assertIn("terbaru 3.1.0", c[0]["info"])
        lama = [{"id": "arduino:avr", "installed": "1.8", "latest": "1.8", "name": "AVR"}]
        self.assertEqual(E.parse_core(lama)[0]["info"], "AVR")


class UjiArduino(DasarUji):
    def test_builder_compile(self):
        ac = E.ArduinoCLI()
        c = ac.compile("esp32:esp32:esp32s3", "/s/tft", verbose=True, warnings="all", port="/dev/ttyACM0")
        self.assertEqual(c[1:], ["compile", "--fqbn", "esp32:esp32:esp32s3", "--verbose", "--warnings", "all",
                                 "--upload", "-p", "/dev/ttyACM0", "/s/tft"])
        c2 = ac.compile("a:b:c", "/s")
        self.assertEqual(c2[1:], ["compile", "--fqbn", "a:b:c", "/s"])

    def test_json_dan_galat(self):
        ac = E.ArduinoCLI()
        data, g = E.jalankan_json(ac.cmd("board", "list", "--format", "json"))
        self.assertIsNone(g)
        self.assertEqual(E.parse_port(data)[0]["fqbn"], "esp32:esp32:esp32s3")
        d2, g2 = E.jalankan_json(ac.cmd("rusak"))
        self.assertIsNone(d2)
        self.assertIn("Format", g2)
        d3, g3 = E.jalankan_json(ac.cmd("gagal"))
        self.assertIn("kesalahan buatan", g3)
        d4, g4 = E.jalankan_json(["program-yang-tidak-ada-xyz"])
        self.assertIn("tidak ditemukan", g4)

    def test_versi(self):
        self.assertIn("1.2.0", E.ArduinoCLI().versi())


class UjiProses(DasarUji):
    def jalan(self, pr, timeout=8):
        keluar, selesai = [], threading.Event()
        kode = []
        pr.mulai(keluar.append, lambda k: (kode.append(k), selesai.set()))
        return keluar, kode, selesai

    def test_keluaran_dan_kode(self):
        pr = E.Proses(E.ArduinoCLI().compile("a:b:c", "/s"))
        keluar, kode, selesai = self.jalan(pr)
        self.assertTrue(selesai.wait(8))
        self.assertEqual(kode, [0])
        self.assertIn("langkah 2", "".join(keluar))

    def test_program_tidak_ada(self):
        with self.assertRaises(OSError):
            E.Proses(["program-yang-tidak-ada-xyz"]).mulai(print, print)

    @staticmethod
    def sleep_hidup():
        """PID proses 'sleep 30' yang masih hidup (zombie tidak dihitung)."""
        hasil = []
        for baris in os.popen("ps -eo pid=,stat=,args=").read().splitlines():
            bagian = baris.split(None, 2)
            if len(bagian) == 3 and bagian[2].strip() == "sleep 30" and not bagian[1].startswith("Z"):
                hasil.append(bagian[0])
        return hasil

    def test_hentikan_membunuh_anak(self):
        pr = E.Proses(E.ArduinoCLI().cmd("sleepy"))
        keluar, kode, selesai = self.jalan(pr)
        time.sleep(0.8)
        self.assertTrue(self.sleep_hidup(), "anak 'sleep 30' harus ada sebelum dihentikan")
        pr.hentikan()
        self.assertTrue(selesai.wait(5))
        time.sleep(0.3)
        self.assertFalse(self.sleep_hidup(), "anak proses harus ikut mati")

    def test_stdin_tidak_menggantung(self):
        # tanpa stdin=True, program yang membaca stdin langsung mendapat EOF
        pr = E.Proses(E.ArduinoCLI().cmd("monitor", "-p", "x"))
        keluar, kode, selesai = self.jalan(pr)
        self.assertTrue(selesai.wait(5))


class UjiMonitorCadangan(DasarUji):
    def test_arduino_cli_dua_arah(self):
        E_ada = E.ADA_PYSERIAL
        E.ADA_PYSERIAL = False
        try:
            teks, berakhir = [], []
            m = E.MonitorSerial("/dev/ttyACM0", 115200, E.ArduinoCLI(), teks.append, berakhir.append)
            m.mulai()
            self.assertEqual(m.mode, "arduino-cli")
            for _ in range(40):
                if "ready" in "".join(teks):
                    break
                time.sleep(0.1)
            m.kirim("halo\n")
            for _ in range(40):
                if "echo:halo" in "".join(teks):
                    break
                time.sleep(0.1)
            self.assertIn("echo:halo", "".join(teks))
            self.assertFalse(m.ganti_baud(9600))  # cadangan: harus mulai ulang
            m.hentikan()
            time.sleep(0.2)
            self.assertEqual(berakhir, [])  # dihentikan sendiri, bukan "terputus"
            self.assertFalse(m.aktif)
        finally:
            E.ADA_PYSERIAL = E_ada


class FakeSerialModul:
    """Pengganti modul pyserial untuk menguji jalur pyserial tanpa perangkat."""
    class SerialException(OSError):
        pass

    instans = []

    class Serial:
        def __init__(self):
            self.port = self.baudrate = self.timeout = self.write_timeout = None
            self.dtr = self.rts = True
            self.dibuka = False
            self.masuk = bytearray()
            self.keluar = bytearray()
            self.mati = False
            self.lock = threading.Lock()
            FakeSerialModul.instans.append(self)
            self.dtr_saat_buka = None

        def open(self):
            if self.port == "/dev/izin":
                raise PermissionError(13, "Permission denied")
            self.dtr_saat_buka = self.dtr
            self.dibuka = True

        @property
        def in_waiting(self):
            return len(self.masuk)

        def read(self, n=1):
            if self.mati:
                raise OSError("device disconnected")
            time.sleep(0.02)
            with self.lock:
                d = bytes(self.masuk[:n])
                del self.masuk[:n]
            return d

        def write(self, data):
            self.keluar += data

        def close(self):
            self.dibuka = False


class UjiMonitorPyserial(DasarUji):
    def setUp(self):
        super().setUp()
        self.lama = (E.ADA_PYSERIAL, E._serial)
        E.ADA_PYSERIAL, E._serial = True, FakeSerialModul
        FakeSerialModul.instans.clear()

    def tearDown(self):
        E.ADA_PYSERIAL, E._serial = self.lama
        super().tearDown()

    def test_baca_kirim_baud(self):
        teks, berakhir = [], []
        m = E.MonitorSerial("/dev/ttyACM0", 115200, E.ArduinoCLI(), teks.append, berakhir.append)
        m.mulai()
        s = FakeSerialModul.instans[0]
        self.assertEqual(m.mode, "pyserial")
        self.assertFalse(s.dtr_saat_buka, "DTR harus mati saat dibuka supaya board tidak reset")
        s.masuk += "Halo ✓\n".encode()
        for _ in range(40):
            if "Halo" in "".join(teks):
                break
            time.sleep(0.05)
        self.assertIn("Halo ✓", "".join(teks))
        m.kirim("perintah\r\n")
        self.assertEqual(bytes(s.keluar), b"perintah\r\n")
        self.assertTrue(m.ganti_baud(9600))
        self.assertEqual(s.baudrate, 9600)
        m.hentikan()
        self.assertFalse(s.dibuka)
        self.assertEqual(berakhir, [])

    def test_utf8_terpotong_tidak_rusak(self):
        teks = []
        m = E.MonitorSerial("/dev/ttyACM0", 115200, E.ArduinoCLI(), teks.append, lambda k: None)
        m.mulai()
        s = FakeSerialModul.instans[0]
        byte = "é".encode()
        s.masuk += byte[:1]
        time.sleep(0.15)
        s.masuk += byte[1:]
        time.sleep(0.2)
        m.hentikan()
        self.assertEqual("".join(teks), "é")

    def test_kabel_dicabut(self):
        berakhir = []
        m = E.MonitorSerial("/dev/ttyACM0", 115200, E.ArduinoCLI(), lambda t: None, berakhir.append)
        m.mulai()
        FakeSerialModul.instans[0].mati = True
        for _ in range(40):
            if berakhir:
                break
            time.sleep(0.05)
        self.assertEqual(berakhir, [1])
        self.assertFalse(m.aktif)

    def test_pesan_izin(self):
        m = E.MonitorSerial("/dev/izin", 115200, E.ArduinoCLI(), lambda t: None, lambda k: None)
        with self.assertRaises(OSError) as cm:
            m.mulai()
        self.assertIn("dialout", str(cm.exception))


class UjiIDF(DasarUji):
    def buat_idf(self):
        idf = os.path.join(self.tmp, "esp", "v5.3", "esp-idf")
        os.makedirs(os.path.join(idf, "tools"))
        tulis_exe(os.path.join(idf, "tools", "idf.py"), "#!/bin/sh\n")
        tulis_exe(os.path.join(idf, "export.sh"),
                  'echo "export-args:$#" >> "$FAKE_LOG"\n'
                  'export PATH="$(dirname "${BASH_SOURCE[0]}")/tools:$PATH"\n')
        # idf.py palsu mencatat argumennya
        tulis_exe(os.path.join(idf, "tools", "idf.py"),
                  '#!/bin/bash\necho "idf.py $@ (cwd=$(basename "$PWD"))" >> "$FAKE_LOG"\n')
        return idf

    def test_cari_idf(self):
        self.assertIsNone(E.cari_idf())
        idf = self.buat_idf()
        self.assertEqual(E.cari_idf(), idf)
        self.assertEqual(E.cari_idf(idf), idf)
        os.environ["IDF_PATH"] = idf
        self.assertEqual(E.cari_idf(), idf)

    def test_proyek_dan_target(self):
        main = E.buat_proyek_idf(self.tmp, "hello-idf")
        akar = os.path.dirname(os.path.dirname(main))
        self.assertTrue(E.adalah_proyek_idf(akar))
        self.assertEqual(E.akar_proyek_idf(main), akar)
        self.assertEqual(E.akar_proyek_idf(os.path.join(akar, "main")), akar)
        self.assertEqual(E.file_utama_proyek(akar), main)
        self.assertIsNone(E.akar_proyek_idf(self.tmp))
        self.assertIsNone(E.target_proyek(akar))
        with open(os.path.join(akar, "sdkconfig"), "w") as f:
            f.write('CONFIG_FOO=y\nCONFIG_IDF_TARGET="esp32s3"\n')
        self.assertEqual(E.target_proyek(akar), "esp32s3")
        with self.assertRaises(FileExistsError):
            E.buat_proyek_idf(self.tmp, "hello-idf")
        with self.assertRaises(ValueError):
            E.buat_proyek_idf(self.tmp, "nama jelek!")

    def test_cmd_idf_jalan(self):
        idf = self.buat_idf()
        main = E.buat_proyek_idf(self.tmp, "proj spasi".replace(" ", "_"))
        akar = os.path.dirname(os.path.dirname(main))
        pr = E.Proses(E.cmd_idf(idf, E.idf_args_flash("/dev/ttyACM0", 460800)), cwd=akar, env=E.lingkungan({}))
        keluar, selesai, kode = [], threading.Event(), []
        pr.mulai(keluar.append, lambda k: (kode.append(k), selesai.set()))
        self.assertTrue(selesai.wait(8))
        log = open(self.log).read()
        self.assertIn("export-args:0", log, "export.sh tidak boleh menerima argumen")
        self.assertIn("idf.py -p /dev/ttyACM0 -b 460800 flash (cwd=proj_spasi)", log)
        self.assertEqual(kode, [0])

    def test_cmd_idf_export_gagal(self):
        idf = os.path.join(self.tmp, "idf-rusak")
        os.makedirs(idf)
        tulis_exe(os.path.join(idf, "export.sh"), "return 1\n")
        pr = E.Proses(E.cmd_idf(idf, ["build"]))
        keluar, selesai, kode = [], threading.Event(), []
        pr.mulai(keluar.append, lambda k: (kode.append(k), selesai.set()))
        self.assertTrue(selesai.wait(8))
        self.assertEqual(kode, [127])
        self.assertIn("Gagal memuat ESP-IDF", "".join(keluar))

    def test_menuconfig_di_terminal(self):
        idf = self.buat_idf()
        main = E.buat_proyek_idf(self.tmp, "mc")
        akar = os.path.dirname(os.path.dirname(main))
        # terminal palsu: menjalankan argumen terakhir
        tulis_exe(os.path.join(self.bin, "x-terminal-emulator"), '#!/bin/bash\nshift\nexec "$@"\n')
        os.environ["PATH"] = self.bin + os.pathsep + self.path_lama
        p = E.buka_di_terminal(idf, akar, ["menuconfig"])
        self.assertIsNotNone(p)
        for _ in range(60):
            if os.path.exists(self.log) and "menuconfig" in open(self.log).read():
                break
            time.sleep(0.1)
        self.assertIn("idf.py menuconfig (cwd=mc)", open(self.log).read())

    def test_tambah_ke_cmake(self):
        main = E.buat_proyek_idf(self.tmp, "cm")
        folder = os.path.dirname(main)
        self.assertTrue(E.tambah_ke_cmake(folder, "fungsi.c"))
        isi = open(os.path.join(folder, "CMakeLists.txt")).read()
        self.assertIn('SRCS "main.c" "fungsi.c"', isi)
        self.assertFalse(E.tambah_ke_cmake(folder, "fungsi.c"), "tidak boleh ganda")
        self.assertTrue(E.tambah_ke_cmake(folder, "util.cpp"))
        self.assertIn('"util.cpp"', open(os.path.join(folder, "CMakeLists.txt")).read())
        self.assertIn("INCLUDE_DIRS", open(os.path.join(folder, "CMakeLists.txt")).read())
        self.assertFalse(E.tambah_ke_cmake(self.tmp, "x.c"), "tanpa CMakeLists di folder itu")

    def test_tanpa_terminal(self):
        os.environ["PATH"] = "/nonexistent"
        self.assertIsNone(E.buka_di_terminal("/x", "/y", ["menuconfig"]))


class UjiPort(unittest.TestCase):
    def test_gabung(self):
        self.assertEqual(E.gabung_port(["a", "b"], ["b", "c"], []), ["a", "b", "c"])


class UjiDiagnosa(DasarUji):
    def test_diagnosa(self):
        d = E.diagnosa(E.muat_config())
        nama = [x[0] for x in d]
        self.assertIn("arduino-cli", nama)
        self.assertIn("ESP-IDF", nama)
        self.assertTrue(dict((x[0], x[1]) for x in d)["arduino-cli"])


class TesFitur061(unittest.TestCase):
    def test_alamat_dan_ukuran(self):
        self.assertTrue(E.alamat_jaringan("192.168.1.7"))
        self.assertFalse(E.alamat_jaringan("/dev/ttyACM0"))
        self.assertEqual(E.ukuran(1860832), "1.77 MB")
        teks = "Sketch uses 1860832 bytes (35%) of program storage space. Maximum is 5242880 bytes."
        self.assertEqual(E.ringkas_ukuran(teks), [("program", 1860832, 5242880)])

    def test_angka_baris(self):
        self.assertEqual(E.angka_baris("suhu: 28.5, lembap:70"), [("suhu", 28.5), ("lembap", 70.0)])
        self.assertIsNone(E.angka_baris("WiFi tersambung"))

    def test_perintah_ota(self):
        self.assertNotIn("--upload", E.ArduinoCLI().compile("a:b:c", "x"))
        cmd = E.ArduinoCLI().upload_ota("a:b:c", "x", "10.0.0.2", "rahasia")
        self.assertIn("password=rahasia", cmd)
        self.assertIn("network", cmd)


if __name__ == "__main__":
    unittest.main(verbosity=2)
