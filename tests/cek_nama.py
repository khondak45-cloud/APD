"""Pemeriksa kasar nama yang belum didefinisikan (pengganti pyflakes). Pemakaian: python3 cek_nama.py file.py"""
import ast
import builtins
import sys


def nama_terikat(node):
    """Nama yang diikat langsung di dalam 'node' (tanpa masuk ke fungsi/kelas bersarang)."""
    hasil = set()

    def telusur(n):
        for anak in ast.iter_child_nodes(n):
            if isinstance(anak, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                hasil.add(anak.name)
                continue
            if isinstance(anak, ast.Lambda):
                continue
            if isinstance(anak, ast.Name) and isinstance(anak.ctx, (ast.Store, ast.Del)):
                hasil.add(anak.id)
            elif isinstance(anak, (ast.Import, ast.ImportFrom)):
                for a in anak.names:
                    hasil.add((a.asname or a.name).split(".")[0])
            elif isinstance(anak, ast.ExceptHandler) and anak.name:
                hasil.add(anak.name)
            elif isinstance(anak, (ast.Global, ast.Nonlocal)):
                hasil.update(anak.names)
            elif isinstance(anak, ast.comprehension):
                pass
            telusur(anak)
    telusur(node)
    return hasil


def argumen(fn):
    a = fn.args
    semua = a.posonlyargs + a.args + a.kwonlyargs + ([a.vararg] if a.vararg else []) + ([a.kwarg] if a.kwarg else [])
    return {x.arg for x in semua}


def periksa(path):
    pohon = ast.parse(open(path, encoding="utf-8").read())
    modul = nama_terikat(pohon) | set(dir(builtins)) | {"__file__", "__name__"}
    masalah = []

    def kunjungi(node, lingkup):
        for anak in ast.iter_child_nodes(node):
            if isinstance(anak, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                baru = set(lingkup) | argumen(anak)
                if not isinstance(anak, ast.Lambda):
                    baru |= nama_terikat(anak)
                kunjungi(anak, baru)
            elif isinstance(anak, ast.ClassDef):
                kunjungi(anak, set(lingkup) | nama_terikat(anak))
            elif isinstance(anak, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
                baru = set(lingkup)
                for g in anak.generators:
                    for n in ast.walk(g.target):
                        if isinstance(n, ast.Name):
                            baru.add(n.id)
                kunjungi(anak, baru)
            else:
                if isinstance(anak, ast.Name) and isinstance(anak.ctx, ast.Load) and anak.id not in lingkup:
                    masalah.append((anak.lineno, anak.id))
                kunjungi(anak, lingkup)
    kunjungi(pohon, modul)
    return masalah


if __name__ == "__main__":
    total = 0
    for f in sys.argv[1:]:
        for baris, nama in periksa(f):
            print(f"{f}:{baris}: nama tidak dikenal '{nama}'")
            total += 1
    print("selesai:", total, "masalah")
