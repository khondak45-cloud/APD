# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Alkha
"""Komponen kecil: tooltip dan tombol berikon."""
import tkinter as tk

from .ikon import IKON


# =========================================================================
# KOMPONEN KECIL: tooltip dan tombol berikon
# =========================================================================
class Tip:
    """Tulisan kecil yang muncul saat kursor diam di atas tombol."""

    def __init__(self, widget, teks):
        self.widget, self.teks, self.jendela, self.job = widget, teks, None, None
        if teks:
            widget.bind("<Enter>", self.jadwal, add="+")
            widget.bind("<Leave>", self.tutup, add="+")
            widget.bind("<ButtonPress>", self.tutup, add="+")

    def jadwal(self, _e=None):
        self.tutup()
        self.job = self.widget.after(550, self.tampil)

    def tampil(self):
        if self.jendela:
            return
        x = self.widget.winfo_rootx() + 12
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self.jendela = tk.Toplevel(self.widget)
        self.jendela.overrideredirect(True)
        self.jendela.geometry(f"+{x}+{y}")
        tk.Label(self.jendela, text=self.teks, bg="#2b3340", fg="#ffffff",
                 padx=8, pady=3, font=("Sans", 9)).pack()

    def tutup(self, _e=None):
        if self.job:
            self.widget.after_cancel(self.job)
            self.job = None
        if self.jendela:
            self.jendela.destroy()
            self.jendela = None


class Tombol(tk.Frame):
    """Tombol datar berikon dengan efek hover. peran: 'bar' (toolbar) atau 'sisi' (sidebar)."""

    def __init__(self, master, app, nama_ikon, teks, perintah, tip="", peran="bar", vertikal=False):
        super().__init__(master, cursor="hand2")
        self.app, self.nama_ikon, self.perintah, self.peran = app, nama_ikon, perintah, peran
        self.aktif = False
        self.mati = False
        self.canvas = tk.Canvas(self, width=24, height=24, highlightthickness=0, bd=0)
        self.label = tk.Label(self, text=teks, font=("Sans", 9))
        if vertikal:
            self.canvas.pack(pady=(8, 0))
            self.label.pack(pady=(0, 8), padx=4)
        else:
            self.canvas.pack(side="left", padx=(8, 4 if teks else 8), pady=6)
            if teks:
                self.label.pack(side="left", padx=(0, 10))
        for w in (self, self.canvas, self.label):
            w.bind("<Enter>", self.masuk)
            w.bind("<Leave>", self.keluar)
            w.bind("<Button-1>", self.klik)
            Tip(w, tip)
        app.daftar_tombol.append(self)
        self.warnai()

    def warnai(self):
        t = self.app.t
        if self.peran == "bar":
            self.bg, self.hov, self.fg = t["bar"], t["hover"], t["bar_fg"]
        else:
            self.bg = t["lembut"] if self.aktif else t["panel"]
            self.hov = t["lembut"]
            self.fg = t["aksen"] if self.aktif else t["redup"]
        if self.mati:
            self.fg = t["redup"] if self.peran == "sisi" else t["pilih"]
        self.canvas.delete("all")
        IKON[self.nama_ikon](self.canvas, self.fg)
        self._latar(self.bg)

    def _latar(self, warna):
        self.configure(bg=warna)
        self.canvas.configure(bg=warna)
        self.label.configure(bg=warna, fg=self.fg)

    def ganti_ikon(self, nama):
        self.nama_ikon = nama
        self.warnai()

    def ganti_teks(self, teks):
        self.label.configure(text=teks)
        if not self.label.winfo_manager():
            self.label.pack(side="left", padx=(0, 10))

    def atur_mati(self, mati):
        self.mati = mati
        self.configure(cursor="arrow" if mati else "hand2")
        self.warnai()

    def masuk(self, _e=None):
        if not self.mati:
            self._latar(self.hov)

    def keluar(self, e):
        w = self.winfo_containing(e.x_root, e.y_root)
        if w in (self, self.canvas, self.label):
            return
        self._latar(self.bg)

    def klik(self, _e=None):
        if not self.mati and self.perintah:
            self.perintah()
