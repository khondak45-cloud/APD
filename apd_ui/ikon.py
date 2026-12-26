# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Alkha
"""Ikon yang digambar dengan Canvas."""
import math


# =========================================================================
# IKON (digambar dengan Canvas supaya tidak bergantung pada font)
# =========================================================================
IKON = {}


def ikon(nama):
    def deko(f):
        IKON[nama] = f
        return f
    return deko


def _g(c, k, *p, w=2):
    c.create_line(*p, fill=k, width=w, capstyle="round", joinstyle="round")


def _o(c, k, *p, w=2, isi=""):
    c.create_polygon(*p, outline=k, fill=isi, width=w, joinstyle="round")


@ikon("baru")
def _ik_baru(c, k):
    _o(c, k, 6, 3, 14, 3, 19, 8, 19, 21, 6, 21)
    _g(c, k, 14, 3, 14, 8, 19, 8)
    _g(c, k, 12.5, 12, 12.5, 18)
    _g(c, k, 9.5, 15, 15.5, 15)


@ikon("sketch_baru")
def _ik_sketch_baru(c, k):
    _o(c, k, 3, 7, 9, 7, 11, 9, 21, 9, 21, 19, 3, 19)
    _g(c, k, 12, 11.5, 12, 17)
    _g(c, k, 9.2, 14.2, 14.8, 14.2)


@ikon("idf")
def _ik_idf(c, k):
    _o(c, k, 12, 3, 20, 7.5, 20, 16.5, 12, 21, 4, 16.5, 4, 7.5)
    c.create_oval(9.5, 9.5, 14.5, 14.5, fill=k, outline=k)


@ikon("buka")
def _ik_buka(c, k):
    _o(c, k, 3, 7, 9, 7, 11, 9, 21, 9, 21, 19, 3, 19)


@ikon("simpan")
def _ik_simpan(c, k):
    c.create_rectangle(4, 4, 20, 20, outline=k, width=2)
    c.create_rectangle(8, 4, 16, 9, outline=k, width=2)
    c.create_rectangle(7, 14, 17, 20, outline=k, width=2)


@ikon("compile")
def _ik_compile(c, k):
    _g(c, k, 4, 12, 10, 18, 20, 6, w=3)


@ikon("upload")
def _ik_upload(c, k):
    _g(c, k, 3, 12, 17, 12, w=3)
    _o(c, k, 13, 6, 21, 12, 13, 18, isi=k)


@ikon("jalankan")
def _ik_jalankan(c, k):
    _o(c, k, 7, 4, 20, 12, 7, 20, isi=k)


@ikon("monitor")
def _ik_monitor(c, k):
    c.create_rectangle(3, 4, 21, 18, outline=k, width=2)
    _g(c, k, 8, 21, 16, 21)
    _g(c, k, 7, 8, 11, 11, 7, 14)
    _g(c, k, 13, 14, 17, 14)


@ikon("stop")
def _ik_stop(c, k):
    _o(c, k, 6, 6, 18, 6, 18, 18, 6, 18, isi=k)


@ikon("board")
def _ik_board(c, k):
    c.create_rectangle(7, 7, 17, 17, outline=k, width=2)
    for i in (9, 12, 15):
        _g(c, k, 3, i, 7, i)
        _g(c, k, 17, i, 21, i)
        _g(c, k, i, 3, i, 7)
        _g(c, k, i, 17, i, 21)


@ikon("library")
def _ik_library(c, k):
    c.create_rectangle(4, 4, 8, 20, outline=k, width=2)
    c.create_rectangle(10, 4, 14, 20, outline=k, width=2)
    _o(c, k, 15, 5, 19, 4, 22, 19, 18, 20)


@ikon("core")
def _ik_core(c, k):
    c.create_oval(7, 7, 17, 17, outline=k, width=2)
    for a in range(8):
        r = a * math.pi / 4
        _g(c, k, 12 + 7 * math.cos(r), 12 + 7 * math.sin(r),
           12 + 10 * math.cos(r), 12 + 10 * math.sin(r), w=3)


@ikon("berkas")
def _ik_berkas(c, k):
    _o(c, k, 6, 3, 14, 3, 19, 8, 19, 21, 6, 21)
    _g(c, k, 14, 3, 14, 8, 19, 8)
    _g(c, k, 9, 13, 16, 13)
    _g(c, k, 9, 17, 16, 17)


@ikon("tema")
def _ik_tema(c, k):
    c.create_oval(4, 4, 20, 20, outline=k, width=2)
    c.create_arc(4, 4, 20, 20, start=90, extent=180, fill=k, outline=k)


@ikon("setelan")
def _ik_setelan(c, k):
    for y in (7, 12, 17):
        _g(c, k, 4, y, 20, y)
    c.create_oval(7, 4, 12, 10, fill=k, outline=k)
    c.create_oval(13, 9, 18, 15, fill=k, outline=k)
    c.create_oval(6, 14, 11, 20, fill=k, outline=k)


@ikon("refresh")
def _ik_refresh(c, k):
    c.create_arc(5, 5, 19, 19, start=40, extent=290, style="arc", outline=k, width=2)
    _o(c, k, 20, 3, 20, 11, 12, 10, isi=k)


@ikon("cari")
def _ik_cari(c, k):
    c.create_oval(4, 4, 16, 16, outline=k, width=2)
    _g(c, k, 14, 14, 20, 20, w=3)


def _bintang(c, k, isi):
    pts = []
    for i in range(10):
        r = 9 if i % 2 == 0 else 4
        a = -math.pi / 2 + i * math.pi / 5
        pts += [12 + r * math.cos(a), 12 + r * math.sin(a)]
    _o(c, k, *pts, isi=isi)


@ikon("bintang")
def _ik_bintang(c, k):
    _bintang(c, k, "")


@ikon("bintang_isi")
def _ik_bintang_isi(c, k):
    _bintang(c, k, k)


@ikon("kirim")
def _ik_kirim(c, k):
    _o(c, k, 3, 11, 21, 3, 15, 21, 11, 14, isi=k)


@ikon("hapus")
def _ik_hapus(c, k):
    _g(c, k, 5, 7, 19, 7)
    _o(c, k, 7, 7, 17, 7, 17, 20, 7, 20)
    _g(c, k, 10, 10, 10, 17)
    _g(c, k, 14, 10, 14, 17)
    _g(c, k, 10, 4, 14, 4)
