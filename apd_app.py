#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Alkha
"""APD - Awing Personal Developer

IDE ringan untuk Arduino (arduino-cli) dan ESP-IDF.

Fitur utama:
  - Dua mode: sketch Arduino (.ino) dan proyek ESP-IDF (CMake), terdeteksi otomatis
  - Tema Cerah / Gelap, aksen Biru / Hijau muda
  - Menu ikon di atas (toolbar) dan di samping (Berkas, Board, Library, Core, ESP-IDF)
  - Buka file dan folder lewat file manager sistem (zenity / kdialog)
  - Editor kode: warna sintaks, nomor baris, auto indent, cari (Ctrl+F)
  - Kurung dan kutip otomatis berpasangan, saran kata (Ctrl+Space), Ctrl+D duplikat baris,
    Alt+Atas/Bawah pindah baris, Ctrl+/ komentar
  - Banyak file dalam satu proyek (tab): File baru lewat Ctrl+Shift+N, Ctrl+W tutup tab
  - Pilih board dengan pencarian, dikelompokkan; konfigurasi board
  - Compile/Upload dengan opsi verbose, klik error untuk loncat ke baris
  - Manajer Library dan Core langsung di GUI
  - Serial Monitor dua arah: baudrate, akhiran baris, kirim pesan

Mesin (menjalankan perintah, konfigurasi, serial) ada di apd_engine.py; komponen tampilan ada di apd_ui/.

Jalankan:
    python3 apd_app.py        (atau 'apd' kalau sudah dipasang lewat paket .deb)
"""
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog
from tkinter import messagebox
from tkinter import simpledialog
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import apd_engine as E  # noqa: E402
import apd_setup as SU  # noqa: E402
from apd_i18n import tr  # noqa: E402
from apd_i18n import atur as atur_bahasa  # noqa: E402
from apd_i18n import nama_bahasa  # noqa: E402
from apd_i18n import tersedia as bahasa_tersedia  # noqa: E402
from apd_engine import muat_config  # noqa: E402
from apd_engine import simpan_config  # noqa: E402
from apd_ui.editor import Editor, pilih_font  # noqa: E402
from apd_ui.konstanta import template_sketch  # noqa: E402
from apd_ui.panel import PanelBerkas, PanelBoard, PanelIDF, PanelMonitor, PanelPaket  # noqa: E402
from apd_ui.penyiap import Penyiap  # noqa: E402
from apd_ui.tema import buat_tema  # noqa: E402
from apd_ui.widget import Tombol  # noqa: E402


class APD(tk.Tk):
    def __init__(self):
        super().__init__(className="apd")  # WM_CLASS "Apd", dipakai file .desktop
        self.cfg = muat_config()
        atur_bahasa(self.cfg.get("bahasa", "auto"))
        self.t = buat_tema(self.cfg)
        self.ac = E.ArduinoCLI(self.cfg["arduino_cli"])
        self.idf_path = E.cari_idf(self.cfg["idf_path"])
        self.proyek_idf = None         # folder proyek ESP-IDF yang sedang dibuka (None = mode Arduino)
        self.antrian = queue.Queue()   # tugas dari thread ke jendela utama
        self.proses = None             # E.Proses yang sedang berjalan (compile/upload/dll)
        self.file = None               # file utama proyek yang sedang dibuka
        self.foto_ikon = None
        self.daftar_tombol = []
        self.panel = {}
        self.panel_aktif = None
        self.btn_sisi = {}
        self.port_terakhir = None
        self.pemisah = []
        self.var_port = tk.StringVar(value="")

        self.title("APD - Awing Personal Developer")
        lebar = min(1120, self.winfo_screenwidth() - 40)
        tinggi = min(720, self.winfo_screenheight() - 80)
        self.geometry(f"{lebar}x{tinggi}")
        self.minsize(760, 520)

        self.pasang_ikon()
        self.style = ttk.Style(self)
        self.style.theme_use("clam")
        self.buat_ui()
        self.terapkan_tema()
        self.perbarui_info()
        self.perbarui_judul()
        self.after(100, self.cek_antrian)
        self.refresh_port()
        self.after(1500, self.pantau_port)
        self.after(900, self.panel["board"].saat_tampil)  # isi nama board di toolbar

        terakhir = self.cfg.get("sketch", "")
        if terakhir and os.path.isdir(terakhir):  # config lama menyimpan folder sketch
            terakhir = os.path.join(terakhir, os.path.basename(os.path.normpath(terakhir)) + ".ino")
        if terakhir and os.path.isfile(terakhir):
            self.muat_file(terakhir)
        self.after(900, self.cek_penyiap)

    def pasang_ikon(self):
        """Ikon jendela: cari PNG di folder aplikasi atau di lokasi ikon sistem."""
        dasar = os.path.dirname(os.path.abspath(__file__))
        kandidat = [os.path.join(dasar, "assets", "apd-256.png"),
                    "/usr/share/apd/assets/apd-256.png",
                    "/usr/share/icons/hicolor/256x256/apps/apd.png"]
        for path in kandidat:
            if os.path.isfile(path):
                try:
                    self.foto_ikon = tk.PhotoImage(file=path)
                    self.iconphoto(True, self.foto_ikon)
                except tk.TclError:
                    pass
                return

    def cek_penyiap(self, paksa=False):
        """Penyiap awal: hanya kalau belum pernah selesai/dilewati (atau diminta manual dari Pengaturan)."""
        if SU.sudah_selesai(self.cfg) and not paksa:
            return

        def kerja():
            s = SU.deteksi_sistem()
            langkah = SU.susun_rencana(self.cfg, s)
            self.di_utama(lambda: self._hasil_cek_penyiap(s, langkah, paksa))
        threading.Thread(target=kerja, daemon=True).start()

    def _hasil_cek_penyiap(self, s, langkah, paksa):
        if not s["didukung"]:
            if not self.ac.ada() and not paksa:
                self.peringatan_awal()
            elif paksa:
                messagebox.showinfo("APD", tr("Penyiap otomatis belum tersedia untuk sistem ini.\n") + SU.ringkas_sistem(s))
            return
        if not paksa and not SU.butuh_penyiap(langkah):
            SU.tandai_selesai(self.cfg, s, "sudah_lengkap")  # pengguna lama: tidak ada yang perlu disiapkan
            return
        if not langkah:
            messagebox.showinfo("APD", tr("Semuanya sudah siap. Tidak ada yang perlu dipasang."))
            return
        Penyiap(self, s, langkah, manual=paksa)

    def peringatan_awal(self):
        messagebox.showinfo(
            "APD",
            tr("arduino-cli dan ESP-IDF belum ditemukan.\n\n"
            "Buka Pengaturan > Diagnosa untuk melihat apa yang kurang, atau isi lokasinya "
            "di Pengaturan."))

    # =====================================================================
    # MESIN: perintah, lingkungan
    # =====================================================================
    def arduino(self, *args):
        """Perintah arduino-cli (memakai lokasi yang ditemukan engine)."""
        return self.ac.cmd(*args)

    def env(self):
        return E.lingkungan(self.cfg)

    @property
    def mode_idf(self):
        return self.proyek_idf is not None

    # =====================================================================
    # TAMPILAN
    # =====================================================================
    def buat_ui(self):
        self.var_status = tk.StringVar(value=tr("Siap."))
        self.lbl_status = tk.Label(self, textvariable=self.var_status, anchor="w", padx=12, pady=4,
                                   font=("Sans", 9))
        self.lbl_status.pack(side="bottom", fill="x")

        # --- toolbar ---
        self.bar = tk.Frame(self)
        self.bar.pack(side="top", fill="x")
        kiri = tk.Frame(self.bar)
        kiri.pack(side="left", padx=4)
        kanan = tk.Frame(self.bar)
        kanan.pack(side="right", padx=4)
        self.bar_frames = [kiri, kanan]

        def pisah():
            f = tk.Frame(kiri, width=1, height=28)
            f.pack(side="left", padx=6)
            self.pemisah.append(f)

        Tombol(kiri, self, "sketch_baru", "", self.baru, tr("Sketch baru (Ctrl+N)")).pack(side="left")
        Tombol(kiri, self, "baru", "", self.file_baru,
               tr("File baru di sketch: .h, .cpp, dll (Ctrl+Shift+N)")).pack(side="left")
        Tombol(kiri, self, "buka", "", self.buka, tr("Buka sketch (Ctrl+O)")).pack(side="left")
        Tombol(kiri, self, "simpan", "", self.simpan_file, tr("Simpan (Ctrl+S)")).pack(side="left")
        pisah()
        self.btn_compile = Tombol(kiri, self, "compile", tr("Compile"), self.compile, tr("Periksa kode (Ctrl+R)"))
        self.btn_upload = Tombol(kiri, self, "upload", tr("Upload"), self.upload, tr("Kirim ke board (Ctrl+U)"))
        self.btn_jalan = Tombol(kiri, self, "jalankan", tr("Jalankan"), self.compile_upload,
                                tr("Compile lalu Upload (Ctrl+Shift+U)"))
        self.btn_monitor = Tombol(kiri, self, "monitor", tr("Monitor"), self.buka_monitor, tr("Buka Serial Monitor"))
        self.btn_stop = Tombol(kiri, self, "stop", tr("Stop"), self.stop, tr("Hentikan proses yang berjalan"))
        for b in (self.btn_compile, self.btn_upload, self.btn_jalan, self.btn_monitor, self.btn_stop):
            b.pack(side="left")
        self.btn_stop.atur_mati(True)

        Tombol(kanan, self, "setelan", "", self.dialog_setelan, tr("Pengaturan")).pack(side="right")
        self.btn_tema = Tombol(kanan, self, "tema", "", self.alih_mode, tr("Ganti tema cerah / gelap"))
        self.btn_tema.pack(side="right")
        Tombol(kanan, self, "refresh", "", self.refresh_port, tr("Cari ulang port")).pack(side="right")
        self.kotak_port = ttk.Combobox(kanan, textvariable=self.var_port, width=14)  # bisa diketik: IP untuk OTA
        self.kotak_port.pack(side="right", padx=4)
        self.kotak_port.bind("<<ComboboxSelected>>", lambda e: self.simpan_cfg())
        self.btn_board = Tombol(kanan, self, "board", "", lambda: self.alih_panel("idf" if self.mode_idf else "board"),
                                tr("Pilih board / target"))
        self.btn_board.pack(side="right", padx=(0, 4))

        # --- badan: sidebar + panel + area utama ---
        self.badan = tk.Frame(self)
        self.badan.pack(side="top", fill="both", expand=True)

        self.sisi = tk.Frame(self.badan, width=78)
        self.sisi.pack(side="left", fill="y")
        self.sisi.pack_propagate(False)
        for nama, teks, tip in (("berkas", tr("Berkas"), tr("Sketch dan file")),
                                ("board", tr("Board"), tr("Pilih dan atur board")),
                                ("library", tr("Library"), tr("Kelola library")),
                                ("core", tr("Core"), tr("Kelola paket board (core)")),
                                ("idf", tr("ESP-IDF"), tr("Proyek dan alat ESP-IDF"))):
            b = Tombol(self.sisi, self, nama, teks, lambda n=nama: self.alih_panel(n), tip,
                       peran="sisi", vertikal=True)
            b.pack(fill="x")
            self.btn_sisi[nama] = b

        self.utama = ttk.PanedWindow(self.badan, orient="vertical")
        self.utama.pack(side="left", fill="both", expand=True)

        self.wadah = ttk.Frame(self.badan, width=340, style="Panel.TFrame")
        self.wadah.pack_propagate(False)
        self.panel["berkas"] = PanelBerkas(self.wadah, self)
        self.panel["board"] = PanelBoard(self.wadah, self)
        self.panel["library"] = PanelPaket(self.wadah, self, "lib")
        self.panel["core"] = PanelPaket(self.wadah, self, "core")
        self.panel["idf"] = PanelIDF(self.wadah, self)

        self.nb_edit = ttk.Notebook(self.utama)
        self.utama.add(self.nb_edit, weight=4)
        self.nb_edit.bind("<Button-2>", self.tutup_tab_klik)  # klik tengah pada tab = tutup
        self.buat_editor(None)  # tab kosong sampai ada sketch yang dibuka

        self.nb = ttk.Notebook(self.utama)
        self.utama.add(self.nb, weight=2)
        f_out = ttk.Frame(self.nb)
        self.out = tk.Text(f_out, wrap="none", height=8, bd=0, highlightthickness=0, padx=8, pady=6,
                           font=pilih_font(("DejaVu Sans Mono", "Liberation Mono", "Monospace"), 10))
        sy = ttk.Scrollbar(f_out, command=self.out.yview)
        self.out.configure(yscrollcommand=sy.set)
        sy.pack(side="right", fill="y")
        self.out.pack(side="left", fill="both", expand=True)
        self.out.bind("<Double-Button-1>", self.loncat_ke_galat)
        self.nb.add(f_out, text=tr("Output"))
        self.monitor = PanelMonitor(self.nb, self)
        self.nb.add(self.monitor, text=tr("Serial Monitor"))

        self.bind("<Control-n>", lambda e: self.baru())
        self.bind("<Control-o>", lambda e: self.buka())
        self.bind("<Control-s>", lambda e: self.simpan_file())
        self.bind("<Control-r>", lambda e: self.compile())
        self.bind("<Control-u>", lambda e: self.upload())
        self.bind("<Control-Shift-U>", lambda e: self.compile_upload())
        self.bind("<Control-Shift-N>", lambda e: self.file_baru())
        self.bind("<Control-w>", lambda e: self.tutup_tab())
        self.protocol("WM_DELETE_WINDOW", self.tutup)

    def terapkan_tema(self):
        self.t = t = buat_tema(self.cfg)
        s = self.style
        s.theme_use("clam")
        ui = ("Sans", 10)
        s.configure(".", background=t["bg"], foreground=t["teks"], fieldbackground=t["edit_bg"],
                    bordercolor=t["garis"], lightcolor=t["garis"], darkcolor=t["garis"],
                    troughcolor=t["panel"], font=ui, focuscolor=t["bg"])
        s.configure("TFrame", background=t["bg"])
        s.configure("Panel.TFrame", background=t["panel"])
        s.configure("TLabel", background=t["bg"], foreground=t["teks"])
        s.configure("Judul.TLabel", font=("Sans", 11, "bold"), foreground=t["aksen"])
        s.configure("Tebal.TLabel", font=("Sans", 10, "bold"))
        s.configure("Redup.TLabel", foreground=t["redup"])
        s.configure("TButton", background=t["aksen"], foreground="#ffffff", borderwidth=0,
                    focusthickness=0, padding=(12, 6))
        s.map("TButton", background=[("disabled", t["garis"]), ("pressed", t["tua"]), ("active", t["tua"])],
              foreground=[("disabled", t["redup"])])
        s.configure("Lembut.TButton", background=t["lembut"], foreground=t["aksen"], borderwidth=0,
                    focusthickness=0, padding=(12, 6))
        s.map("Lembut.TButton", background=[("pressed", t["pilih"]), ("active", t["pilih"])])
        s.configure("TEntry", fieldbackground=t["edit_bg"], foreground=t["edit_fg"],
                    insertcolor=t["edit_fg"], bordercolor=t["garis"], padding=5)
        s.configure("TCombobox", fieldbackground=t["edit_bg"], background=t["panel"],
                    foreground=t["edit_fg"], arrowcolor=t["teks"], bordercolor=t["garis"], padding=4)
        s.map("TCombobox", fieldbackground=[("readonly", t["edit_bg"])],
              foreground=[("readonly", t["edit_fg"])], selectbackground=[("readonly", t["edit_bg"])],
              selectforeground=[("readonly", t["edit_fg"])])
        s.configure("Treeview", background=t["edit_bg"], fieldbackground=t["edit_bg"],
                    foreground=t["edit_fg"], rowheight=26, borderwidth=0)
        s.map("Treeview", background=[("selected", t["pilih"])], foreground=[("selected", t["edit_fg"])])
        s.configure("Treeview.Heading", background=t["panel"], foreground=t["teks"], relief="flat", padding=4)
        s.configure("TNotebook", background=t["bg"], borderwidth=0, tabmargins=(4, 4, 0, 0))
        s.configure("TNotebook.Tab", background=t["panel"], foreground=t["redup"], padding=(16, 6),
                    borderwidth=0)
        s.map("TNotebook.Tab", background=[("selected", t["edit_bg"])], foreground=[("selected", t["aksen"])])
        s.configure("TCheckbutton", background=t["bg"], foreground=t["teks"])
        s.map("TCheckbutton", background=[("active", t["bg"])], indicatorcolor=[("selected", t["aksen"])])
        s.configure("TRadiobutton", background=t["bg"], foreground=t["teks"])
        s.map("TRadiobutton", background=[("active", t["bg"])], indicatorcolor=[("selected", t["aksen"])])
        s.configure("TScrollbar", background=t["garis"], troughcolor=t["panel"], bordercolor=t["panel"],
                    arrowcolor=t["redup"], relief="flat")
        s.configure("TPanedwindow", background=t["bg"])

        self.option_add("*TCombobox*Listbox.background", t["edit_bg"])
        self.option_add("*TCombobox*Listbox.foreground", t["edit_fg"])
        self.option_add("*TCombobox*Listbox.selectBackground", t["pilih"])
        self.option_add("*TCombobox*Listbox.selectForeground", t["edit_fg"])

        self.configure(bg=t["bg"])
        self.bar.configure(bg=t["bar"])
        for f in self.bar_frames:
            f.configure(bg=t["bar"])
        for f in self.pemisah:
            f.configure(bg=t["hover"])
        self.sisi.configure(bg=t["panel"])
        self.badan.configure(bg=t["bg"])
        self.lbl_status.configure(bg=t["panel"], fg=t["redup"])
        for b in self.daftar_tombol:
            b.warnai()
        for ed in self.semua_editor():
            ed.terapkan(t, self.cfg["font"])
        self.out.configure(bg=t["out_bg"], fg=t["out_fg"], insertbackground=t["out_fg"],
                           selectbackground=t["pilih"], selectforeground=t["out_fg"])
        self.out.tag_configure("galat", foreground=t["galat"])
        self.out.tag_configure("peringatan", foreground=t["peringatan"])
        self.out.tag_configure("info", foreground=t["info"])
        self.out.tag_configure("perintah", foreground=t["aksen"])
        self.monitor.tema(t)
        for p in self.panel.values():
            p.tema(t)

    def alih_mode(self):
        self.cfg["mode"] = "gelap" if self.cfg["mode"] == "cerah" else "cerah"
        self.simpan_cfg()
        self.terapkan_tema()

    def alih_panel(self, nama):
        if self.panel_aktif == nama:
            self.wadah.pack_forget()
            self.panel_aktif = None
        else:
            for p in self.panel.values():
                p.pack_forget()
            if self.panel_aktif is None:
                self.wadah.pack(side="left", fill="y", before=self.utama)
            self.panel[nama].pack(fill="both", expand=True)
            self.panel[nama].saat_tampil()
            self.panel_aktif = nama
        for n, b in self.btn_sisi.items():
            b.aktif = (n == self.panel_aktif)
            b.warnai()

    def tampil_tab(self, nama):
        self.nb.select(self.nb.tabs()[0 if nama == "output" else 1])

    def perbarui_judul(self):
        if not hasattr(self, "nb_edit"):
            return
        ada_ubah = False
        for ed in self.semua_editor():
            ada_ubah = ada_ubah or ed.teks.edit_modified()
            self.nb_edit.tab(ed, text=self.nama_tab(ed))
        nama = os.path.basename(self.file) if self.file else tr("(belum ada sketch)")
        self.title(f"APD - {nama}{'*' if ada_ubah else ''}")

    def perbarui_info(self):
        if self.mode_idf:
            target = E.target_proyek(self.proyek_idf) or self.cfg.get("idf_target", "esp32")
            self.btn_board.ganti_ikon("idf")
            self.btn_board.ganti_teks(tr("ESP-IDF · {0}").format(target))
            self.var_status.set(tr("ESP-IDF: {0}").format(self.proyek_idf))
        else:
            self.btn_board.ganti_ikon("board")
            base = ":".join(self.cfg["fqbn"].split(":")[:3])
            nama = base
            daftar = self.panel["board"].daftar if "board" in self.panel else None
            if daftar:
                for b in daftar:
                    if b["fqbn"] == base:
                        nama = b["nama"]
                        break
            if self.cfg.get("opsi"):
                nama += tr(" +opsi")
            if len(nama) > 30:
                nama = nama[:28] + "…"
            self.btn_board.ganti_teks(nama)
            self.var_status.set(tr("Board: ") + self.fqbn_penuh())
        if "idf" in self.panel:
            self.panel["idf"].segarkan()

    # =====================================================================
    # PENGATURAN & UTILITAS
    # =====================================================================
    def simpan_cfg(self):
        if self.var_port.get():  # port dicabut: pilihan terakhir tetap diingat
            self.cfg["port"] = self.var_port.get()
        simpan_config(self.cfg)

    def fqbn_penuh(self):
        base = ":".join(self.cfg["fqbn"].split(":")[:3])
        opsi = self.cfg.get("opsi", {})
        if opsi:
            base += ":" + ",".join(f"{k}={v}" for k, v in opsi.items())
        return base

    def atur_board(self, fqbn):
        self.cfg["fqbn"] = fqbn
        self.cfg["opsi"] = {}
        self.simpan_cfg()
        self.perbarui_info()
        self.panel["board"].isi()

    def di_utama(self, fungsi):
        """Dipanggil dari thread lain: jalankan 'fungsi' di thread jendela."""
        self.antrian.put(fungsi)

    def cek_antrian(self):
        try:
            while True:
                self.antrian.get_nowait()()
        except queue.Empty:
            pass
        self.after(80, self.cek_antrian)

    def json_bg(self, cmd, selesai, timeout=180):
        """Jalankan perintah di thread, urai JSON-nya, lalu panggil selesai(data, galat)."""
        env = self.env()

        def kerja():
            data, galat = E.jalankan_json(cmd, timeout=timeout, env=env)
            self.di_utama(lambda: selesai(data, galat))
        threading.Thread(target=kerja, daemon=True).start()

    def tanya(self, judul, label, awal=""):
        t = self.t
        win = tk.Toplevel(self)
        win.title(judul)
        win.transient(self)
        win.configure(bg=t["bg"])
        win.resizable(False, False)
        win.geometry(f"+{self.winfo_rootx() + 160}+{self.winfo_rooty() + 140}")
        hasil = {"v": None}
        ttk.Label(win, text=label).pack(anchor="w", padx=16, pady=(16, 6))
        var = tk.StringVar(value=awal)
        isian = ttk.Entry(win, textvariable=var, width=36)
        isian.pack(padx=16)
        isian.focus_set()

        def ok(_e=None):
            hasil["v"] = var.get()
            win.destroy()

        bawah = ttk.Frame(win)
        bawah.pack(fill="x", padx=16, pady=14)
        ttk.Button(bawah, text=tr("OK"), command=ok).pack(side="right")
        ttk.Button(bawah, text=tr("Batal"), style="Lembut.TButton", command=win.destroy).pack(side="right", padx=6)
        isian.bind("<Return>", ok)
        win.bind("<Escape>", lambda e: win.destroy())
        win.grab_set()
        self.wait_window(win)
        return hasil["v"]

    # =====================================================================
    # FILE MANAGER SISTEM
    # =====================================================================
    def dialog_native(self, mode, judul, awal):
        """Panggil file manager sistem (zenity/qarma/kdialog). mode: 'buka' atau 'folder'."""
        awal = awal if awal.endswith("/") else awal + "/"
        cmd = None
        exe = shutil.which("zenity") or shutil.which("qarma")
        if exe:
            cmd = [exe, "--file-selection", "--title", judul, "--filename", awal]
            if mode == "buka":
                cmd += [f"--file-filter={tr('Sketch dan kode')} (*.ino *.c *.cpp *.h *.hpp) | *.ino *.c *.cpp *.cc *.h *.hpp",
                        f"--file-filter={tr('Semua file')} | *"]
            else:
                cmd.append("--directory")
        elif shutil.which("kdialog"):
            cmd = ["kdialog", "--title", judul]
            cmd += (["--getopenfilename", awal, "*.ino *.c *.cpp *.cc *.h *.hpp|" + tr("Sketch dan kode")] if mode == "buka"
                    else ["--getexistingdirectory", awal])
        if cmd:
            try:
                r = subprocess.run(cmd, capture_output=True, text=True)
                return r.stdout.strip() if r.returncode == 0 else ""
            except OSError:
                pass
        self.var_status.set(tr("Tips: pasang 'zenity' (sudo apt install zenity) agar dialog file memakai file manager sistem."))
        if mode == "buka":
            return filedialog.askopenfilename(initialdir=awal, title=judul,
                                              filetypes=[(tr("Sketch dan kode"), "*.ino *.c *.cpp *.cc *.h *.hpp"), (tr("Semua file"), "*.*")])
        return filedialog.askdirectory(initialdir=awal, title=judul)

    def folder_awal(self):
        folder = self.cfg.get("folder_induk", "")
        return folder if folder and os.path.isdir(folder) else os.path.expanduser("~")

    def buka_folder(self):
        if not self.file:
            messagebox.showinfo("APD", tr("Belum ada sketch yang dibuka."))
            return
        folder = os.path.dirname(self.file)
        if shutil.which("xdg-open"):
            subprocess.Popen(["xdg-open", folder], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            messagebox.showinfo("APD", tr("Folder sketch:\n") + folder)

    # =====================================================================
    # FILE: baru, buka, simpan
    # =====================================================================
    def boleh_tutup_file(self):
        if any(ed.path and ed.teks.edit_modified() for ed in self.semua_editor()):
            jawab = messagebox.askyesnocancel("APD", tr("Simpan perubahan sebelum lanjut?"))
            if jawab is None:
                return False
            if jawab:
                self.simpan_file()
        return True

    def baru(self):
        if not self.boleh_tutup_file():
            return
        nama = self.tanya(tr("Sketch baru"), tr("Nama sketch (tanpa .ino):"))
        if not nama:
            return
        nama = nama.strip()
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,62}", nama):
            messagebox.showwarning("APD", tr("Nama hanya boleh huruf, angka, garis bawah (_), "
                                          "strip (-), dan titik. Tanpa spasi."))
            return
        induk = self.dialog_native("folder", tr("Simpan sketch baru di folder mana?"), self.folder_awal())
        if not induk:
            return
        folder = os.path.join(induk, nama)
        if os.path.exists(folder):
            messagebox.showerror("APD", tr("Folder sudah ada:\n{0}").format(folder))
            return
        os.makedirs(folder)  # folder dibuat otomatis
        path = os.path.join(folder, nama + ".ino")
        with open(path, "w", encoding="utf-8") as f:
            f.write(template_sketch())
        self.cfg["folder_induk"] = induk
        self.muat_file(path)

    def buka(self):
        if not self.boleh_tutup_file():
            return
        path = self.dialog_native("buka", tr("Buka sketch atau file proyek"), self.folder_awal())
        if path:
            self.buka_path(path, sudah_tanya=True)

    def buka_path(self, path, sudah_tanya=False):
        if not sudah_tanya and not self.boleh_tutup_file():
            return
        akar = E.akar_proyek_idf(path)
        if akar:  # bagian dari proyek ESP-IDF: tidak ada aturan nama folder
            self.cfg["folder_induk"] = os.path.dirname(akar)
            self.muat_file(path)
            return
        folder = os.path.dirname(path)
        nama, ekstensi = os.path.splitext(os.path.basename(path))
        if ekstensi.lower() != ".ino":
            messagebox.showinfo("APD", tr("File ini bukan sketch (.ino) dan bukan bagian proyek ESP-IDF.\n"
                                       "Dibuka hanya untuk diedit, tidak bisa di-compile."))
            self.buka_tab(path)
            return
        # arduino-cli butuh: NAMA_FOLDER/NAMA_FOLDER.ino
        if os.path.basename(folder) != nama:
            if not messagebox.askyesno(
                    "APD",
                    tr("arduino-cli mewajibkan nama folder sama dengan nama file.\n\nBuat folder '{0}' dan salin file ke dalamnya?").format(nama)):
                return
            baru = os.path.join(folder, nama)
            tujuan = os.path.join(baru, nama + ".ino")
            if os.path.exists(tujuan):
                messagebox.showerror("APD", tr("Sudah ada:\n{0}").format(tujuan))
                return
            os.makedirs(baru, exist_ok=True)
            shutil.copy2(path, tujuan)
            path = tujuan
        self.cfg["folder_induk"] = os.path.dirname(os.path.dirname(path))
        self.muat_file(path)

    def muat_file(self, path):
        """Buka sebuah sketch: semua tab lama ditutup, file utamanya dibuka di tab baru."""
        self.tutup_semua_tab()
        self.file = path
        self.proyek_idf = E.akar_proyek_idf(path)
        if not self.buka_tab(path):
            self.file = None
            self.proyek_idf = None
            self.pastikan_tab()
            self.perbarui_info()
            return
        self.cfg["sketch"] = path
        self.perbarui_info()
        terbaru = [path] + [p for p in self.cfg.get("terbaru", []) if p != path]
        self.cfg["terbaru"] = terbaru[:8]
        self.simpan_cfg()
        self.perbarui_judul()
        self.panel["berkas"].segarkan()
        self.var_status.set(tr("Dibuka: ") + path)

    def simpan_file(self):
        """Simpan semua tab yang berubah (seperti Arduino IDE)."""
        ada = [ed for ed in self.semua_editor() if ed.path]
        if not ada:
            messagebox.showinfo("APD", tr("Belum ada sketch. Pakai Sketch baru atau Buka dulu."))
            return False
        for ed in ada:
            if ed.teks.edit_modified():
                with open(ed.path, "w", encoding="utf-8") as f:
                    f.write(ed.ambil())
                ed.teks.edit_modified(False)
        self.perbarui_judul()
        self.var_status.set(tr("Tersimpan."))
        return True

    # =====================================================================
    # TAB EDITOR (banyak file dalam satu sketch)
    # =====================================================================
    def semua_editor(self):
        if not hasattr(self, "nb_edit"):
            return []
        return [self.nb_edit.nametowidget(w) for w in self.nb_edit.tabs()]

    @property
    def editor(self):
        sel = self.nb_edit.select()
        return self.nb_edit.nametowidget(sel) if sel else None

    def nama_tab(self, ed):
        nama = os.path.basename(ed.path) if ed.path else tr("(kosong)")
        return tr(" {0}{1} ").format(nama, '*' if ed.teks.edit_modified() else '')

    def buat_editor(self, path, isi=None):
        ed = Editor(self.nb_edit, self, path)
        ed.teks.bind("<<Modified>>", lambda e: self.perbarui_judul(), add="+")
        self.nb_edit.add(ed, text=self.nama_tab(ed))
        if isi is not None:
            ed.isi(isi)
        self.nb_edit.select(ed)
        return ed

    def pastikan_tab(self):
        """Selalu sisakan satu tab, supaya area editor tidak kosong melompong."""
        if not self.semua_editor():
            self.buat_editor(None)

    def tutup_semua_tab(self):
        for ed in self.semua_editor():
            self.nb_edit.forget(ed)
            ed.destroy()

    def buka_tab(self, path, pilih=True):
        """Buka file di tab (atau pindah ke tab-nya kalau sudah terbuka). Mengembalikan Editor atau None."""
        for ed in self.semua_editor():
            if ed.path == path:
                if pilih:
                    self.nb_edit.select(ed)
                return ed
        try:
            ukuran = os.path.getsize(path)
            if ukuran > 400_000 and not messagebox.askyesno(
                    "APD", tr("File ini besar ({0} KB), menampilkannya bisa lambat.\nTetap dibuka?").format(ukuran // 1024)):
                return None
            with open(path, encoding="utf-8", errors="replace") as f:
                isi = f.read()
        except OSError as e:
            messagebox.showerror("APD", tr("Tidak bisa membuka file:\n{0}\n\n{1}").format(path, e))
            return None
        sebelumnya = self.nb_edit.select()
        # buang tab kosong bawaan
        for ed in self.semua_editor():
            if ed.path is None and not ed.teks.edit_modified():
                self.nb_edit.forget(ed)
                ed.destroy()
        ed = self.buat_editor(path, isi)
        if not pilih and sebelumnya:
            try:
                self.nb_edit.select(sebelumnya)
            except tk.TclError:
                pass
        self.perbarui_judul()
        if hasattr(self, "panel"):
            self.panel["berkas"].segarkan()
        return ed

    def tutup_tab(self):
        ed = self.editor
        if ed is None or ed.path is None:
            return
        if ed.path == self.file:
            messagebox.showinfo("APD", tr("Tab utama sketch tidak bisa ditutup.\n"
                                       "Buka sketch lain atau buat sketch baru untuk menggantinya."))
            return
        if ed.teks.edit_modified():
            jawab = messagebox.askyesnocancel("APD", tr("Simpan perubahan ke {0}?").format(os.path.basename(ed.path)))
            if jawab is None:
                return
            if jawab:
                with open(ed.path, "w", encoding="utf-8") as f:
                    f.write(ed.ambil())
        self.nb_edit.forget(ed)
        ed.destroy()
        self.pastikan_tab()
        self.perbarui_judul()

    def tutup_tab_klik(self, e):
        try:
            idx = self.nb_edit.index(f"@{e.x},{e.y}")
        except tk.TclError:
            return
        self.nb_edit.select(idx)
        self.tutup_tab()

    def file_baru(self):
        """Buat file lain di folder sketch (mis. .h, .cpp, .c, .txt), dibuka sebagai tab baru."""
        if self.file:
            folder = os.path.dirname(self.file)
        else:
            folder = self.dialog_native("folder", tr("Buat file di folder mana?"), self.folder_awal())
            if not folder:
                return
        nama = self.tanya(tr("File baru"),
                          tr("Nama file beserta ekstensi (mis. fungsi.h, util.cpp):\nDi folder: {0}").format(folder))
        if not nama:
            return
        nama = nama.strip()
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*\.[A-Za-z0-9]+", nama):
            messagebox.showwarning("APD", tr("Tulis nama beserta ekstensinya, tanpa spasi.\nContoh: fungsi.h"))
            return
        path = os.path.join(folder, nama)
        if os.path.exists(path):
            messagebox.showerror("APD", tr("File sudah ada:\n{0}").format(path))
            return
        dasar, ekstensi = os.path.splitext(nama)
        ekstensi = ekstensi.lower()
        if ekstensi in (".h", ".hpp"):
            isi = "#pragma once\n\n"
        elif ekstensi in (".cpp", ".c", ".cc"):
            header = os.path.join(folder, dasar + ".h")
            isi = f'#include "{dasar}.h"\n\n' if os.path.isfile(header) else "#include <Arduino.h>\n\n"
        else:
            isi = ""
        with open(path, "w", encoding="utf-8") as f:
            f.write(isi)
        self.buka_tab(path)
        info = tr("File dibuat: ") + path
        if self.mode_idf and ekstensi in (".c", ".cpp", ".cc") and \
                os.path.basename(folder) == "main" and E.tambah_ke_cmake(folder, nama):
            info += tr("  (sudah ditambahkan ke main/CMakeLists.txt)")
        self.var_status.set(info)

    # =====================================================================
    # KONFIGURASI BOARD (daftar opsi di kiri, pilihan nilai di kanan)
    # =====================================================================
    def dialog_konfigurasi(self):
        base = ":".join(self.cfg["fqbn"].split(":")[:3])
        self.var_status.set(tr("Membaca opsi board..."))
        self.json_bg(["arduino-cli", "board", "details", "-b", base, "--format", "json"],
                     lambda d, g: self._tampil_konfigurasi(base, d, g))

    def _tampil_konfigurasi(self, base, data, galat):
        self.var_status.set(tr("Siap."))
        if galat or not isinstance(data, dict):
            messagebox.showerror("APD", tr("Gagal membaca detail board:\n{0}\n\n{1}").format(base, galat or ''))
            return
        opsi_list = data.get("config_options", []) or []
        if not opsi_list:
            messagebox.showinfo("APD", tr("Board ini tidak punya opsi konfigurasi."))
            return

        t = self.t
        label_opsi, nilai_map, bawaan = {}, {}, {}
        for op in opsi_list:
            nm = op["option"]
            label_opsi[nm] = op.get("option_label", nm)
            vals = op.get("values", []) or []
            nilai_map[nm] = [(v.get("value", ""), v.get("value_label", v.get("value", ""))) for v in vals]
            bawaan[nm] = next((v.get("value") for v in vals if v.get("selected")),
                              vals[0].get("value") if vals else "")
        pilihan = {k: v for k, v in self.cfg.get("opsi", {}).items() if k in bawaan}
        for k in bawaan:
            pilihan.setdefault(k, bawaan[k])

        def label_nilai(nm, nilai):
            return next((lb for v, lb in nilai_map[nm] if v == nilai), nilai)

        win = tk.Toplevel(self)
        win.title(tr("Konfigurasi Board"))
        win.geometry("760x480")
        win.transient(self)
        win.configure(bg=t["bg"])
        ttk.Label(win, text=base, style="Judul.TLabel").pack(anchor="w", padx=14, pady=(12, 2))
        ttk.Label(win, text=tr("Pilih opsi di kiri, lalu pilih nilainya di kanan."),
                  style="Redup.TLabel").pack(anchor="w", padx=14)

        isi = ttk.Frame(win)
        isi.pack(fill="both", expand=True, padx=14, pady=10)
        isi.columnconfigure(0, weight=3)
        isi.columnconfigure(1, weight=2)
        isi.rowconfigure(0, weight=1)

        kiri = ttk.Treeview(isi, columns=("opsi", "nilai"), show="headings", selectmode="browse")
        kiri.heading("opsi", text=tr("Opsi"))
        kiri.heading("nilai", text=tr("Nilai saat ini"))
        kiri.column("opsi", width=230)
        kiri.column("nilai", width=200)
        kiri.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        kanan = ttk.Treeview(isi, columns=("v",), show="headings", selectmode="browse")
        kanan.heading("v", text=tr("Pilihan nilai"))
        kanan.column("v", width=240)
        kanan.grid(row=0, column=1, sticky="nsew")

        for nm in label_opsi:
            kiri.insert("", "end", iid=nm, values=(label_opsi[nm], label_nilai(nm, pilihan[nm])))

        kondisi = {"abaikan": False}

        def isi_kanan(_e=None):
            sel = kiri.selection()
            if not sel:
                return
            nm = sel[0]
            kondisi["abaikan"] = True
            kanan.delete(*kanan.get_children())
            for i, (v, lb) in enumerate(nilai_map[nm]):
                kanan.insert("", "end", iid=str(i), values=(lb,))
                if v == pilihan[nm]:
                    kanan.selection_set(str(i))
                    kanan.see(str(i))
            kondisi["abaikan"] = False

        def pilih_nilai(_e=None):
            if kondisi["abaikan"]:
                return
            so, sn = kiri.selection(), kanan.selection()
            if not so or not sn:
                return
            nm = so[0]
            v, lb = nilai_map[nm][int(sn[0])]
            pilihan[nm] = v
            kiri.item(nm, values=(label_opsi[nm], lb))

        kiri.bind("<<TreeviewSelect>>", isi_kanan)
        kanan.bind("<<TreeviewSelect>>", pilih_nilai)
        first = kiri.get_children()
        if first:
            kiri.selection_set(first[0])

        def terapkan():
            self.cfg["opsi"] = {k: v for k, v in pilihan.items() if v != bawaan[k]}
            self.simpan_cfg()
            self.perbarui_info()
            win.destroy()

        def reset():
            for k in bawaan:
                pilihan[k] = bawaan[k]
                kiri.item(k, values=(label_opsi[k], label_nilai(k, bawaan[k])))
            isi_kanan()

        bawah = ttk.Frame(win)
        bawah.pack(fill="x", padx=14, pady=(0, 12))
        ttk.Button(bawah, text=tr("Terapkan"), command=terapkan).pack(side="right")
        ttk.Button(bawah, text=tr("Batal"), style="Lembut.TButton", command=win.destroy).pack(side="right", padx=6)
        ttk.Button(bawah, text=tr("Kembalikan ke bawaan"), style="Lembut.TButton", command=reset).pack(side="left")

    # =====================================================================
    # PENGATURAN (tema, font, info compile)
    # =====================================================================
    def dialog_setelan(self):
        t = self.t
        win = tk.Toplevel(self)
        win.title(tr("Pengaturan"))
        win.transient(self)
        win.configure(bg=t["bg"])
        win.geometry(f"460x700+{self.winfo_rootx() + 160}+{self.winfo_rooty() + 20}")

        def seksi(judul):
            ttk.Label(win, text=judul, style="Judul.TLabel").pack(anchor="w", padx=16, pady=(14, 4))

        seksi("Bahasa / Language")
        pilihan_bahasa = [("auto", tr("Otomatis (ikut sistem)"))] + [(k, nama_bahasa(k)) for k in bahasa_tersedia()]
        v_bahasa = tk.StringVar(value=next((n for k, n in pilihan_bahasa if k == self.cfg.get("bahasa", "auto")),
                                           pilihan_bahasa[0][1]))
        kb_bahasa = ttk.Combobox(win, textvariable=v_bahasa, values=[n for _, n in pilihan_bahasa], state="readonly")
        kb_bahasa.pack(fill="x", padx=16)

        def ubah_bahasa(_e=None):
            kode = next(k for k, n in pilihan_bahasa if n == v_bahasa.get())
            self.cfg["bahasa"] = kode
            self.simpan_cfg()
            atur_bahasa(kode)
            messagebox.showinfo("APD", tr("Buka ulang APD agar seluruh tampilan memakai bahasa baru."))
        kb_bahasa.bind("<<ComboboxSelected>>", ubah_bahasa)

        seksi(tr("Tampilan"))
        v_mode = tk.StringVar(value=self.cfg["mode"])
        v_aksen = tk.StringVar(value=self.cfg["aksen"])
        v_font = tk.IntVar(value=self.cfg["font"])

        def ubah(*_):
            self.cfg["mode"], self.cfg["aksen"] = v_mode.get(), v_aksen.get()
            try:
                self.cfg["font"] = max(8, min(28, int(v_font.get())))
            except (tk.TclError, ValueError):
                pass
            self.simpan_cfg()
            self.terapkan_tema()

        baris = ttk.Frame(win)
        baris.pack(fill="x", padx=16)
        ttk.Label(baris, text=tr("Tema:")).grid(row=0, column=0, sticky="w", pady=3)
        ttk.Radiobutton(baris, text=tr("Cerah"), value="cerah", variable=v_mode, command=ubah).grid(row=0, column=1, padx=8)
        ttk.Radiobutton(baris, text=tr("Gelap"), value="gelap", variable=v_mode, command=ubah).grid(row=0, column=2, padx=8)
        ttk.Label(baris, text=tr("Warna:")).grid(row=1, column=0, sticky="w", pady=3)
        ttk.Radiobutton(baris, text=tr("Biru"), value="biru", variable=v_aksen, command=ubah).grid(row=1, column=1, padx=8)
        ttk.Radiobutton(baris, text=tr("Hijau muda"), value="hijau", variable=v_aksen, command=ubah).grid(row=1, column=2, padx=8)
        ttk.Label(baris, text=tr("Ukuran font editor:")).grid(row=2, column=0, sticky="w", pady=3)
        sp = ttk.Spinbox(baris, from_=8, to=28, textvariable=v_font, width=5, command=ubah)
        sp.grid(row=2, column=1, padx=8, sticky="w")
        sp.bind("<Return>", ubah)

        seksi(tr("Informasi saat compile / upload"))
        v_vc = tk.BooleanVar(value=self.cfg["verbose_compile"])
        v_vu = tk.BooleanVar(value=self.cfg["verbose_upload"])
        v_w = tk.StringVar(value=self.cfg["warnings"])

        def ubah2(*_):
            self.cfg["verbose_compile"] = bool(v_vc.get())
            self.cfg["verbose_upload"] = bool(v_vu.get())
            self.cfg["warnings"] = v_w.get()
            self.simpan_cfg()

        ttk.Checkbutton(win, text=tr("Tampilkan keluaran lengkap (verbose) saat compile"),
                        variable=v_vc, command=ubah2).pack(anchor="w", padx=16, pady=3)
        ttk.Checkbutton(win, text=tr("Tampilkan keluaran lengkap (verbose) saat upload"),
                        variable=v_vu, command=ubah2).pack(anchor="w", padx=16, pady=3)
        b2 = ttk.Frame(win)
        b2.pack(fill="x", padx=16, pady=6)
        ttk.Label(b2, text=tr("Peringatan compiler:")).pack(side="left")
        kw = ttk.Combobox(b2, textvariable=v_w, values=["none", "default", "more", "all"],
                          state="readonly", width=10)
        kw.pack(side="left", padx=8)
        kw.bind("<<ComboboxSelected>>", ubah2)
        ttk.Label(win, text=tr("none = tanpa peringatan, default = normal, more/all = lebih ketat."),
                  style="Redup.TLabel", wraplength=380).pack(anchor="w", padx=16)

        seksi(tr("Lokasi program"))
        v_ac = tk.StringVar(value=self.cfg["arduino_cli"])
        baris_ac = ttk.Frame(win)
        baris_ac.pack(fill="x", padx=16)
        ttk.Label(baris_ac, text=tr("arduino-cli:")).pack(side="left")
        isian_ac = ttk.Entry(baris_ac, textvariable=v_ac)
        isian_ac.pack(side="left", fill="x", expand=True, padx=8)

        def simpan_ac(*_):
            self.cfg["arduino_cli"] = v_ac.get().strip()
            self.ac = E.ArduinoCLI(self.cfg["arduino_cli"])
            self.simpan_cfg()
            self.refresh_port()
        isian_ac.bind("<Return>", simpan_ac)
        isian_ac.bind("<FocusOut>", simpan_ac)
        ttk.Label(win, text=tr("Kosongkan untuk dicari otomatis. Lokasi ESP-IDF diatur di panel ESP-IDF."),
                  style="Redup.TLabel", wraplength=410).pack(anchor="w", padx=16, pady=(4, 0))
        ttk.Button(win, text=tr("Diagnosa (periksa kelengkapan)..."), style="Lembut.TButton",
                   command=self.dialog_diagnosa).pack(fill="x", padx=16, pady=(12, 0))
        ttk.Button(win, text=tr("Jalankan penyiap awal lagi..."), style="Lembut.TButton",
                   command=lambda: self.cek_penyiap(paksa=True)).pack(fill="x", padx=16, pady=(6, 0))
        ttk.Label(win, text=tr("APD versi {0}  ·  config: {1}").format(E.VERSI, E.file_config()), style="Redup.TLabel",
                  wraplength=410).pack(anchor="w", padx=16, pady=(14, 0))

        ttk.Button(win, text=tr("Tutup"), command=win.destroy).pack(side="bottom", pady=14)

    # =====================================================================
    # PORT
    # =====================================================================
    def refresh_port(self, diam=False):
        """Isi daftar port dengan nama port asli saja; kosong kalau tidak ada board."""
        daftar = E.daftar_port_sistem()
        if diam and daftar == self.port_terakhir:
            return
        self.port_terakhir = daftar
        self.kotak_port.configure(values=daftar)
        kini = self.var_port.get()
        if kini not in daftar and not E.alamat_jaringan(kini):
            ingat = self.cfg.get("port", "")
            self.var_port.set(ingat if ingat in daftar else (daftar[-1] if daftar else ""))
        self.var_status.set(tr("{0} port terdeteksi.").format(len(daftar)))

    def pantau_port(self):
        """Deteksi otomatis saat board dicolok atau dicabut."""
        self.refresh_port(diam=True)
        self.after(1500, self.pantau_port)

    # =====================================================================
    # MENJALANKAN PERINTAH
    # =====================================================================
    def cetak(self, teks, tag=None):
        teks = E.sensor_sandi(teks)
        if tag:
            self.out.insert("end", teks, tag)
        else:
            for baris in teks.splitlines(True):
                low = baris.lower()
                if re.search(r"\berror\b|fatal error|undefined reference|was not declared|^failed:|\bfailed\b", low):
                    jenis = "galat"
                elif "warning:" in low:
                    jenis = "peringatan"
                elif re.match(r"\s*(sketch uses|global variables|writing at|wrote |hash of data|leaving|hard resetting|"
                              r"used library|used platform|connecting|project build complete|total image size|"
                              r"flash(ing)? done|done\b)", low):
                    jenis = "info"
                else:
                    jenis = None
                self.out.insert("end", baris, jenis or ())
        self.out.see("end")

    def atur_sibuk(self, sibuk):
        self.btn_stop.atur_mati(not sibuk)
        for b in (self.btn_compile, self.btn_upload, self.btn_jalan):
            b.atur_mati(sibuk)

    def jalankan(self, cmd, selesai=None, akhir=None, cwd=None, tampil=None):
        """Jalankan perintah di thread terpisah. selesai: dipanggil jika sukses; akhir: selalu dipanggil
        (kecuali dihentikan pengguna untuk 'selesai')."""
        if self.proses and self.proses.aktif:
            messagebox.showinfo("APD", tr("Masih ada proses yang berjalan. Klik Stop dulu."))
            return False
        self.tampil_tab("output")
        self.cetak("\n$ " + (tampil or " ".join(cmd)) + "\n", "perintah")
        pr = E.Proses(cmd, cwd=cwd, env=self.env())
        keluaran = self._keluaran = []
        di = self.di_utama
        try:
            pr.mulai(lambda s: di(lambda: (keluaran.append(s), self.cetak(s))),
                     lambda k: di(lambda: self.proses_selesai(pr, k, selesai, akhir)))
        except OSError as e:
            self.cetak(tr("Tidak bisa menjalankan perintah: {0}\nCek Pengaturan > Diagnosa untuk melihat program apa yang belum ditemukan.\n").format(e), "galat")
            return False
        self.proses = pr
        self.atur_sibuk(True)
        self.var_status.set(tr("Berjalan..."))
        return True

    def proses_selesai(self, pr, kode, selesai, akhir):
        if self.proses is pr:
            self.proses = None
        self.atur_sibuk(False)
        if pr.diminta_berhenti:
            self.cetak(tr("\n[dihentikan]\n"), "peringatan")
            self.var_status.set(tr("Dihentikan."))
        else:
            self.cetak(tr("\n[selesai, kode {0}]\n").format(kode), "info" if kode == 0 else "galat")
            self.var_status.set(tr("Selesai.") if kode == 0 else tr("Gagal (kode {0}).").format(kode))
            if kode != 0:
                saran = E.petunjuk_ota("".join(getattr(self, "_keluaran", [])))
                if saran:
                    self.cetak(saran + "\n", "peringatan")
            if kode == 0:
                self.cetak_ukuran()
            if kode == 0 and selesai:
                selesai()
        if akhir:
            akhir()

    def cetak_ukuran(self):
        nama = {"program": tr("Ukuran program"), "ram": tr("RAM variabel global")}
        for jenis, pakai, maks in E.ringkas_ukuran("".join(getattr(self, "_keluaran", []))):
            self.cetak(tr("{0}: {1} dari {2} ({3}%)\n").format(
                nama[jenis], E.ukuran(pakai), E.ukuran(maks), round(pakai * 100 / maks, 1)), "info")

    def stop(self):
        pr = self.proses
        if pr:
            threading.Thread(target=pr.hentikan, daemon=True).start()

    def loncat_ke_galat(self, e):
        """Klik dua kali pada baris error di Output: loncat ke baris itu di editor."""
        baris = self.out.get("current linestart", "current lineend")
        m = re.search(r"([^\s:]+\.(?:ino|cpp|c|cc|hpp|h)):(\d+)(?::\d+)?", baris)
        if not m:
            return
        nama = os.path.basename(m.group(1))
        ed = None
        if os.path.isabs(m.group(1)) and os.path.isfile(m.group(1)):
            ed = self.buka_tab(m.group(1))
        if ed is None:
            ed = next((x for x in self.semua_editor() if x.path and os.path.basename(x.path) == nama), None)
        if ed is None and self.file:
            p = os.path.join(os.path.dirname(self.file), nama)
            if os.path.isfile(p):
                ed = self.buka_tab(p)
        if ed:
            self.nb_edit.select(ed)
            ed.loncat(int(m.group(2)))

    # =====================================================================
    # AKSI SKETCH
    # =====================================================================
    def siap_proyek(self):
        if not self.file:
            messagebox.showinfo("APD", tr("Belum ada proyek. Pakai Sketch baru, Buka sketch, atau proyek ESP-IDF."))
            return False
        return self.simpan_file()

    def kurang_arduino(self):
        messagebox.showwarning(
            "APD",
            tr("arduino-cli tidak ditemukan.\n\nPasang arduino-cli, atau isi lokasinya di Pengaturan.\n"
            "Pengaturan > Diagnosa menunjukkan apa saja yang sudah dan belum ada."))

    def compile(self, selesai=None):
        if not self.siap_proyek():
            return
        self.simpan_cfg()
        if self.mode_idf:
            self.idf_jalankan(["build"], selesai)
            return
        if not self.ac.ada():
            self.kurang_arduino()
            return
        cmd = self.ac.compile(self.fqbn_penuh(), os.path.dirname(self.file),
                              verbose=self.cfg["verbose_compile"], warnings=self.cfg["warnings"])
        self.jalankan(cmd, selesai)

    def upload(self, buka_monitor=False):
        """Compile (kalau perlu) lalu kirim ke board. Arduino: 'compile --upload'; ESP-IDF: 'flash'."""
        if not self.siap_proyek():
            return
        port = self.var_port.get().strip()
        if not port:
            messagebox.showwarning("APD", tr("Pilih port dulu (ikon refresh di kanan atas)."))
            return
        self.simpan_cfg()
        if not self.mode_idf and not self.ac.ada():
            self.kurang_arduino()
            return
        if E.alamat_jaringan(port):
            self.upload_ota(port)
            return
        # Port harus bebas: tutup serial monitor dulu, nyalakan lagi setelah upload
        ulang = self.monitor.aktif() or buka_monitor
        if self.monitor.aktif():
            self.monitor.berhenti()
        akhir = (lambda: self.after(1500, lambda: self._setelah_upload(buka_monitor))) if ulang else None
        if self.mode_idf:
            self.idf_jalankan(E.idf_args_flash(port, self.cfg["idf_baud"]), akhir=akhir)
        else:
            cmd = self.ac.compile(self.fqbn_penuh(), os.path.dirname(self.file),
                                  verbose=self.cfg["verbose_compile"] or self.cfg["verbose_upload"],
                                  warnings=self.cfg["warnings"], port=port)
            self.jalankan(cmd, akhir=akhir)

    def upload_ota(self, alamat):
        """Upload lewat WiFi. Kata sandi hanya disimpan di memori, tidak ditulis ke file atau layar."""
        if self.mode_idf:
            messagebox.showinfo("APD", tr("OTA baru tersedia untuk sketch Arduino."))
            return
        sandi = getattr(self, "sandi_ota", None)
        if sandi is None:
            sandi = simpledialog.askstring("APD", tr("Kata sandi OTA:"), show="*", parent=self)
            if sandi is None:
                return
        self.sandi_ota = None  # diingat lagi hanya kalau upload berhasil
        fqbn, folder = self.fqbn_penuh(), os.path.dirname(self.file)
        verbose = self.cfg["verbose_compile"] or self.cfg["verbose_upload"]
        cmd = self.ac.compile(fqbn, folder, verbose=verbose, warnings=self.cfg["warnings"])
        kirim = self.ac.upload_ota(fqbn, folder, alamat, sandi, verbose=self.cfg["verbose_upload"])
        tampil = " ".join("password=***" if a.startswith("password=") else a for a in kirim)
        self.jalankan(cmd, selesai=lambda: self.jalankan(
            kirim, selesai=lambda: setattr(self, "sandi_ota", sandi), tampil=tampil))

    def _setelah_upload(self, tampil_monitor=False):
        self.refresh_port()  # ESP32-S3 (USB native) sering berpindah port setelah di-flash
        pindah = tampil_monitor or self.nb.index(self.nb.select()) == 1
        self.after(500, lambda: self.monitor.mulai(pindah))

    def compile_upload(self):
        """Tombol 'Jalankan': upload lalu langsung buka Serial Monitor."""
        self.upload(buka_monitor=True)

    def buka_monitor(self):
        self.tampil_tab("monitor")
        if not self.monitor.aktif():
            self.monitor.mulai()

    # =====================================================================
    # ESP-IDF
    # =====================================================================
    def idf_siap(self):
        if not self.mode_idf:
            messagebox.showinfo("APD", tr("Buka atau buat proyek ESP-IDF dulu (panel ESP-IDF di samping)."))
            return False
        if not self.idf_path:
            messagebox.showwarning(
                "APD", tr("ESP-IDF belum ditemukan.\nPilih folder ESP-IDF (yang berisi export.sh) di panel ESP-IDF."))
            return False
        return True

    def idf_jalankan(self, args, selesai=None, akhir=None):
        if not self.idf_siap():
            return False
        try:
            cmd = E.cmd_idf(self.idf_path, args)
        except NotImplementedError as e:
            messagebox.showinfo("APD", str(e))
            return False
        return self.jalankan(cmd, selesai, akhir, cwd=self.proyek_idf, tampil="idf.py " + " ".join(args))

    def idf_set_target(self, chip):
        if not self.idf_siap():
            return
        if not messagebox.askyesno("APD", tr("Ganti target ke {0}?\nKonfigurasi build lama akan dibersihkan.").format(chip)):
            return
        self.cfg["idf_target"] = chip
        self.simpan_cfg()
        self.idf_jalankan(["set-target", chip], akhir=self.perbarui_info)

    def idf_menuconfig(self):
        if not self.idf_siap():
            return
        if not self.simpan_file():
            return
        p = E.buka_di_terminal(self.idf_path, self.proyek_idf, ["menuconfig"], env=self.env())
        if p is None:
            messagebox.showinfo("APD", tr("Tidak ada aplikasi terminal yang ditemukan untuk membuka menuconfig.\n"
                                       "Pasang salah satu: sudo apt install xterm"))
        else:
            self.var_status.set(tr("menuconfig dibuka di jendela terminal. Setelah selesai, kembali ke sini."))

    def idf_bersihkan(self):
        if self.idf_siap() and messagebox.askyesno("APD", tr("Hapus semua hasil build (fullclean)?")):
            self.idf_jalankan(["fullclean"])

    def idf_hapus_flash(self):
        port = self.var_port.get().strip()
        if not self.idf_siap():
            return
        if not port:
            messagebox.showwarning("APD", tr("Pilih port dulu."))
            return
        if messagebox.askyesno("APD", tr("Hapus SELURUH isi flash di {0}?").format(port)):
            if self.monitor.aktif():
                self.monitor.berhenti()
            self.idf_jalankan(["-p", port, "erase-flash"])

    def pilih_folder_idf(self):
        awal = self.idf_path or os.path.join(os.path.expanduser("~"), "esp")
        if not os.path.isdir(awal):
            awal = os.path.expanduser("~")
        folder = self.dialog_native("folder", tr("Pilih folder ESP-IDF (berisi export.sh)"), awal)
        if not folder:
            return
        if not E._idf_valid(folder):
            messagebox.showerror("APD", tr("Folder ini bukan instalasi ESP-IDF\n(harus ada export.sh dan tools/idf.py)."))
            return
        self.cfg["idf_path"] = folder
        self.idf_path = folder
        self.simpan_cfg()
        self.panel["idf"].segarkan()

    def pasang_idf_ui(self):
        if self.idf_path:
            messagebox.showinfo("APD", tr("ESP-IDF sudah terpasang di:\n{0}").format(self.idf_path))
            return
        Penyiap(self, SU.deteksi_sistem(), [SU.langkah_idf(bawaan=True)], manual=True)

    def buka_proyek_idf(self):
        if not self.boleh_tutup_file():
            return
        folder = self.dialog_native("folder", tr("Buka proyek ESP-IDF (folder berisi CMakeLists.txt)"), self.folder_awal())
        if not folder:
            return
        if not E.adalah_proyek_idf(folder):
            messagebox.showerror("APD", tr("Folder ini bukan proyek ESP-IDF.\n"
                                        "CMakeLists.txt di folder ini harus memuat project.cmake."))
            return
        utama = E.file_utama_proyek(folder)
        if not utama:
            messagebox.showerror("APD", tr("Tidak ada file kode di folder main/."))
            return
        self.cfg["folder_induk"] = os.path.dirname(folder)
        self.muat_file(utama)

    def proyek_idf_baru(self):
        if not self.boleh_tutup_file():
            return
        nama = self.tanya(tr("Proyek ESP-IDF baru"), tr("Nama proyek (huruf, angka, _ atau -):"))
        if not nama:
            return
        induk = self.dialog_native("folder", tr("Simpan proyek baru di folder mana?"), self.folder_awal())
        if not induk:
            return
        try:
            utama = E.buat_proyek_idf(induk, nama.strip())
        except (ValueError, FileExistsError, OSError) as e:
            messagebox.showerror("APD", tr("Tidak bisa membuat proyek:\n{0}").format(e))
            return
        self.cfg["folder_induk"] = induk
        self.muat_file(utama)

    # =====================================================================
    # DIAGNOSA
    # =====================================================================
    def dialog_diagnosa(self):
        t = self.t
        win = tk.Toplevel(self)
        win.title(tr("Diagnosa"))
        win.transient(self)
        win.configure(bg=t["bg"])
        win.geometry(f"640x360+{self.winfo_rootx() + 120}+{self.winfo_rooty() + 100}")
        ttk.Label(win, text=tr("Pemeriksaan lingkungan"), style="Judul.TLabel").pack(anchor="w", padx=16, pady=(14, 6))
        isi = ttk.Frame(win)
        isi.pack(fill="both", expand=True, padx=16)
        ttk.Label(isi, text=tr("Memeriksa..."), style="Redup.TLabel").pack(anchor="w")

        def tampil(hasil):
            for w in isi.winfo_children():
                w.destroy()
            for nama, baik, ket in hasil:
                baris = ttk.Frame(isi)
                baris.pack(fill="x", pady=3)
                tk.Label(baris, text="✔" if baik else "✘", width=2, bg=t["bg"],
                         fg=t["info"] if baik else t["galat"], font=("Sans", 12, "bold")).pack(side="left")
                ttk.Label(baris, text=nama, style="Tebal.TLabel", width=26).pack(side="left")
                ttk.Label(baris, text=ket, wraplength=380, justify="left").pack(side="left", fill="x", expand=True)

        def kerja():
            hasil = E.diagnosa(self.cfg)
            self.di_utama(lambda: tampil(hasil))
        threading.Thread(target=kerja, daemon=True).start()
        ttk.Button(win, text=tr("Tutup"), command=win.destroy).pack(side="bottom", pady=12)

    def buka_dari_argumen(self, arg):
        """Buka file atau folder yang diberikan lewat baris perintah (apd <jalur>)."""
        arg = os.path.abspath(os.path.expanduser(arg))
        if os.path.isdir(arg):
            if E.adalah_proyek_idf(arg):
                utama = E.file_utama_proyek(arg)
            else:
                utama = os.path.join(arg, os.path.basename(arg) + ".ino")
            if utama and os.path.isfile(utama):
                self.buka_path(utama)
            else:
                messagebox.showinfo("APD", tr("Folder ini bukan sketch Arduino maupun proyek ESP-IDF."))
        elif os.path.isfile(arg):
            self.buka_path(arg)

    def tutup(self):
        if not self.boleh_tutup_file():
            return
        self.stop()
        self.monitor.berhenti()
        self.simpan_cfg()
        self.destroy()


def main():
    app = APD()
    if len(sys.argv) > 1:  # dibuka dari file manager / baris perintah: apd <file atau folder>
        app.after(300, lambda: app.buka_dari_argumen(sys.argv[1]))
    app.mainloop()


if __name__ == "__main__":
    main()
