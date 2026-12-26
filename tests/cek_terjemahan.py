"""Memeriksa kelengkapan dan kebenaran katalog terjemahan: python3 tests/cek_terjemahan.py
 - setiap tr("...") di kode punya entri di locale/<kode>.json
 - tidak ada entri yatim (tidak dipakai kode)
 - placeholder {0}, {1}, ... sama persis, dan terjemahan bisa di-format
 - spasi di awal/akhir dan baris baru di ujung sama dengan teks asli (banyak teks dirangkai dari potongan)
"""
import ast
import json
import os
import re
import sys

DASAR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
_AKAR = DASAR
BERKAS = ["apd_app.py", "apd_engine.py", "apd_setup.py"] + sorted(
    "apd_ui/" + n for n in os.listdir(os.path.join(_AKAR, "apd_ui")) if n.endswith(".py"))


def msgid_kode():
    hasil = set()
    for b in BERKAS:
        pohon = ast.parse(open(os.path.join(DASAR, b), encoding="utf-8").read())
        for n in ast.walk(pohon):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "tr" and n.args:
                if isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str):
                    hasil.add(n.args[0].value)
                else:
                    print(f"PERINGATAN: tr() dengan argumen bukan literal di {b}:{n.lineno}")
    return hasil


def placeholder(s):
    s = s.replace("{{", "").replace("}}", "")
    return sorted(re.findall(r"\{(\d+)[^}]*\}", s))


def periksa(kode, katalog, ids):
    galat = []
    for k in sorted(ids - set(katalog)):
        galat.append(f"[{kode}] belum diterjemahkan: {k[:70]!r}")
    for k in sorted(set(katalog) - ids):
        galat.append(f"[{kode}] entri yatim (tidak dipakai kode): {k[:70]!r}")
    for k, v in katalog.items():
        if k not in ids:
            continue
        if not v.strip():
            galat.append(f"[{kode}] terjemahan kosong: {k[:70]!r}")
            continue
        if placeholder(k) != placeholder(v):
            galat.append(f"[{kode}] placeholder beda: {k[:60]!r} -> {v[:60]!r}")
        elif placeholder(k):  # teks tanpa {n} (mis. templat kode C) tidak di-format, jadi boleh memuat kurung kurawal
            try:
                v.format(*["x"] * 10)
            except (IndexError, KeyError, ValueError) as e:
                galat.append(f"[{kode}] tidak bisa di-format ({e}): {v[:60]!r}")
        if (len(k) - len(k.lstrip(" "))) != (len(v) - len(v.lstrip(" "))):
            galat.append(f"[{kode}] spasi awal beda: {k[:50]!r} -> {v[:50]!r}")
        if (len(k) - len(k.rstrip(" "))) != (len(v) - len(v.rstrip(" "))):
            galat.append(f"[{kode}] spasi akhir beda: {k[:50]!r} -> {v[:50]!r}")
        if k.count("\n") != v.count("\n") and k.endswith("\n") != v.endswith("\n"):
            galat.append(f"[{kode}] baris baru di ujung beda: {k[:50]!r} -> {v[:50]!r}")
        if k.startswith("\n") != v.startswith("\n"):
            galat.append(f"[{kode}] baris baru di awal beda: {k[:50]!r} -> {v[:50]!r}")
    return galat


def utama():
    ids = msgid_kode()
    folder = os.path.join(DASAR, "locale")
    total = []
    kode_ada = []
    for f in sorted(os.listdir(folder)):
        if f.endswith(".json"):
            kode = f[:-5]
            kode_ada.append(kode)
            total += periksa(kode, json.load(open(os.path.join(folder, f), encoding="utf-8")), ids)
    for g in total:
        print(g)
    print(f"selesai: {len(ids)} teks, bahasa: {', '.join(kode_ada) or '-'}, {len(total)} masalah")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(utama())
