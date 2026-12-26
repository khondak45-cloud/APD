#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Alkha
"""Membuat logo APD: apd.svg, apd-<ukuran>.png, apd.ico  (jalankan: python3 buat_ikon.py)

Konsep: papan mikrokontroler (chip) dengan sayap di tengahnya ("Awing").
Latar gradasi biru ke hijau muda, sama dengan pilihan warna aplikasi.
"""
import math
import os

import numpy as np
from PIL import Image

KELUAR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
UKURAN = 1024
BIRU = np.array([0x2F, 0x80, 0xED], float)
HIJAU = np.array([0x3C, 0xC8, 0x82], float)

# --- bentuk (koordinat 0..1) ---
CHIP = dict(c=(0.5, 0.5), h=0.215, r=0.06)
PIN_POS = [-0.125, -0.042, 0.042, 0.125]
PIN_PANJANG = 0.075
PIN_TEBAL = 0.017  # jari-jari kapsul
# sayap: tiga bulu miring, (x_awal, y_awal, x_ujung, y_ujung)
BULU = [(0.385, 0.62, 0.475, 0.385),
        (0.470, 0.62, 0.560, 0.42),
        (0.555, 0.62, 0.635, 0.46)]
BULU_TEBAL = 0.034


def sdf_kotak_bulat(x, y, cx, cy, h, r):
    qx, qy = np.abs(x - cx) - (h - r), np.abs(y - cy) - (h - r)
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r


def sdf_kapsul(x, y, ax, ay, bx, by, r):
    px, py, bax, bay = x - ax, y - ay, bx - ax, by - ay
    t = np.clip((px * bax + py * bay) / (bax * bax + bay * bay), 0, 1)
    return np.hypot(px - bax * t, py - bay * t) - r


def tutupan(d, n):
    """Jarak bertanda (satuan 0..1) -> cakupan piksel 0..1 (anti-alias)."""
    return np.clip(0.5 - d * n, 0, 1)


def gradasi(x, y):
    t = np.clip((x + y) / 2, 0, 1)[..., None]
    return BIRU * (1 - t) + HIJAU * t


def gambar(n=UKURAN):
    ys, xs = np.mgrid[0:n, 0:n]
    x, y = (xs + 0.5) / n, (ys + 0.5) / n
    kanvas = np.zeros((n, n, 4), float)

    def tempel(warna, cakupan):
        a = cakupan[..., None]
        rgb = np.asarray(warna, float)
        kanvas[..., :3] = rgb * a + kanvas[..., :3] * (1 - a)
        kanvas[..., 3:] = a + kanvas[..., 3:] * (1 - a)

    # latar membulat dengan gradasi dan kilau halus di atas
    d_latar = sdf_kotak_bulat(x, y, 0.5, 0.5, 0.47, 0.2)
    latar = gradasi(x, y)
    kilau = np.clip(1 - y / 0.55, 0, 1)[..., None] * 0.13
    latar = latar * (1 - kilau) + 255 * kilau
    tempel(latar, tutupan(d_latar, n))
    masuk_latar = tutupan(d_latar, n)

    # bayangan chip
    d_chip = sdf_kotak_bulat(x, y, CHIP["c"][0], CHIP["c"][1] + 0.018, CHIP["h"], CHIP["r"])
    bayang = np.clip(0.5 - d_chip * n / (0.03 * n) * 0.5 * 1.0, 0, 1) * 0.30
    bayang = np.clip(1 - np.maximum(d_chip, 0) / 0.035, 0, 1) ** 2 * 0.30 * masuk_latar
    kanvas[..., :3] = kanvas[..., :3] * (1 - bayang[..., None])

    putih = (255, 255, 255)
    cx, cy, h = CHIP["c"][0], CHIP["c"][1], CHIP["h"]
    # kaki chip
    for off in PIN_POS:
        for (ax, ay, bx, by) in (
                (cx - h - PIN_PANJANG, cy + off, cx - h + 0.02, cy + off),
                (cx + h - 0.02, cy + off, cx + h + PIN_PANJANG, cy + off),
                (cx + off, cy - h - PIN_PANJANG, cx + off, cy - h + 0.02),
                (cx + off, cy + h - 0.02, cx + off, cy + h + PIN_PANJANG)):
            tempel(putih, tutupan(sdf_kapsul(x, y, ax, ay, bx, by, PIN_TEBAL), n))
    # badan chip
    tempel(putih, tutupan(sdf_kotak_bulat(x, y, cx, cy, h, CHIP["r"]), n))

    # sayap: warna gradasi latar supaya tampak "berlubang"
    sayap = np.zeros((n, n))
    for (ax, ay, bx, by) in BULU:
        sayap = np.maximum(sayap, tutupan(sdf_kapsul(x, y, ax, ay, bx, by, BULU_TEBAL / 2 * 2), n))
    tempel(gradasi(x, y), sayap)
    return np.clip(kanvas, 0, 255)


def ke_gambar(arr):
    rgba = arr.copy()
    a = rgba[..., 3:]
    rgba[..., :3] = np.where(a > 0, rgba[..., :3] / np.maximum(a, 1e-6) if False else rgba[..., :3], 0)
    rgba[..., 3] = a[..., 0] * 255
    return Image.fromarray(rgba.astype(np.uint8), "RGBA")


def tulis_svg(path):
    pin = []
    cx, cy, h = CHIP["c"][0] * 1024, CHIP["c"][1] * 1024, CHIP["h"] * 1024
    for off in PIN_POS:
        o = off * 1024
        pjg = PIN_PANJANG * 1024
        for (ax, ay, bx, by) in ((cx - h - pjg, cy + o, cx - h + 20, cy + o),
                                 (cx + h - 20, cy + o, cx + h + pjg, cy + o),
                                 (cx + o, cy - h - pjg, cx + o, cy - h + 20),
                                 (cx + o, cy + h - 20, cx + o, cy + h + pjg)):
            pin.append(f'<line x1="{ax:.1f}" y1="{ay:.1f}" x2="{bx:.1f}" y2="{by:.1f}"/>')
    bulu = [f'<line x1="{a * 1024:.1f}" y1="{b * 1024:.1f}" x2="{c * 1024:.1f}" y2="{d * 1024:.1f}"/>'
            for a, b, c, d in BULU]
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024" width="512" height="512">
  <title>APD - Awing Personal Developer</title>
  <defs>
    <linearGradient id="g" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="1024" y2="1024">
      <stop offset="0" stop-color="#2f80ed"/>
      <stop offset="1" stop-color="#3cc882"/>
    </linearGradient>
    <linearGradient id="kilau" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#fff" stop-opacity="0.13"/>
      <stop offset="0.55" stop-color="#fff" stop-opacity="0"/>
    </linearGradient>
    <filter id="bayang" x="-20%" y="-20%" width="140%" height="140%">
      <feDropShadow dx="0" dy="18" stdDeviation="16" flood-color="#000" flood-opacity="0.30"/>
    </filter>
  </defs>
  <rect x="{0.03 * 1024:.1f}" y="{0.03 * 1024:.1f}" width="{0.94 * 1024:.1f}" height="{0.94 * 1024:.1f}" rx="{0.2 * 1024:.1f}" fill="url(#g)"/>
  <rect x="{0.03 * 1024:.1f}" y="{0.03 * 1024:.1f}" width="{0.94 * 1024:.1f}" height="{0.94 * 1024:.1f}" rx="{0.2 * 1024:.1f}" fill="url(#kilau)"/>
  <g filter="url(#bayang)">
    <g stroke="#fff" stroke-width="{PIN_TEBAL * 2 * 1024:.1f}" stroke-linecap="round">
      {chr(10).join("      " + p for p in pin).strip()}
    </g>
    <rect x="{cx - h:.1f}" y="{cy - h:.1f}" width="{2 * h:.1f}" height="{2 * h:.1f}" rx="{CHIP["r"] * 1024:.1f}" fill="#fff"/>
  </g>
  <g stroke="url(#g)" stroke-width="{BULU_TEBAL * 2 * 1024:.1f}" stroke-linecap="round">
    {chr(10).join("    " + b for b in bulu).strip()}
  </g>
</svg>
'''
    with open(path, "w", encoding="utf-8") as f:
        f.write(svg)


def main():
    os.makedirs(KELUAR, exist_ok=True)
    # normalisasi: kanvas dirender pra-kali alpha -> ubah ke RGBA lurus
    arr = gambar(UKURAN)
    a = arr[..., 3:]
    rgb = np.where(a > 1e-6, arr[..., :3] / np.maximum(a, 1e-6), 0)
    rgba = np.concatenate([np.clip(rgb, 0, 255), a * 255], axis=-1)
    induk = Image.fromarray(rgba.astype(np.uint8), "RGBA")
    for s in (16, 24, 32, 48, 64, 128, 256, 512):
        induk.resize((s, s), Image.LANCZOS).save(os.path.join(KELUAR, f"apd-{s}.png"))
    induk.resize((256, 256), Image.LANCZOS).save(
        os.path.join(KELUAR, "apd.ico"), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    tulis_svg(os.path.join(KELUAR, "apd.svg"))
    print("selesai ->", KELUAR)


if __name__ == "__main__":
    main()
