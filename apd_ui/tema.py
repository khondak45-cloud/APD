# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Alkha
"""Warna dan tema."""



# =========================================================================
# TEMA WARNA
# =========================================================================
MODE_DASAR = {
    "cerah": dict(
        bg="#f4f7fb", panel="#e8eef6", garis="#d3dce8", teks="#1d2733", redup="#6b7a8c",
        edit_bg="#ffffff", edit_fg="#1d2733", gutter="#f0f3f8", gutter_fg="#9aa7b6",
        baris="#eef5ff", out_bg="#fbfcfe", out_fg="#1d2733",
        galat="#c62828", peringatan="#a15c00", info="#1b7f4b",
        sint=dict(komentar="#6a8a6a", string="#b5532b", angka="#a15c00", kunci="#8a3ea8",
                  tipe="#0d7a8a", konstanta="#c2410c", arduino="#1f6fd0",
                  panggil="#304a66", preproc="#7a6b00")),
    "gelap": dict(
        bg="#1b2028", panel="#232a34", garis="#323b48", teks="#e4e9f0", redup="#8d9bad",
        edit_bg="#1e242d", edit_fg="#e4e9f0", gutter="#1a1f27", gutter_fg="#5f6d7e",
        baris="#262e3a", out_bg="#171b22", out_fg="#d8dee8",
        galat="#ff6b6b", peringatan="#f2c26b", info="#6fe3a6",
        sint=dict(komentar="#6f8f6f", string="#e8a46a", angka="#f2c26b", kunci="#c792ea",
                  tipe="#4fd1c5", konstanta="#ff9e64", arduino="#6cb0ff",
                  panggil="#a8c0dc", preproc="#e5c07b")),
}


AKSEN_WARNA = {
    "biru": {
        "cerah": dict(aksen="#2f80ed", tua="#1f63c4", bar="#2f80ed", hover="#1f63c4",
                      lembut="#d6e6fd", pilih="#b9d4fb"),
        "gelap": dict(aksen="#4d9bff", tua="#2f6fc2", bar="#24527f", hover="#2f6fb0",
                      lembut="#2b3f5a", pilih="#35557f"),
    },
    "hijau": {
        "cerah": dict(aksen="#3cb878", tua="#26935f", bar="#3cb878", hover="#2ea06a",
                      lembut="#d7f3e5", pilih="#b6e6cf"),
        "gelap": dict(aksen="#4fd19a", tua="#2f9c6d", bar="#245f49", hover="#2f8a64",
                      lembut="#28463a", pilih="#2f6650"),
    },
}


# Sedikit rona hijau untuk latar saat aksen hijau
TINT = {
    ("cerah", "hijau"): dict(bg="#f3faf6", panel="#e5f2ea", garis="#cfe3d7", baris="#eefaf3",
                             gutter="#eef6f1", out_bg="#fafdfb"),
    ("gelap", "hijau"): dict(bg="#19201d", panel="#212b26", garis="#2f3b35", baris="#232d28",
                             edit_bg="#1b221f", gutter="#171d1a", out_bg="#151b18"),
}


def buat_tema(cfg):
    mode = cfg.get("mode", "cerah")
    aksen = cfg.get("aksen", "biru")
    if mode not in MODE_DASAR:
        mode = "cerah"
    if aksen not in AKSEN_WARNA:
        aksen = "biru"
    t = dict(MODE_DASAR[mode])
    t.update(AKSEN_WARNA[aksen][mode])
    t.update(TINT.get((mode, aksen), {}))
    t["bar_fg"] = "#ffffff"
    return t
