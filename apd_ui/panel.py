# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Alkha
"""Panel samping dan Serial Monitor."""
import os
import time
import tkinter as tk
from apd_ui.contoh import menu_contoh
from tkinter import messagebox
from tkinter import ttk
import apd_engine as E
from apd_i18n import tr

from .editor import pilih_font
from .konstanta import AKHIRAN, AKHIRAN_LAMA, BAUD, POPULER, label_akhiran


# =========================================================================
# PROSES: membaca keluaran program secara berkala (tidak menunggu baris penuh)
# =========================================================================
# =========================================================================
# PANEL SAMPING
# =========================================================================
class PanelBerkas(ttk.Frame):
    # Jenis file yang ditampilkan dalam daftar "File dalam sketch"
    EKSTENSI = (".ino", ".h", ".hpp", ".cpp", ".c", ".cc", ".s", ".txt", ".md", ".json", ".csv")

    def __init__(self, master, app):
        super().__init__(master, padding=12)
        self.app = app
        ttk.Label(self, text=tr("Berkas"), style="Judul.TLabel").pack(anchor="w")
        self.var_nama = tk.StringVar(value=tr("(belum ada sketch)"))
        self.var_lokasi = tk.StringVar()
        ttk.Label(self, textvariable=self.var_nama, style="Tebal.TLabel").pack(anchor="w", pady=(10, 0))
        ttk.Label(self, textvariable=self.var_lokasi, style="Redup.TLabel", wraplength=290).pack(anchor="w")
        for teks, cmd in ((tr("Sketch baru..."), app.baru), (tr("Buka sketch..."), app.buka),
                          (tr("Contoh program..."), lambda: menu_contoh(app)),
                          (tr("File baru di sketch..."), app.file_baru),
                          (tr("Simpan semua"), app.simpan_file),
                          (tr("Buka folder di file manager"), app.buka_folder)):
            ttk.Button(self, text=teks, command=cmd, style="Lembut.TButton").pack(fill="x", pady=3)

        ttk.Label(self, text=tr("File dalam proyek"), style="Judul.TLabel").pack(anchor="w", pady=(14, 4))
        self.lb_file = self._buat_daftar(height=6)
        self.lb_file.bind("<Double-Button-1>", self.buka_file_sketch)
        self.file_sketch = []

        ttk.Label(self, text=tr("Sketch terbaru"), style="Judul.TLabel").pack(anchor="w", pady=(14, 4))
        self.lb = self._buat_daftar(height=6, isi=True)
        self.lb.bind("<Double-Button-1>", self.buka_terbaru)
        self.daftar = []

    def _buat_daftar(self, height, isi=False):
        bingkai = ttk.Frame(self)
        bingkai.pack(fill="both" if isi else "x", expand=isi)
        lb = tk.Listbox(bingkai, bd=0, highlightthickness=0, activestyle="none",
                        font=("Sans", 10), height=height, exportselection=False)
        sb = ttk.Scrollbar(bingkai, command=lb.yview)
        lb.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        lb.pack(side="left", fill="both", expand=True)
        return lb

    def tema(self, t):
        for lb in (self.lb, self.lb_file):
            lb.configure(bg=t["edit_bg"], fg=t["edit_fg"], selectbackground=t["pilih"],
                         selectforeground=t["edit_fg"])

    def saat_tampil(self):
        self.segarkan()

    def segarkan(self):
        f = self.app.file
        if f and self.app.proyek_idf:
            self.var_nama.set(os.path.basename(self.app.proyek_idf) + tr("  (ESP-IDF)"))
            self.var_lokasi.set(self.app.proyek_idf)
        elif f:
            self.var_nama.set(os.path.basename(f))
            self.var_lokasi.set(os.path.dirname(f))
        else:
            self.var_nama.set(tr("(belum ada proyek)"))
            self.var_lokasi.set("")

        # file di folder proyek (yang utama paling atas). Mode ESP-IDF: folder akar + main/
        self.file_sketch = []
        self.lb_file.delete(0, "end")
        if f and os.path.isdir(os.path.dirname(f)):
            idf = self.app.proyek_idf
            folders = [idf, os.path.join(idf, "main")] if idf else [os.path.dirname(f)]
            dasar = idf or os.path.dirname(f)
            ketemu = []
            for folder in folders:
                try:
                    daftar_nama = os.listdir(folder)
                except OSError:
                    continue
                for n in daftar_nama:
                    full = os.path.join(folder, n)
                    if os.path.isfile(full) and not n.startswith(".") and \
                            (n.lower().endswith(self.EKSTENSI) or n in E.NAMA_FILE_IDF):
                        ketemu.append(full)
            ketemu.sort(key=lambda x: (x != f, x.lower()))
            for full in ketemu:
                self.file_sketch.append(full)
                self.lb_file.insert("end", ("● " if full == f else "   ") + os.path.relpath(full, dasar))

        self.daftar = [p for p in self.app.cfg.get("terbaru", []) if os.path.isfile(p)]
        self.lb.delete(0, "end")
        for p in self.daftar:
            self.lb.insert("end", f"{os.path.basename(p)}   —   {os.path.dirname(os.path.dirname(p))}")

    def buka_file_sketch(self, _e=None):
        sel = self.lb_file.curselection()
        if sel:
            self.app.buka_tab(self.file_sketch[sel[0]])

    def buka_terbaru(self, _e=None):
        sel = self.lb.curselection()
        if sel:
            self.app.buka_path(self.daftar[sel[0]])


class PanelBoard(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=12)
        self.app = app
        self.daftar = None       # daftar semua board
        self.memuat = False
        ttk.Label(self, text=tr("Pilih Board"), style="Judul.TLabel").pack(anchor="w")
        self.var_cari = tk.StringVar()
        self.var_cari.trace_add("write", lambda *a: self.isi())
        ttk.Entry(self, textvariable=self.var_cari).pack(fill="x", pady=(8, 6))
        self.var_info = tk.StringVar(value=tr("Memuat daftar board..."))
        ttk.Label(self, textvariable=self.var_info, style="Redup.TLabel", wraplength=290).pack(anchor="w")

        bingkai = ttk.Frame(self)
        bingkai.pack(fill="both", expand=True, pady=6)
        self.tree = ttk.Treeview(bingkai, show="tree", columns=("fqbn",), displaycolumns=(),
                                 selectmode="browse")
        sb = ttk.Scrollbar(bingkai, command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<Double-Button-1>", self.pilih)
        self.tree.bind("<Return>", self.pilih)

        baris = ttk.Frame(self)
        baris.pack(fill="x")
        ttk.Button(baris, text=tr("Pakai board ini"), command=self.pilih).pack(side="left")
        ttk.Button(baris, text=tr("Favorit"), style="Lembut.TButton", command=self.favorit).pack(side="left", padx=6)
        ttk.Button(self, text=tr("Konfigurasi board..."), style="Lembut.TButton",
                   command=app.dialog_konfigurasi).pack(fill="x", pady=(8, 0))

    def tema(self, t):
        self.tree.tag_configure("grup", background=t["lembut"], foreground=t["aksen"],
                                font=("Sans", 10, "bold"))
        self.tree.tag_configure("subgrup", foreground=t["redup"], font=("Sans", 10, "bold"))

    def saat_tampil(self):
        if self.daftar is None:
            self.muat()

    def reset(self):
        self.daftar = None
        if self.winfo_ismapped():
            self.muat()

    def muat(self):
        if self.memuat:
            return
        self.memuat = True
        self.var_info.set(tr("Memuat daftar board..."))
        self.app.json_bg(self.app.arduino("board", "listall", "--format", "json"), self._selesai_muat)

    def _selesai_muat(self, data, galat):
        self.memuat = False
        if galat or data is None:
            self.var_info.set(tr("Gagal memuat board: ") + (galat or ""))
            return
        hasil = E.parse_board_listall(data)
        self.daftar = hasil
        if not hasil:
            self.var_info.set(tr("Belum ada board. Pasang core dulu di menu Core."))
        else:
            self.var_info.set(tr("{0} board. Ketik untuk mencari (mis. s3, c3, uno).").format(len(hasil)))
        self.isi()
        self.app.perbarui_info()

    @staticmethod
    def _chip(nama):
        n = nama.lower().replace("-", "").replace(" ", "").replace("_", "")
        for c in ("esp32s3", "esp32s2", "esp32c3", "esp32c6", "esp32c2", "esp32h2", "esp32p4"):
            if c in n:
                return c.upper()
        return tr("ESP32 klasik / lainnya")

    def isi(self):
        t = self.tree
        t.delete(*t.get_children())
        if not self.daftar:
            return
        kata = self.var_cari.get().lower().split()
        cocok = [b for b in self.daftar if all(k in (b["nama"] + " " + b["fqbn"]).lower() for k in kata)]
        buka = bool(kata)
        favorit = self.app.cfg.get("favorit", [])
        terpilih_dasar = ":".join(self.app.cfg["fqbn"].split(":")[:3])
        yang_dipilih = None

        def tambah(induk, b, tag="item"):
            nonlocal yang_dipilih
            iid = t.insert(induk, "end", text=b["nama"], values=(b["fqbn"],), tags=(tag,))
            if b["fqbn"] == terpilih_dasar and yang_dipilih is None:
                yang_dipilih = iid
            return iid

        fav = [b for b in cocok if b["fqbn"] in favorit]
        if fav:
            g = t.insert("", "end", text=tr("★  Favorit  ({0})").format(len(fav)), open=True, tags=("grup",))
            for b in fav:
                tambah(g, b)
        pop = [b for b in cocok if b["fqbn"] in POPULER]
        if pop:
            g = t.insert("", "end", text=tr("Populer  ({0})").format(len(pop)), open=True, tags=("grup",))
            for b in pop:
                tambah(g, b)

        per_plat = {}
        for b in cocok:
            per_plat.setdefault((b["plat"], b["pid"]), []).append(b)
        for (nama_plat, pid), anggota in sorted(per_plat.items(), key=lambda x: x[0][0].lower()):
            g = t.insert("", "end", text=tr("{0}  ({1})").format(nama_plat, len(anggota)), open=buka, tags=("grup",))
            if len(anggota) > 60 and not buka:
                sub = {}
                for b in anggota:
                    sub.setdefault(self._chip(b["nama"]), []).append(b)
                for nama_sub, isi_sub in sorted(sub.items()):
                    sg = t.insert(g, "end", text=tr("{0}  ({1})").format(nama_sub, len(isi_sub)), open=False, tags=("subgrup",))
                    for b in isi_sub:
                        tambah(sg, b)
            else:
                for b in anggota:
                    tambah(g, b)

        if yang_dipilih and not buka:
            # buka grup induknya supaya board yang sedang dipakai kelihatan
            induk = t.parent(yang_dipilih)
            while induk:
                t.item(induk, open=True)
                induk = t.parent(induk)
            t.selection_set(yang_dipilih)
            t.see(yang_dipilih)

    def _fqbn_terpilih(self):
        sel = self.tree.selection()
        if not sel:
            return None
        v = self.tree.item(sel[0], "values")
        return v[0] if v else None

    def pilih(self, _e=None):
        fqbn = self._fqbn_terpilih()
        if not fqbn:
            sel = self.tree.selection()
            if sel:  # baris grup: buka/tutup saja
                self.tree.item(sel[0], open=not self.tree.item(sel[0], "open"))
            return "break"
        self.app.atur_board(fqbn)
        return "break"

    def favorit(self):
        fqbn = self._fqbn_terpilih()
        if not fqbn:
            return
        fav = self.app.cfg.setdefault("favorit", [])
        if fqbn in fav:
            fav.remove(fqbn)
        else:
            fav.append(fqbn)
        self.app.simpan_cfg()
        self.isi()


class PanelPaket(ttk.Frame):
    """Manajer Library (jenis='lib') atau Core (jenis='core')."""

    def __init__(self, master, app, jenis):
        super().__init__(master, padding=12)
        self.app, self.jenis = app, jenis
        self.mode = "terpasang"
        self.baris = {}
        self.sudah_muat = False
        judul = tr("Library") if jenis == "lib" else tr("Core (paket board)")
        ttk.Label(self, text=judul, style="Judul.TLabel").pack(anchor="w")

        mode = ttk.Frame(self)
        mode.pack(fill="x", pady=(8, 6))
        self.btn_terpasang = ttk.Button(mode, text=tr("Terpasang"), command=lambda: self.ganti_mode("terpasang"))
        self.btn_cari = ttk.Button(mode, text=tr("Cari & Pasang"), command=lambda: self.ganti_mode("cari"))
        self.btn_terpasang.pack(side="left", expand=True, fill="x", padx=(0, 3))
        self.btn_cari.pack(side="left", expand=True, fill="x", padx=(3, 0))

        self.baris_cari = ttk.Frame(self)
        self.var_cari = tk.StringVar()
        isian = ttk.Entry(self.baris_cari, textvariable=self.var_cari)
        isian.pack(side="left", fill="x", expand=True)
        isian.bind("<Return>", lambda e: self.cari())
        ttk.Button(self.baris_cari, text=tr("Cari"), command=self.cari).pack(side="left", padx=(6, 0))

        self.var_status = tk.StringVar()
        ttk.Label(self, textvariable=self.var_status, style="Redup.TLabel", wraplength=290).pack(anchor="w", pady=(4, 2))

        bingkai = ttk.Frame(self)
        bingkai.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(bingkai, columns=("versi", "info"), show="tree headings", selectmode="browse")
        self.tree.heading("#0", text=tr("Nama"))
        self.tree.heading("versi", text=tr("Versi"))
        self.tree.heading("info", text=tr("Keterangan"))
        self.tree.column("#0", width=140, stretch=True)
        self.tree.column("versi", width=60, stretch=False)
        self.tree.column("info", width=90, stretch=True)
        sb = ttk.Scrollbar(bingkai, command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.tampil_detail)

        self.var_detail = tk.StringVar()
        ttk.Label(self, textvariable=self.var_detail, wraplength=290).pack(anchor="w", pady=6)

        tombol = ttk.Frame(self)
        tombol.pack(fill="x")
        ttk.Button(tombol, text=tr("Pasang"), command=self.pasang).pack(side="left")
        ttk.Button(tombol, text=tr("Hapus"), style="Lembut.TButton", command=self.hapus).pack(side="left", padx=6)
        ttk.Button(tombol, text=tr("Muat ulang"), style="Lembut.TButton", command=self.muat_ulang).pack(side="left")
        if jenis == "core":
            ttk.Button(self, text=tr("Perbarui indeks core"), style="Lembut.TButton",
                       command=self.perbarui_indeks).pack(fill="x", pady=(8, 0))
        self.ganti_mode("terpasang", muat=False)

    def tema(self, _t):
        pass

    def saat_tampil(self):
        if not self.sudah_muat:
            self.muat_ulang()

    # ---------- mode ----------
    def ganti_mode(self, mode, muat=True):
        self.mode = mode
        if mode == "cari":
            self.baris_cari.pack(fill="x", before=self.tree.master, pady=(0, 4))
            self.btn_cari.configure(style="TButton")
            self.btn_terpasang.configure(style="Lembut.TButton")
            self.tampilkan([])
            self.var_status.set(tr("Ketik kata kunci lalu tekan Enter."))
        else:
            self.baris_cari.pack_forget()
            self.btn_terpasang.configure(style="TButton")
            self.btn_cari.configure(style="Lembut.TButton")
            if muat:
                self.muat_ulang()

    def muat_ulang(self):
        if self.mode == "cari":
            self.cari()
            return
        self.sudah_muat = True
        self.var_status.set(tr("Memuat..."))
        cmd = self.app.arduino("lib" if self.jenis == "lib" else "core", "list", "--format", "json")
        self.app.json_bg(cmd, self._hasil_terpasang)

    def cari(self):
        kata = self.var_cari.get().strip()
        if not kata:
            return
        self.var_status.set(tr("Mencari..."))
        cmd = self.app.arduino("lib" if self.jenis == "lib" else "core", "search", kata, "--format", "json")
        self.app.json_bg(cmd, self._hasil_cari)

    # ---------- hasil ----------
    def _hasil_terpasang(self, data, galat):
        if galat:
            self.var_status.set(tr("Gagal: ") + galat)
            return
        daftar = self._parse(data)
        self.tampilkan(daftar)
        self.var_status.set(tr("{0} terpasang.").format(len(daftar)))

    def _hasil_cari(self, data, galat):
        if galat:
            self.var_status.set(tr("Gagal: ") + galat)
            return
        daftar = self._parse(data)
        self.tampilkan(daftar)
        self.var_status.set(tr("{0} hasil.").format(len(daftar)) if daftar else tr("Tidak ada hasil."))

    def _parse(self, data):
        if self.jenis == "lib":
            return E.parse_lib(data)
        return E.parse_core(data, self.mode)

    def tampilkan(self, daftar):
        self.tree.delete(*self.tree.get_children())
        self.baris = {}
        for d in daftar:
            iid = self.tree.insert("", "end", text=d["nama"], values=(d["versi"], d["info"]))
            self.baris[iid] = d
        self.var_detail.set("")

    def tampil_detail(self, _e=None):
        sel = self.tree.selection()
        if sel and sel[0] in self.baris:
            d = self.baris[sel[0]]
            self.var_detail.set(tr("{0} {1}\n{2}").format(d['nama'], d['versi'], d['info']))

    def _nama_terpilih(self):
        sel = self.tree.selection()
        if not sel or sel[0] not in self.baris:
            messagebox.showinfo("APD", tr("Pilih satu item dari daftar dulu."))
            return None
        return self.baris[sel[0]]["nama"]

    # ---------- aksi ----------
    def _setelah(self):
        if self.jenis == "core":
            self.app.panel["board"].reset()
        self.sudah_muat = False
        self.muat_ulang()

    def pasang(self):
        nama = self._nama_terpilih()
        if nama:
            tipe = "lib" if self.jenis == "lib" else "core"
            self.app.jalankan(self.app.arduino(tipe, "install", nama), akhir=self._setelah)

    def hapus(self):
        nama = self._nama_terpilih()
        if nama and messagebox.askyesno("APD", tr("Hapus '{0}'?").format(nama)):
            tipe = "lib" if self.jenis == "lib" else "core"
            self.app.jalankan(self.app.arduino(tipe, "uninstall", nama), akhir=self._setelah)

    def perbarui_indeks(self):
        self.app.jalankan(self.app.arduino("core", "update-index"), akhir=self._setelah)


# =========================================================================
# SERIAL MONITOR
# =========================================================================
class PanelIDF(ttk.Frame):
    """Panel ESP-IDF: lokasi instalasi, proyek, chip target, dan aksi idf.py."""
    BAUD_FLASH = ["115200", "230400", "460800", "921600", "1500000"]

    def __init__(self, master, app):
        super().__init__(master, padding=12)
        self.app = app
        ttk.Label(self, text=tr("ESP-IDF"), style="Judul.TLabel").pack(anchor="w")
        self.var_idf = tk.StringVar()
        ttk.Label(self, textvariable=self.var_idf, wraplength=300, justify="left").pack(anchor="w", pady=(6, 2))
        ttk.Button(self, text=tr("Pilih folder ESP-IDF..."), style="Lembut.TButton",
                   command=app.pilih_folder_idf).pack(fill="x", pady=3)
        ttk.Button(self, text=tr("Pasang ESP-IDF otomatis..."), style="Lembut.TButton",
                   command=app.pasang_idf_ui).pack(fill="x", pady=3)

        ttk.Label(self, text=tr("Proyek"), style="Judul.TLabel").pack(anchor="w", pady=(14, 2))
        self.var_proyek = tk.StringVar()
        ttk.Label(self, textvariable=self.var_proyek, wraplength=300, justify="left").pack(anchor="w")
        ttk.Button(self, text=tr("Buka proyek ESP-IDF..."), style="Lembut.TButton",
                   command=app.buka_proyek_idf).pack(fill="x", pady=3)
        ttk.Button(self, text=tr("Proyek ESP-IDF baru..."), style="Lembut.TButton",
                   command=app.proyek_idf_baru).pack(fill="x", pady=3)

        ttk.Label(self, text=tr("Chip target"), style="Judul.TLabel").pack(anchor="w", pady=(14, 4))
        baris = ttk.Frame(self)
        baris.pack(fill="x")
        self.var_target = tk.StringVar(value=app.cfg.get("idf_target", "esp32"))
        ttk.Combobox(baris, textvariable=self.var_target, values=E.IDF_TARGET, state="readonly",
                     width=12).pack(side="left")
        ttk.Button(baris, text=tr("Set target"), command=lambda: app.idf_set_target(self.var_target.get())).pack(
            side="left", padx=6)

        ttk.Label(self, text=tr("Aksi"), style="Judul.TLabel").pack(anchor="w", pady=(14, 4))
        for teks, cmd in ((tr("Build"), app.compile), (tr("Flash"), app.upload),
                          (tr("Flash + Monitor"), app.compile_upload),
                          (tr("Konfigurasi (menuconfig)"), app.idf_menuconfig),
                          (tr("Ukuran program (size)"), lambda: app.idf_jalankan(["size"])),
                          (tr("Bersihkan build"), app.idf_bersihkan),
                          (tr("Hapus isi flash"), app.idf_hapus_flash)):
            ttk.Button(self, text=teks, command=cmd, style="Lembut.TButton").pack(fill="x", pady=2)

        baris2 = ttk.Frame(self)
        baris2.pack(fill="x", pady=(10, 0))
        ttk.Label(baris2, text=tr("Baud flash:")).pack(side="left")
        self.var_baud = tk.StringVar(value=str(app.cfg.get("idf_baud", 460800)))
        kb = ttk.Combobox(baris2, textvariable=self.var_baud, values=self.BAUD_FLASH, width=9)
        kb.pack(side="left", padx=6)
        kb.bind("<<ComboboxSelected>>", self._simpan_baud)
        kb.bind("<Return>", self._simpan_baud)
        self.segarkan()

    def _simpan_baud(self, _e=None):
        try:
            self.app.cfg["idf_baud"] = max(9600, int(self.var_baud.get()))
        except ValueError:
            self.var_baud.set(str(self.app.cfg["idf_baud"]))
        self.app.simpan_cfg()

    def tema(self, _t):
        pass

    def saat_tampil(self):
        self.segarkan()

    def segarkan(self):
        a = self.app
        if a.idf_path:
            self.var_idf.set(tr("✔ ESP-IDF ditemukan:\n{0}").format(a.idf_path))
        else:
            self.var_idf.set(tr("✘ ESP-IDF belum ditemukan.\nPasang ESP-IDF (lihat docs.espressif.com) lalu pilih "
                             "foldernya di bawah (yang berisi export.sh)."))
        if a.proyek_idf:
            target = E.target_proyek(a.proyek_idf)
            self.var_proyek.set(tr("{0}\n{1}\nTarget: {2}").format(os.path.basename(a.proyek_idf), a.proyek_idf, target or tr('(belum diatur, pilih chip lalu Set target)')))
            if target in E.IDF_TARGET:
                self.var_target.set(target)
        else:
            self.var_proyek.set(tr("Belum ada proyek ESP-IDF yang dibuka."))


class PanelMonitor(ttk.Frame):
    """Serial Monitor dua arah. Mesinnya ada di E.MonitorSerial (pyserial bila ada)."""

    def __init__(self, master, app):
        super().__init__(master, padding=(8, 6))
        self.app = app
        self.mon = None
        self.awal_baris = True

        atas = ttk.Frame(self)
        atas.pack(fill="x")
        ttk.Label(atas, text=tr("Baudrate:")).pack(side="left")
        self.var_baud = tk.StringVar(value=str(app.cfg["baud"]))
        kb = ttk.Combobox(atas, textvariable=self.var_baud, values=BAUD, width=9)
        kb.pack(side="left", padx=(4, 12))
        kb.bind("<<ComboboxSelected>>", self.baud_berubah)
        kb.bind("<Return>", self.baud_berubah)

        ttk.Label(atas, text=tr("Akhiran baris:")).pack(side="left")
        kunci = AKHIRAN_LAMA.get(app.cfg["akhiran"], app.cfg["akhiran"])
        self.kunci_akhiran = kunci if kunci in AKHIRAN else "lf"
        self.var_akhiran = tk.StringVar(value=label_akhiran(self.kunci_akhiran))
        ka = ttk.Combobox(atas, textvariable=self.var_akhiran, values=[label_akhiran(k) for k in AKHIRAN],
                          width=24, state="readonly")
        ka.pack(side="left", padx=(4, 12))
        ka.bind("<<ComboboxSelected>>", lambda e: self._simpan())

        self.var_scroll = tk.BooleanVar(value=app.cfg["autoscroll"])
        self.var_ts = tk.BooleanVar(value=app.cfg["timestamp"])
        ttk.Checkbutton(atas, text=tr("Autoscroll"), variable=self.var_scroll, command=self._simpan).pack(side="left", padx=4)
        ttk.Checkbutton(atas, text=tr("Timestamp"), variable=self.var_ts, command=self._simpan).pack(side="left", padx=4)

        self.var_diagram = tk.BooleanVar(value=False)
        ttk.Checkbutton(atas, text=tr("Diagram batang"), variable=self.var_diagram,
                        command=self.alih_diagram).pack(side="left", padx=4)
        self.sisa_baris, self.data_batang, self.gambar_antre, self.warna = "", [], False, None
        ttk.Button(atas, text=tr("Bersihkan"), style="Lembut.TButton", command=self.bersihkan).pack(side="right")
        self.btn_mulai = ttk.Button(atas, text=tr("Mulai"), command=self.alih)
        self.btn_mulai.pack(side="right", padx=6)

        tengah = ttk.Frame(self)
        tengah.pack(fill="both", expand=True, pady=6)
        self.tengah = tengah
        self.kanvas = tk.Canvas(self, height=150, bd=0, highlightthickness=0)
        self.kanvas.bind("<Configure>", lambda e: self.gambar_batang())
        self.teks = tk.Text(tengah, wrap="word", height=8, bd=0, highlightthickness=0, padx=8, pady=6,
                            font=pilih_font(("DejaVu Sans Mono", "Liberation Mono", "Monospace"), 10))
        sb = ttk.Scrollbar(tengah, command=self.teks.yview)
        self.teks.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.teks.pack(side="left", fill="both", expand=True)

        bawah = ttk.Frame(self)
        bawah.pack(fill="x")
        self.var_kirim = tk.StringVar()
        isian = ttk.Entry(bawah, textvariable=self.var_kirim)
        isian.pack(side="left", fill="x", expand=True)
        isian.bind("<Return>", lambda e: self.kirim())
        isian.bind("<Up>", lambda e: self._riwayat(-1))
        isian.bind("<Down>", lambda e: self._riwayat(1))
        ttk.Button(bawah, text=tr("Kirim"), command=self.kirim).pack(side="left", padx=(6, 0))
        self.riwayat = []
        self.idx_riwayat = 0

    def alih_diagram(self):
        if self.var_diagram.get():
            self.kanvas.pack(fill="x", pady=(6, 0), before=self.tengah)
            self.gambar_batang()
        else:
            self.kanvas.pack_forget()

    def umpan_diagram(self, t):
        *baris, self.sisa_baris = (self.sisa_baris + t).split("\n")
        self.sisa_baris = self.sisa_baris[-500:]
        for b in reversed(baris):
            data = E.angka_baris(b)
            if data:
                self.data_batang = data
                if not self.gambar_antre:  # paling sering 10 kali per detik
                    self.gambar_antre = True
                    self.after(100, self.gambar_batang)
                break

    def gambar_batang(self):
        self.gambar_antre = False
        k = self.kanvas
        k.delete("all")
        if not self.var_diagram.get() or not self.warna:
            return
        t, data = self.warna, self.data_batang
        if not data:
            k.create_text(8, 8, anchor="nw", fill=t["redup"], text=tr("Menunggu baris angka, contoh: suhu:28,lembap:70"))
            return
        k.configure(height=max(150, 8 + 20 * len(data)))
        puncak = max(abs(v) for _, v in data) or 1
        lebar = max(40, k.winfo_width() - 220)
        for i, (label, v) in enumerate(data):
            y = 6 + i * 20
            panjang = int(lebar * abs(v) / puncak)
            k.create_text(100, y + 7, anchor="e", fill=t["out_fg"], text=label[:14])
            k.create_rectangle(108, y, 108 + panjang, y + 14, width=0, fill=t["aksen"] if v >= 0 else t["redup"])
            k.create_text(114 + panjang, y + 7, anchor="w", fill=t["out_fg"], text=f"{v:g}")

    def tema(self, t):
        self.warna = t
        self.kanvas.configure(bg=t["out_bg"])
        self.teks.configure(bg=t["out_bg"], fg=t["out_fg"], insertbackground=t["out_fg"],
                            selectbackground=t["pilih"], selectforeground=t["out_fg"])
        self.gambar_batang()
        self.teks.tag_configure("kirim", foreground=t["aksen"])
        self.teks.tag_configure("info", foreground=t["redup"])

    def _simpan(self):
        c = self.app.cfg
        self.kunci_akhiran = next((k for k in AKHIRAN if label_akhiran(k) == self.var_akhiran.get()), "lf")
        c["akhiran"] = self.kunci_akhiran
        c["autoscroll"] = bool(self.var_scroll.get())
        c["timestamp"] = bool(self.var_ts.get())
        self.app.simpan_cfg()

    def aktif(self):
        return self.mon is not None and self.mon.aktif

    def alih(self):
        if self.aktif():
            self.berhenti()
        else:
            self.mulai()

    def _baud(self):
        try:
            return max(300, int(self.var_baud.get()))
        except ValueError:
            return self.app.cfg["baud"]

    def baud_berubah(self, _e=None):
        baud = self._baud()
        self.app.cfg["baud"] = baud
        self.var_baud.set(str(baud))
        self.app.simpan_cfg()
        if self.aktif():
            if self.mon.ganti_baud(baud):
                self.cetak(tr("-- baudrate diganti ke {0} --\n").format(baud), "info")
            else:  # mesin cadangan: harus disambung ulang
                self.berhenti()
                self.after(300, self.mulai)

    def mulai(self, tampil=True):
        if self.aktif():
            return
        port = self.app.var_port.get().strip()
        if not port:
            messagebox.showwarning("APD", tr("Pilih port dulu (ikon refresh di kanan atas)."))
            return
        self.app.cfg["port"] = port
        baud = self._baud()
        di = self.app.di_utama
        mon = E.MonitorSerial(
            port, baud, self.app.ac,
            lambda t: di(lambda: self.terima(t)),
            lambda k: di(lambda: self.putus(mon, k)),
            env=self.app.env())
        try:
            mon.mulai()
        except OSError as e:
            messagebox.showerror(tr("APD - Serial Monitor"), str(e))
            return
        self.mon = mon
        self.awal_baris = True
        self.cetak(tr("-- terhubung ke {0} @ {1} ({2}) --\n").format(port, baud, mon.mode), "info")
        self.btn_mulai.configure(text=tr("Berhenti"))
        if tampil:
            self.app.tampil_tab("monitor")

    def berhenti(self):
        mon, self.mon = self.mon, None
        if mon is not None:
            mon.hentikan()
            self.cetak(tr("-- terputus --\n"), "info")
        self.btn_mulai.configure(text=tr("Mulai"))

    def putus(self, mon, kode):
        if self.mon is mon:  # berhenti sendiri (misal kabel dicabut)
            self.mon = None
            self.btn_mulai.configure(text=tr("Mulai"))
            self.cetak(tr("-- koneksi berakhir (kode {0}). Cek kabel lalu klik Mulai. --\n").format(kode), "info")
            self.app.refresh_port()

    def terima(self, t):
        t = t.replace("\r\n", "\n").replace("\r", "\n")
        self.umpan_diagram(t)
        if self.var_ts.get():
            keluar = []
            for bagian in t.splitlines(True):
                if self.awal_baris:
                    ms = int(time.time() * 1000) % 1000
                    keluar.append(time.strftime("%H:%M:%S.") + f"{ms:03d} -> ")
                keluar.append(bagian)
                self.awal_baris = bagian.endswith("\n")
            t = "".join(keluar)
        elif t:
            self.awal_baris = t.endswith("\n")
        self.cetak(t)

    def cetak(self, teks, tag=None):
        self.teks.insert("end", teks, tag or ())
        jumlah = int(self.teks.index("end-1c").split(".")[0])
        if jumlah > 5000:
            self.teks.delete("1.0", "1000.0")
        if self.var_scroll.get():
            self.teks.see("end")

    def bersihkan(self):
        self.teks.delete("1.0", "end")

    def _riwayat(self, arah):
        if not self.riwayat:
            return "break"
        self.idx_riwayat = max(0, min(len(self.riwayat), self.idx_riwayat + arah))
        self.var_kirim.set(self.riwayat[self.idx_riwayat] if self.idx_riwayat < len(self.riwayat) else "")
        return "break"

    def kirim(self):
        if not self.aktif():
            messagebox.showinfo("APD", tr("Monitor belum berjalan. Klik Mulai dulu."))
            return
        pesan = self.var_kirim.get()
        akhiran = AKHIRAN.get(self.kunci_akhiran, "\n")
        try:
            self.mon.kirim(pesan + akhiran)
        except OSError as e:
            self.cetak(tr("-- gagal mengirim: {0} --\n").format(e), "info")
            return
        self.cetak(tr("> {0}\n").format(pesan), "kirim")
        self.awal_baris = True
        if pesan and (not self.riwayat or self.riwayat[-1] != pesan):
            self.riwayat.append(pesan)
        self.idx_riwayat = len(self.riwayat)
        self.var_kirim.set("")
