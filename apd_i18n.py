# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Alkha
"""apd_i18n.py - Terjemahan antarmuka (multi bahasa), tanpa Tkinter.

Bahasa sumber kode adalah Indonesia: tr("teks Indonesia") mengembalikan teks itu sendiri, atau
terjemahannya kalau bahasa aktif punya katalog di folder locale/<kode>.json (kunci = teks Indonesia).
Teks dengan nilai disisipkan memakai {0}, {1}, ...:   tr("Dibuka: {0}").format(path)

Menambah bahasa: salin locale/en.json menjadi locale/<kode>.json lalu terjemahkan nilainya.
Bahasa baru otomatis muncul di Pengaturan. Cek kelengkapan: python3 tests/cek_terjemahan.py
"""
import json
import os

BAHASA_SUMBER = "id"
NAMA_BAHASA = {"id": "Bahasa Indonesia", "en": "English"}  # nama tampilan; bahasa lain memakai kodenya

_DASAR = os.path.dirname(os.path.abspath(__file__))
_KANDIDAT_FOLDER = [os.path.join(_DASAR, "locale"), "/usr/share/apd/locale"]

_katalog = {}
_kode = BAHASA_SUMBER
_hilang = set()  # teks yang belum ada terjemahannya (untuk debug: APD_I18N_DEBUG=1)


def folder_locale():
    for d in _KANDIDAT_FOLDER:
        if os.path.isdir(d):
            return d
    return _KANDIDAT_FOLDER[0]


def tersedia():
    """Kode bahasa yang bisa dipilih: sumber + semua locale/*.json."""
    kode = [BAHASA_SUMBER]
    try:
        for f in sorted(os.listdir(folder_locale())):
            if f.endswith(".json") and f[:-5] not in kode:
                kode.append(f[:-5])
    except OSError:
        pass
    return kode


def nama_bahasa(kode):
    return NAMA_BAHASA.get(kode, kode)


def bahasa_sistem(env=None):
    """Tebak bahasa dari variabel lingkungan (LC_ALL, LC_MESSAGES, LANGUAGE, LANG). Bahasa yang tidak
    punya katalog jatuh ke Inggris, bahasa antarmuka yang paling umum dimengerti."""
    env = os.environ if env is None else env
    for k in ("LC_ALL", "LC_MESSAGES", "LANGUAGE", "LANG"):
        nilai = (env.get(k) or "").strip()
        if not nilai or nilai in ("C", "POSIX"):
            continue
        for bagian in nilai.split(":"):
            kode = bagian.split(".")[0].split("_")[0].split("@")[0].lower()
            if kode == "in":  # kode lama untuk Indonesia
                kode = "id"
            if kode in tersedia():
                return kode
            if kode:
                return "en"
    return "en"


def atur(pilihan="auto"):
    """Pilih bahasa: 'auto' (ikuti sistem) atau kode seperti 'id', 'en'. Mengembalikan kode yang dipakai."""
    global _kode, _katalog
    kode = bahasa_sistem() if pilihan in ("auto", "", None) else pilihan
    if kode not in tersedia():
        kode = "en" if "en" in tersedia() else BAHASA_SUMBER
    _katalog = {}
    if kode != BAHASA_SUMBER:
        try:
            with open(os.path.join(folder_locale(), kode + ".json"), encoding="utf-8") as f:
                data = json.load(f)
            _katalog = {k: v for k, v in data.items() if isinstance(k, str) and isinstance(v, str) and v}
        except (OSError, json.JSONDecodeError):
            kode = BAHASA_SUMBER
    _kode = kode
    _hilang.clear()
    return _kode


def kode_aktif():
    return _kode


def tr(teks):
    """Terjemahan 'teks' (Indonesia) ke bahasa aktif; kalau belum ada, kembalikan teks aslinya."""
    if _kode == BAHASA_SUMBER:
        return teks
    hasil = _katalog.get(teks)
    if hasil is None:
        if os.environ.get("APD_I18N_DEBUG"):
            _hilang.add(teks)
        return teks
    return hasil


def yang_hilang():
    return sorted(_hilang)


atur(os.environ.get("APD_LANG", "auto"))
