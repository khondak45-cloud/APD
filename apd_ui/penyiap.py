# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Alkha
"""Jendela penyiap (pemasangan otomatis)."""
import threading
import tkinter as tk
from tkinter import ttk
import apd_engine as E
import apd_setup as SU
from apd_i18n import tr


# =========================================================================
# APLIKASI UTAMA
# =========================================================================
class Penyiap(tk.Toplevel):
    """Penyiap awal: muncul SEKALI saat APD pertama dipakai. Pengguna hanya menyetujui; setelah selesai
    atau dilewati, penanda disimpan di config dan jendela ini tidak muncul lagi."""

    def __init__(self, app, sistem, langkah, manual=False):
        super().__init__(app)
        self.app, self.s, self.langkah, self.manual = app, sistem, langkah, manual
        self.berjalan = False
        t = app.t
        self.title(tr("Penyiap APD"))
        self.transient(app)
        self.configure(bg=t["bg"])
        self.geometry(f"620x640+{app.winfo_rootx() + 120}+{app.winfo_rooty() + 20}")
        self.protocol("WM_DELETE_WINDOW", self._tutup_x)

        # ---------- halaman 1: persetujuan ----------
        self.hal1 = ttk.Frame(self, padding=20)
        self.hal1.pack(fill="both", expand=True)
        tombol = ttk.Frame(self.hal1)
        tombol.pack(side="bottom", fill="x", pady=(16, 0))  # dipasang dulu agar tidak pernah terpotong
        ttk.Button(tombol, text=tr("Setujui dan pasang"), command=self.mulai).pack(side="right")
        ttk.Button(tombol, text=tr("Lewati"), style="Lembut.TButton", command=self.lewati).pack(side="right", padx=8)
        ttk.Label(tombol, text=tr("Lewati = tidak ditanya lagi. Bisa dijalankan manual di Pengaturan."),
                  style="Redup.TLabel", wraplength=300, justify="left").pack(side="left")
        ttk.Label(self.hal1, text=tr("Selamat datang di APD"), style="Judul.TLabel").pack(anchor="w")
        ttk.Label(self.hal1, text=tr("APD akan menyiapkan hal-hal di bawah ini. Cukup disetujui, sisanya otomatis "
                                  "dan hanya dilakukan sekali."), wraplength=560, justify="left").pack(anchor="w", pady=(6, 10))
        ttk.Label(self.hal1, text=tr("Sistem terdeteksi:"), style="Tebal.TLabel").pack(anchor="w")
        ttk.Label(self.hal1, text=SU.ringkas_sistem(sistem), style="Redup.TLabel", wraplength=560,
                  justify="left").pack(anchor="w", pady=(0, 12))
        self.var_pilih = {}
        for l in langkah:
            v = tk.BooleanVar(value=l.get("bawaan", True))
            self.var_pilih[l["id"]] = v
            kotak = ttk.Frame(self.hal1)
            kotak.pack(fill="x", pady=4)
            cb = ttk.Checkbutton(kotak, text=l["judul"] + (tr("  (wajib)") if l["wajib"] else ""), variable=v)
            cb.pack(anchor="w")
            if l["wajib"]:
                cb.state(["disabled"])
            ttk.Label(kotak, text=l["ket"], style="Redup.TLabel", wraplength=540, justify="left").pack(
                anchor="w", padx=(24, 0))
        ttk.Label(self.hal1, text=tr("Semuanya dipasang di folder Anda sendiri tanpa hak administrator "
                                  "(kecuali izin port serial, yang meminta kata sandi)."),
                  style="Redup.TLabel", wraplength=560, justify="left").pack(anchor="w", pady=(14, 0))

        # ---------- halaman 2: proses ----------
        self.hal2 = ttk.Frame(self, padding=20)
        ttk.Label(self.hal2, text=tr("Menyiapkan APD"), style="Judul.TLabel").pack(anchor="w")
        self.var_status = tk.StringVar(value=tr("Memulai..."))
        ttk.Label(self.hal2, textvariable=self.var_status, wraplength=560, justify="left").pack(anchor="w", pady=(8, 6))
        self.bar = ttk.Progressbar(self.hal2, mode="indeterminate")
        self.bar.pack(fill="x")
        bingkai = ttk.Frame(self.hal2)
        bingkai.pack(fill="both", expand=True, pady=10)
        self.log = tk.Text(bingkai, height=12, wrap="word", bd=0, highlightthickness=0, padx=8, pady=6,
                           bg=t["out_bg"], fg=t["out_fg"], font=("Monospace", 9))
        sb = ttk.Scrollbar(bingkai, command=self.log.yview)
        self.log.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.log.pack(side="left", fill="both", expand=True)
        self.tombol2 = ttk.Frame(self.hal2)
        self.tombol2.pack(fill="x")
        self.btn_selesai = ttk.Button(self.tombol2, text=tr("Selesai"), command=self.destroy, state="disabled")
        self.btn_selesai.pack(side="right")
        self.btn_ulang = ttk.Button(self.tombol2, text=tr("Coba lagi"), style="Lembut.TButton", command=self.mulai)

    # ---------- aksi ----------
    def _tutup_x(self):
        if not self.berjalan:
            self.destroy()  # ditutup tanpa memilih: akan ditanya lagi lain kali

    def lewati(self):
        SU.tandai_selesai(self.app.cfg, self.s, "dilewati")
        self.destroy()

    def _catat(self, teks):
        self.log.insert("end", teks)
        self.log.see("end")

    def mulai(self):
        ids = [i for i, v in self.var_pilih.items() if v.get()]
        self.hal1.pack_forget()
        self.hal2.pack(fill="both", expand=True)
        self.btn_ulang.pack_forget()
        self.btn_selesai.configure(state="disabled")
        self.berjalan = True
        self.bar.start(12)
        di = self.app.di_utama
        nama = {l["id"]: l["judul"] for l in self.langkah}

        def kerja():
            hasil = SU.jalankan_rencana(
                ids, self.app.cfg, self.s,
                log=lambda t: di(lambda: self._catat(t)),
                progres=lambda a, b: di(lambda: self._progres(a, b)),
                mulai_langkah=lambda i: di(lambda: self.var_status.set(nama.get(i, i) + "...")))
            di(lambda: self.selesai(hasil))
        threading.Thread(target=kerja, daemon=True).start()

    def _progres(self, terima, total):
        if total:
            self.var_status.set(tr("Mengunduh... {0}%  ({1} / {2} KB)").format(terima * 100 // total, terima // 1024, total // 1024))

    def selesai(self, hasil):
        self.berjalan = False
        self.bar.stop()
        gagal = [h for h in hasil if not h[1]]
        if not gagal:
            SU.tandai_selesai(self.app.cfg, self.s, "selesai")
            self.var_status.set(tr("✔ Selesai. APD siap dipakai."))
            self._catat(tr("\n✔ Semua langkah berhasil.\n"))
            self.app.refresh_port()
            self.app.idf_path = E.cari_idf(self.app.cfg["idf_path"])
            self.app.panel["idf"].segarkan()
            self.app.panel["board"].reset()
            self.app.perbarui_info()
        else:
            self.var_status.set(tr("Sebagian langkah gagal. Lihat catatan di bawah, lalu coba lagi atau tutup "
                                "(Anda akan ditanya lagi saat APD dibuka berikutnya)."))
            self.btn_ulang.pack(side="right", padx=8)
        self.btn_selesai.configure(state="normal", text=tr("Selesai") if not gagal else tr("Tutup"))
