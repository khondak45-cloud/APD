"""Alat pengembang: mencari teks antarmuka (Indonesia) di kode lalu membungkusnya dengan tr().

  python3 tools/i18n_ekstrak.py daftar    -> tampilkan teks otomatis + calon yang TIDAK dipilih (untuk ditinjau)
  python3 tools/i18n_ekstrak.py terapkan  -> tulis ulang berkas: "teks" -> tr("teks"), f"..{x}" -> tr("..{0}").format(x)
  python3 tools/i18n_ekstrak.py katalog   -> cetak semua msgid sebagai JSON (kerangka locale/en.json)
Kode di tingkat modul/kelas tidak diubah (bahasa dipilih setelah impor); hanya isi fungsi.
"""
import ast
import json
import os
import re
import sys

_AKAR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
BERKAS = ["apd_app.py", "apd_engine.py", "apd_setup.py"] + sorted(
    "apd_ui/" + n for n in os.listdir(os.path.join(_AKAR, "apd_ui")) if n.endswith(".py"))
DASAR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
FUNC_ATTR = {"showinfo", "showwarning", "showerror", "askyesno", "askyesnocancel", "askokcancel", "cetak",
             "_catat", "tanya", "ganti_teks", "dialog_native", "tampil_balasan"}
FUNC_NAMA = {"log", "GalatSetup", "OSError", "ValueError", "pesan_info"}
ABAIKAN = {"APD", "Windows", "Linux", "macOS", "idf.py "}  # nama merek/OS: tidak pernah diterjemahkan
KW = {"text", "title", "ket", "judul", "tip", "pesan", "message"}
# baris (nomor) yang dipilih/ditolak manual, per berkas: dibaca dari tools/i18n_manual.json
MANUAL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "i18n_manual.json")


def muat_manual():
    try:
        with open(MANUAL, encoding="utf-8") as f:
            return json.load(f)
    except OSError:
        return {}


class Penelusur(ast.NodeVisitor):
    def __init__(self):
        self.tumpukan = []
        self.hasil = []  # (node, induk_rantai, di_fungsi)

    def generic_visit(self, node):
        self.tumpukan.append(node)
        super().generic_visit(node)
        self.tumpukan.pop()

    def visit_Constant(self, node):
        if isinstance(node.value, str):
            self.hasil.append((node, list(self.tumpukan)))

    def visit_JoinedStr(self, node):
        self.hasil.append((node, list(self.tumpukan)))  # jangan turun ke bagian-bagiannya


def docstring_ids(tree):
    ids = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.body:
            b = n.body[0]
            if isinstance(b, ast.Expr) and isinstance(b.value, ast.Constant) and isinstance(b.value.value, str):
                ids.add(id(b.value))
    return ids


def nama_func(call):
    f = call.func
    if isinstance(f, ast.Attribute):
        return f.attr, f.value
    if isinstance(f, ast.Name):
        return f.id, None
    return None, None


def otomatis(node, rantai):
    """Aturan otomatis: apakah 'node' teks yang tampil ke pengguna?"""
    if not any(isinstance(a, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)) for a in rantai):
        return False
    induk = rantai[-1] if rantai else None
    if isinstance(induk, ast.keyword) and induk.arg in KW:
        return True
    if isinstance(induk, ast.Call) and node in induk.args:
        nama, penerima = nama_func(induk)
        if nama in FUNC_ATTR and isinstance(induk.func, ast.Attribute):
            return True
        if nama in FUNC_NAMA and isinstance(induk.func, ast.Name):
            return True
        if nama == "set" and isinstance(penerima, ast.Attribute) and penerima.attr.startswith("var_"):
            return True
        if nama == "set" and isinstance(penerima, ast.Name) and penerima.id.startswith("var"):
            return True
        if nama == "Tombol" and induk.args.index(node) in (2, 4):
            return True
    return False


def cocok_manual(node, daftar):
    """Entri 'LINE' = semua string di baris itu; 'LINE:NILAI' = hanya string bernilai tepat itu; 'LINE:*' = f-string."""
    for e in daftar:
        e = str(e)
        baris, _, nilai = e.partition(":")
        if int(baris) != node.lineno:
            continue
        if not nilai:
            return True
        if nilai == "*" and isinstance(node, ast.JoinedStr):
            return True
        if isinstance(node, ast.Constant) and node.value == nilai:
            return True
    return False


def kode_biasa(s):
    """Heuristik: string ini kemungkinan kode (bukan teks antarmuka)?"""
    if not re.search(r"[A-Za-z]{2,}", s):
        return True
    if (s.startswith("<") and s.endswith(">")) or s.startswith("#") or "\\" in s or "(?" in s:
        return True
    if re.fullmatch(r"[\w.\-/:%+*$@~]+", s) and " " not in s:
        return True
    return False


def teks_dari(node):
    return node.value if isinstance(node, ast.Constant) else None


def msgid_dan_arg(node, sumber):
    """Untuk JoinedStr: (msgid_dengan_{0}, [sumber_ekspresi]). Untuk string biasa: (nilai, [])."""
    if isinstance(node, ast.Constant):
        return node.value, []
    bagian, args = [], []
    for v in node.values:
        if isinstance(v, ast.Constant):
            bagian.append(v.value.replace("{", "{{").replace("}", "}}"))
        elif isinstance(v, ast.FormattedValue):
            spek = ""
            if v.format_spec is not None:
                if not all(isinstance(x, ast.Constant) for x in v.format_spec.values):
                    raise ValueError("format_spec dinamis")
                spek = ":" + "".join(x.value for x in v.format_spec.values)
            konv = {-1: "", 115: "!s", 114: "!r", 97: "!a"}[v.conversion]
            bagian.append("{%d%s%s}" % (len(args), konv, spek))
            args.append(ast.get_source_segment(sumber, v.value))
        else:
            raise ValueError("bagian f-string tak dikenal")
    return "".join(bagian), args


def pindai(berkas):
    path = os.path.join(DASAR, berkas)
    sumber = open(path, encoding="utf-8").read()
    pohon = ast.parse(sumber)
    doc = docstring_ids(pohon)
    pen = Penelusur()
    pen.visit(pohon)
    manual = muat_manual().get(berkas, {})
    ikut, tolak = manual.get("ikut", []), set(manual.get("tolak", []))
    terpilih, calon = [], []
    for node, rantai in pen.hasil:
        if id(node) in doc:
            continue
        s = teks_dari(node) if isinstance(node, ast.Constant) else "<f-string>"
        baris = node.lineno
        di_fungsi = any(isinstance(a, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)) for a in rantai)
        if baris in tolak or (isinstance(node, ast.Constant) and node.value in ABAIKAN):
            continue
        # string yang sudah dibungkus tr(...) dilewati
        induk = rantai[-1] if rantai else None
        if isinstance(induk, ast.Call) and isinstance(induk.func, ast.Name) and induk.func.id == "tr":
            continue
        if cocok_manual(node, ikut) or otomatis(node, rantai):
            terpilih.append((node, sumber))
        elif di_fungsi and not (isinstance(node, ast.Constant) and kode_biasa(s)):
            calon.append((node, sumber, rantai))
    return path, sumber, terpilih, calon


def daftar():
    for b in BERKAS:
        path, sumber, terpilih, calon = pindai(b)
        print(f"\n===== {b}: terpilih {len(terpilih)}, calon belum dipilih {len(calon)} =====")
        for node, _, rantai in calon:
            seg = ast.get_source_segment(sumber, node) or ""
            seg = " ".join(seg.split())
            print(f"{node.lineno}: {seg[:110]}")


def tunggal():
    """Kata tunggal berhuruf kapital di dalam fungsi yang belum terpilih (mungkin label antarmuka)."""
    for b in BERKAS:
        path, sumber, terpilih, _ = pindai(b)
        pohon = ast.parse(sumber)
        dipilih = {(n.lineno, n.col_offset) for n, _ in terpilih}
        pen = Penelusur()
        pen.visit(pohon)
        doc = docstring_ids(pohon)
        print(f"\n===== {b} =====")
        for node, rantai in pen.hasil:
            if (node.lineno, node.col_offset) in dipilih or id(node) in doc or not isinstance(node, ast.Constant):
                continue
            if not any(isinstance(a, (ast.FunctionDef, ast.Lambda)) for a in rantai):
                continue
            s = node.value
            if re.fullmatch(r"[A-Z][A-Za-z\-/ ]{2,30}", s) and kode_biasa(s):
                print(f"{node.lineno}: {s!r}")


def terapkan():
    total = 0
    for b in BERKAS:
        path, sumber, terpilih, _ = pindai(b)
        baris = sumber.split("\n")
        # ganti dari belakang supaya posisi tidak bergeser
        kerja = []
        for node, _ in terpilih:
            kerja.append(node)
        kerja.sort(key=lambda n: (n.lineno, n.col_offset), reverse=True)
        awal_baris = [0]
        for l in baris:
            awal_baris.append(awal_baris[-1] + len(l.encode("utf-8")) + 1)
        data = sumber.encode("utf-8")
        for node in kerja:
            a = awal_baris[node.lineno - 1] + node.col_offset
            z = awal_baris[node.end_lineno - 1] + node.end_col_offset
            asli = data[a:z].decode("utf-8")
            if isinstance(node, ast.Constant):
                baru = f"tr({asli})"
            else:
                msgid, args = msgid_dan_arg(node, sumber)
                lit = json.dumps(msgid, ensure_ascii=False)
                baru = f"tr({lit})" + (f".format({', '.join(args)})" if args else "")
            data = data[:a] + baru.encode("utf-8") + data[z:]
            total += 1
        with open(path, "wb") as f:
            f.write(data)
    print("dibungkus:", total)


def kode_murni(s):
    """True untuk string yang jelas kode (kosong, token huruf kecil tanpa spasi, nama gaya ttk, ukuran jendela)."""
    return (s == "" or s.startswith(".") or re.fullmatch(r"[a-z_][a-z_0-9]*", s) is not None
            or re.fullmatch(r"[A-Za-z]+\.T?[A-Za-z]+", s) is not None or re.fullmatch(r"\d+x\d+", s) is not None)


def bersihkan():
    """Buka kembali tr("kode") untuk string yang ternyata kode (nama ikon, tag, gaya, dsb.)."""
    total = 0
    for b in BERKAS:
        path = os.path.join(DASAR, b)
        sumber = open(path, encoding="utf-8").read()
        pohon = ast.parse(sumber)
        awal_baris = [0]
        for l in sumber.split("\n"):
            awal_baris.append(awal_baris[-1] + len(l.encode("utf-8")) + 1)
        kerja = []
        for n in ast.walk(pohon):
            if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "tr" and len(n.args) == 1
                    and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str)
                    and kode_murni(n.args[0].value)):
                kerja.append(n)
        data = sumber.encode("utf-8")
        for n in sorted(kerja, key=lambda x: (x.lineno, x.col_offset), reverse=True):
            a = awal_baris[n.lineno - 1] + n.col_offset
            z = awal_baris[n.end_lineno - 1] + n.end_col_offset
            ia, iz = n.args[0], n.args[0]
            ai = awal_baris[ia.lineno - 1] + ia.col_offset
            zi = awal_baris[ia.end_lineno - 1] + ia.end_col_offset
            data = data[:a] + data[ai:zi] + data[z:]
            total += 1
        with open(path, "wb") as f:
            f.write(data)
    print("dibuka kembali:", total)


def katalog():
    hasil = {}
    for b in BERKAS:
        path = os.path.join(DASAR, b)
        sumber = open(path, encoding="utf-8").read()
        pohon = ast.parse(sumber)
        for n in ast.walk(pohon):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "tr" and n.args:
                a = n.args[0]
                if isinstance(a, ast.Constant) and isinstance(a.value, str):
                    hasil[a.value] = ""
    print(json.dumps(hasil, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    perintah = sys.argv[1] if len(sys.argv) > 1 else "daftar"
    {"daftar": daftar, "terapkan": terapkan, "katalog": katalog, "tunggal": tunggal, "bersihkan": bersihkan}[perintah]()
