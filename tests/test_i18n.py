import json
import os
import sys
import unittest

os.environ["APD_LANG"] = "id"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import apd_i18n as I  # noqa: E402


class UjiBahasa(unittest.TestCase):
    def tearDown(self):
        I.atur("id")

    def test_tersedia(self):
        t = I.tersedia()
        self.assertEqual(t[0], "id")
        self.assertIn("en", t)

    def test_deteksi_dari_lingkungan(self):
        self.assertEqual(I.bahasa_sistem({"LANG": "id_ID.UTF-8"}), "id")
        self.assertEqual(I.bahasa_sistem({"LANG": "en_US.UTF-8"}), "en")
        self.assertEqual(I.bahasa_sistem({"LANG": "in_ID"}), "id")
        self.assertEqual(I.bahasa_sistem({"LC_ALL": "id_ID.UTF-8", "LANG": "en_US.UTF-8"}), "id")
        self.assertEqual(I.bahasa_sistem({"LANGUAGE": "id:en"}), "id")
        self.assertEqual(I.bahasa_sistem({"LANG": "de_DE.UTF-8"}), "en")  # tanpa katalog -> Inggris
        self.assertEqual(I.bahasa_sistem({"LANG": "C"}), "en")
        self.assertEqual(I.bahasa_sistem({}), "en")

    def test_tr_sumber_dan_inggris(self):
        I.atur("id")
        self.assertEqual(I.tr("Simpan semua"), "Simpan semua")
        I.atur("en")
        self.assertEqual(I.kode_aktif(), "en")
        self.assertEqual(I.tr("Simpan semua"), "Save all")
        self.assertEqual(I.tr("teks yang tidak ada di katalog"), "teks yang tidak ada di katalog")
        self.assertEqual(I.tr("Dibuka: ") + "x", "Opened: x")

    def test_format_dengan_placeholder(self):
        I.atur("en")
        self.assertEqual(I.tr("{0} port terdeteksi.").format(3), "3 ports detected.")
        I.atur("id")
        self.assertEqual(I.tr("{0} port terdeteksi.").format(3), "3 port terdeteksi.")

    def test_pilihan_tidak_dikenal_jatuh_ke_inggris(self):
        self.assertEqual(I.atur("xx"), "en")
        self.assertEqual(I.atur("auto"), I.bahasa_sistem())

    def test_katalog_baru_otomatis_tersedia(self):
        path = os.path.join(I.folder_locale(), "zz.json")
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"Simpan semua": "Alles speichern"}, f)
            self.assertIn("zz", I.tersedia())
            I.atur("zz")
            self.assertEqual(I.tr("Simpan semua"), "Alles speichern")
            self.assertEqual(I.tr("Dibuka: "), "Dibuka: ")  # yang belum diterjemahkan tetap Indonesia
        finally:
            os.remove(path)

    def test_katalog_rusak_tidak_menjatuhkan(self):
        path = os.path.join(I.folder_locale(), "yy.json")
        try:
            with open(path, "w") as f:
                f.write("{ rusak")
            self.assertEqual(I.atur("yy"), "id")
        finally:
            os.remove(path)


if __name__ == "__main__":
    unittest.main(verbosity=2)
