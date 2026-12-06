#!/usr/bin/env python3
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

Mesin (menjalankan perintah, konfigurasi, serial) ada di apd_engine.py.

Jalankan:
    python3 apd_app.py        (atau 'apd' kalau sudah dipasang lewat paket .deb)
"""
import bisect
import json
import math
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import apd_engine as E  # noqa: E402
import apd_setup as SU  # noqa: E402
from apd_engine import muat_config, simpan_config  # noqa: E402

# Isi awal untuk sketch baru
TEMPLATE = """void setup() {
  // kode yang berjalan sekali saat board menyala
}

void loop() {
  // kode yang berjalan berulang-ulang
}
"""

# Board yang sering dipakai, ditampilkan di grup "Populer"
POPULER = [
    "esp32:esp32:esp32", "esp32:esp32:esp32s3", "esp32:esp32:esp32c3",
    "esp32:esp32:esp32s2", "esp32:esp32:esp32c6",
    "arduino:avr:uno", "arduino:avr:nano", "arduino:avr:mega",
]

BAUD = ["300", "1200", "2400", "4800", "9600", "19200", "38400", "57600",
        "74880", "115200", "230400", "250000", "500000", "1000000", "2000000"]

AKHIRAN = {
    "Tanpa akhiran": "",
    "Newline": "\n",
    "Carriage return": "\r",
    "Newline + Carriage return": "\r\n",
}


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


# =========================================================================
# EDITOR KODE
# =========================================================================
KUNCI = (r"\b(?:if|else|for|while|do|switch|case|default|break|continue|return|goto|sizeof|"
         r"typedef|struct|class|enum|union|namespace|template|typename|public|private|protected|"
         r"new|delete|const|static|volatile|extern|inline|virtual|override|try|catch|throw|"
         r"using|auto|constexpr|register|operator|this)\b")
TIPE = (r"\b(?:void|int|long|short|char|float|double|bool|boolean|byte|word|unsigned|signed|"
        r"size_t|String|uint8_t|uint16_t|uint32_t|uint64_t|int8_t|int16_t|int32_t|int64_t)\b")
KONST = (r"\b(?:HIGH|LOW|INPUT|OUTPUT|INPUT_PULLUP|INPUT_PULLDOWN|LED_BUILTIN|true|false|NULL|"
         r"nullptr|PI|LSBFIRST|MSBFIRST|RISING|FALLING|CHANGE)\b")
ARDUINO = (r"\b(?:setup|loop|pinMode|digitalWrite|digitalRead|analogRead|analogWrite|"
           r"analogReference|delay|delayMicroseconds|millis|micros|attachInterrupt|detachInterrupt|"
           r"map|constrain|min|max|abs|pow|sqrt|random|randomSeed|tone|noTone|pulseIn|shiftOut|"
           r"shiftIn|ledcSetup|ledcAttachPin|ledcAttach|ledcWrite|Serial|Serial1|Serial2|Wire|SPI|"
           r"WiFi|EEPROM|app_main|ESP_LOGI|ESP_LOGW|ESP_LOGE|ESP_LOGD|ESP_ERROR_CHECK|vTaskDelay|"
           r"xTaskCreate|xTaskCreatePinnedToCore|gpio_config|gpio_set_level|gpio_get_level|"
           r"gpio_set_direction|nvs_flash_init|esp_err_t|ESP_OK|pdMS_TO_TICKS)\b")

# Kata yang ditawarkan sebagai saran saat mengetik (ditambah kata dari file yang sedang dibuka)
KATA_SARAN = sorted(set((
    "if else for while do switch case default break continue return goto sizeof typedef struct "
    "class enum union namespace template typename public private protected new delete const static "
    "volatile extern inline virtual override try catch throw using auto constexpr register operator this "
    "void int long short char float double bool boolean byte word unsigned signed size_t String "
    "uint8_t uint16_t uint32_t uint64_t int8_t int16_t int32_t int64_t "
    "HIGH LOW INPUT OUTPUT INPUT_PULLUP INPUT_PULLDOWN LED_BUILTIN true false NULL nullptr "
    "LSBFIRST MSBFIRST RISING FALLING CHANGE "
    "setup loop pinMode digitalWrite digitalRead analogRead analogWrite analogReference delay "
    "delayMicroseconds millis micros attachInterrupt detachInterrupt map constrain min max abs pow "
    "sqrt random randomSeed tone noTone pulseIn shiftOut shiftIn ledcSetup ledcAttachPin ledcAttach "
    "ledcWrite Serial Serial1 Serial2 Wire SPI WiFi EEPROM "
    "begin end print println printf available read write flush "
    "include define ifdef ifndef endif pragma "
    "WiFiClient WiFiServer HTTPClient WebServer Preferences BluetoothSerial vTaskDelay xTaskCreate "
    "esp_restart sprintf snprintf strlen strcmp strcpy memcpy memset atoi atof toInt toFloat "
    "substring indexOf length trim "
    "app_main ESP_LOGI ESP_LOGW ESP_LOGE ESP_LOGD ESP_ERROR_CHECK esp_err_t ESP_OK vTaskDelay "
    "pdMS_TO_TICKS xTaskCreate xTaskCreatePinnedToCore gpio_config gpio_set_level gpio_get_level "
    "gpio_set_direction GPIO_MODE_OUTPUT GPIO_MODE_INPUT nvs_flash_init esp_wifi_init "
    "esp_event_loop_create_default esp_netif_init TickType_t portTICK_PERIOD_MS").split()))

# Pasangan otomatis saat mengetik
PASANGAN = {"(": ")", "[": "]", "{": "}", '"': '"', "'": "'"}

TAG_POLA = [
    ("angka", re.compile(r"\b(?:0[xX][0-9a-fA-F]+|0[bB][01]+|\d+\.?\d*(?:[eE][+-]?\d+)?[fFuUlL]*)\b")),
    ("panggil", re.compile(r"\b[A-Za-z_]\w*(?=\s*\()")),
    ("kunci", re.compile(KUNCI)),
    ("tipe", re.compile(TIPE)),
    ("konstanta", re.compile(KONST)),
    ("arduino", re.compile(ARDUINO)),
    ("preproc", re.compile(r"^[ \t]*#[ \t]*\w+(?:[ \t]*<[^>\n]*>)?", re.M)),
]
# String dan komentar dicari bersama, dari kiri ke kanan, supaya "http://x" tidak dianggap komentar
POLA_SK = re.compile(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|//[^\n]*|/\*[\s\S]*?(?:\*/|\Z)')
SEMUA_TAG = ["angka", "panggil", "kunci", "tipe", "konstanta", "arduino", "preproc", "string", "komentar"]
TOMBOL_NAVIGASI = {"Left", "Right", "Up", "Down", "Home", "End", "Prior", "Next", "Shift_L", "Shift_R",
                   "Control_L", "Control_R", "Alt_L", "Alt_R", "Caps_Lock", "Escape"}


def pilih_font(daftar, ukuran, **kw):
    ada = set(tkfont.families())
    for nama in daftar:
        if nama in ada:
            return tkfont.Font(family=nama, size=ukuran, **kw)
    return tkfont.Font(size=ukuran, **kw)


class Editor(tk.Frame):
    def __init__(self, master, app, path=None):
        super().__init__(master)
        self.app = app
        self.path = path         # file yang dibuka di tab ini (None = tab kosong)
        self.t = app.t
        self.job_warna = None
        self.kata_dok = set()    # kata-kata dari isi file, untuk saran otomatis
        self.pop = None          # jendela saran kata
        self.pop_list = None
        self.abaikan_tutup = 0.0
        self.font = pilih_font(("DejaVu Sans Mono", "Liberation Mono", "Monospace"), app.cfg["font"])

        self.gutter = tk.Canvas(self, width=48, highlightthickness=0, bd=0)
        self.teks = tk.Text(self, wrap="none", undo=True, maxundo=-1, bd=0, highlightthickness=0,
                            padx=8, pady=4, insertwidth=2, font=self.font, selectborderwidth=0)
        self.sy = ttk.Scrollbar(self, orient="vertical", command=self.teks.yview)
        self.sx = ttk.Scrollbar(self, orient="horizontal", command=self.teks.xview)
        self.teks.configure(yscrollcommand=self._gulir_y, xscrollcommand=self.sx.set)

        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        self.gutter.grid(row=0, column=0, sticky="ns")
        self.teks.grid(row=0, column=1, sticky="nsew")
        self.sy.grid(row=0, column=2, sticky="ns")
        self.sx.grid(row=1, column=1, sticky="ew")

        # Urutan pembuatan tag = urutan prioritas (yang belakangan menang)
        self.teks.tag_configure("baris")
        for tag in SEMUA_TAG:
            self.teks.tag_configure(tag)
        self.teks.tag_configure("cocok")

        self._buat_bar_cari()

        t = self.teks
        t.bind("<KeyRelease>", self._tombol_lepas)
        t.bind("<ButtonRelease-1>", lambda e: self.tandai_baris())
        t.bind("<Configure>", lambda e: self.gambar_gutter())
        for ev in ("<<Paste>>", "<<Cut>>", "<<Undo>>", "<<Redo>>"):
            t.bind(ev, lambda e: self.jadwal_warna(), add="+")
        t.bind("<Return>", self._enter)
        t.bind("<Tab>", self._tab)
        t.bind("<ISO_Left_Tab>", self._shift_tab)
        t.bind("<Shift-Tab>", self._shift_tab)
        t.bind("<Control-slash>", self._komentar)
        t.bind("<Control-a>", self._pilih_semua)
        t.bind("<Control-y>", self._ulang)
        t.bind("<Control-f>", lambda e: self.tampil_cari())
        # Tanda kurung dan kutip otomatis berpasangan
        for buka, keysym in (("(", "parenleft"), ("[", "bracketleft"), ("{", "braceleft"),
                             ('"', "quotedbl"), ("'", "apostrophe")):
            t.bind(f"<{keysym}>", self._pasang(buka))
        for tutup, keysym in ((")", "parenright"), ("]", "bracketright"), ("}", "braceright")):
            t.bind(f"<{keysym}>", self._tutup(tutup))
        t.bind("<BackSpace>", self._hapus_pasangan)
        # Saran kata (autocomplete)
        t.bind("<Control-space>", lambda e: (self.saran(paksa=True), "break")[1])
        t.bind("<Down>", self._saran_bawah)
        t.bind("<Up>", self._saran_atas)
        t.bind("<Escape>", self._saran_esc)
        t.bind("<FocusOut>", lambda e: self.tutup_saran())
        t.bind("<ButtonPress-1>", lambda e: self.tutup_saran(), add="+")
        # Pengeditan baris
        t.bind("<Control-d>", self._duplikat_baris)
        t.bind("<Alt-Up>", lambda e: self._pindah_baris(-1))
        t.bind("<Alt-Down>", lambda e: self._pindah_baris(1))
        # Pintasan aplikasi harus mengalahkan pintasan bawaan Text (gaya emacs)
        for tombol, fungsi in (("o", app.buka), ("n", app.baru), ("s", app.simpan_file),
                               ("r", app.compile), ("u", app.upload), ("w", app.tutup_tab),
                               ("N", app.file_baru)):
            t.bind(f"<Control-{tombol}>", lambda e, f=fungsi: (f(), "break")[1])
        t.bind("<Control-Shift-N>", lambda e: (app.file_baru(), "break")[1])

        self.terapkan(app.t, app.cfg["font"])

    # ---------- tema ----------
    def terapkan(self, t, ukuran):
        self.t = t
        self.font.configure(size=ukuran)
        self.teks.configure(bg=t["edit_bg"], fg=t["edit_fg"], insertbackground=t["edit_fg"],
                            selectbackground=t["pilih"], selectforeground=t["edit_fg"],
                            inactiveselectbackground=t["pilih"],
                            tabs=(self.font.measure("  "),))
        self.gutter.configure(bg=t["gutter"])
        for tag in SEMUA_TAG:
            self.teks.tag_configure(tag, foreground=t["sint"][tag])
        self.teks.tag_configure("baris", background=t["baris"])
        self.teks.tag_configure("cocok", background=t["aksen"], foreground="#ffffff")
        self.teks.tag_raise("sel")
        self.gambar_gutter()

    # ---------- isi ----------
    def ambil(self):
        return self.teks.get("1.0", "end-1c")

    def isi(self, teks):
        self.teks.delete("1.0", "end")
        self.teks.insert("1.0", teks)
        self.teks.edit_reset()
        self.teks.edit_modified(False)
        self.teks.mark_set("insert", "1.0")
        self.warnai_sintaks()
        self.tandai_baris()

    def loncat(self, baris):
        idx = f"{baris}.0"
        self.teks.mark_set("insert", idx)
        self.teks.see(idx)
        self.teks.tag_remove("sel", "1.0", "end")
        self.teks.tag_add("sel", idx, f"{baris}.0 lineend")
        self.teks.focus_set()
        self.tandai_baris()

    # ---------- nomor baris ----------
    def _gulir_y(self, a, b):
        self.sy.set(a, b)
        self.gambar_gutter()

    def gambar_gutter(self):
        t, g = self.teks, self.gutter
        g.delete("all")
        total = int(t.index("end-1c").split(".")[0])
        lebar = max(3, len(str(total))) * self.font.measure("0") + 22
        g.configure(width=lebar)
        sekarang = int(t.index("insert").split(".")[0])
        i = t.index("@0,0")
        while True:
            d = t.dlineinfo(i)
            if d is None:
                break
            nomor = int(i.split(".")[0])
            warna = self.t["aksen"] if nomor == sekarang else self.t["gutter_fg"]
            g.create_text(lebar - 10, d[1] + d[3] / 2, anchor="e", text=str(nomor),
                          fill=warna, font=self.font)
            i = t.index(f"{i}+1line")
            if int(i.split(".")[0]) == nomor:  # sudah di baris terakhir
                break

    def tandai_baris(self):
        t = self.teks
        t.tag_remove("baris", "1.0", "end")
        t.tag_add("baris", "insert linestart", "insert lineend+1c")
        self.gambar_gutter()

    # ---------- warna sintaks ----------
    def _tombol_lepas(self, e):
        self.tandai_baris()
        if e.keysym not in TOMBOL_NAVIGASI:
            self.jadwal_warna()
        # saran kata: muncul saat mengetik huruf/angka/garis bawah atau menghapus
        if (len(e.keysym) == 1 and (e.keysym.isalnum() or e.keysym == "_")) or e.keysym == "BackSpace":
            self.saran()
        elif e.keysym not in ("Up", "Down", "Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R"):
            if time.time() >= self.abaikan_tutup:
                self.tutup_saran()

    def jadwal_warna(self):
        if self.job_warna:
            self.after_cancel(self.job_warna)
        self.job_warna = self.after(250, self.warnai_sintaks)

    def warnai_sintaks(self):
        self.job_warna = None
        t = self.teks
        isi = t.get("1.0", "end-1c")
        for tag in SEMUA_TAG:
            t.tag_remove(tag, "1.0", "end")
        awal = [0]
        for m in re.finditer("\n", isi):
            awal.append(m.end())

        def idx(o):
            baris = bisect.bisect_right(awal, o) - 1
            return f"{baris + 1}.{o - awal[baris]}"

        hasil = {tag: [] for tag in SEMUA_TAG}
        for tag, rx in TAG_POLA:
            for m in rx.finditer(isi):
                hasil[tag] += [idx(m.start()), idx(m.end())]
        for m in POLA_SK.finditer(isi):
            tag = "string" if m.group(0)[0] in "\"'" else "komentar"
            hasil[tag] += [idx(m.start()), idx(m.end())]
        for tag, rentang in hasil.items():
            for i in range(0, len(rentang), 1000):
                t.tag_add(tag, *rentang[i:i + 1000])
        self.kata_dok = set(re.findall(r"[A-Za-z_]\w{2,}", isi))
        self.gambar_gutter()

    # ---------- perilaku mengetik ----------
    def _enter(self, _e):
        if self.pop:
            self.terima_saran()
            return "break"
        t = self.teks
        if t.tag_ranges("sel"):
            t.delete("sel.first", "sel.last")
        baris = t.get("insert linestart", "insert")
        indent = re.match(r"[ \t]*", baris).group(0)
        antara_kurawal = baris.endswith("{") and t.get("insert", "insert+1c") == "}"
        if baris.rstrip().endswith("{"):
            indent_dalam = indent + "  "
        else:
            indent_dalam = indent
        if antara_kurawal:
            # {|}  menjadi tiga baris, kursor di tengah
            t.insert("insert", "\n" + indent_dalam + "\n" + indent)
            t.mark_set("insert", f"insert-{1 + len(indent)}c")
        else:
            t.insert("insert", "\n" + indent_dalam)
        t.see("insert")
        self.jadwal_warna()
        return "break"

    # ---------- pasangan otomatis ----------
    def _pasang(self, tanda):
        tutup = PASANGAN[tanda]

        def handler(_e):
            t = self.teks
            self.tutup_saran()
            if t.tag_ranges("sel"):
                # ada teks terpilih: bungkus dengan tanda
                a, b = t.index("sel.first"), t.index("sel.last")
                isi = t.get(a, b)
                t.delete(a, b)
                t.insert(a, tanda + isi + tutup)
                t.tag_remove("sel", "1.0", "end")
                t.tag_add("sel", f"{a}+1c", f"{a}+{1 + len(isi)}c")
                t.mark_set("insert", f"{a}+{1 + len(isi)}c")
                self.jadwal_warna()
                return "break"
            depan = t.get("insert", "insert+1c")
            belakang = t.get("insert-1c", "insert")
            if tanda in "\"'":
                if depan == tanda:  # sudah ada penutup di depan: lewati saja
                    t.mark_set("insert", "insert+1c")
                    return "break"
                if belakang.isalnum() or belakang in ("_", "\\", tanda):
                    return None  # mis. don't, atau kutip penutup: ketik biasa
                if depan.isalnum() or depan == "_":
                    return None
            elif depan.isalnum() or depan == "_":
                return None  # jangan menyambar kata di depan kursor
            t.insert("insert", tanda + tutup)
            t.mark_set("insert", "insert-1c")
            self.jadwal_warna()
            return "break"
        return handler

    def _tutup(self, tanda):
        def handler(_e):
            t = self.teks
            self.tutup_saran()
            if not t.tag_ranges("sel") and t.get("insert", "insert+1c") == tanda:
                t.mark_set("insert", "insert+1c")  # lewati penutup yang sudah ada
                return "break"
            if tanda == "}":
                sebelum = t.get("insert linestart", "insert")
                if sebelum and not sebelum.strip() and sebelum.endswith("  "):
                    t.delete("insert-2c", "insert")  # rapikan indent saat menutup blok
            return None
        return handler

    def _hapus_pasangan(self, _e):
        t = self.teks
        self.tutup_saran()
        if t.tag_ranges("sel"):
            return None
        kiri = t.get("insert-1c", "insert")
        kanan = t.get("insert", "insert+1c")
        if kiri and PASANGAN.get(kiri) == kanan:
            t.delete("insert-1c", "insert+1c")  # hapus kedua tanda sekaligus
            self.jadwal_warna()
            return "break"
        return None

    # ---------- saran kata ----------
    def _kata_di_kursor(self):
        baris = self.teks.get("insert linestart", "insert")
        m = re.search(r"[A-Za-z_]\w*$", baris)
        return m.group(0) if m else ""

    def saran(self, paksa=False):
        kata = self._kata_di_kursor()
        if len(kata) < (1 if paksa else 2):
            self.tutup_saran()
            return
        rendah = kata.lower()
        kandidat = set(KATA_SARAN) | self.kata_dok
        cocok = sorted((k for k in kandidat if k.lower().startswith(rendah) and k != kata),
                       key=lambda k: (len(k), k.lower()))[:12]
        if not cocok:
            self.tutup_saran()
            return
        if paksa:
            self.abaikan_tutup = time.time() + 0.5
        self.tampil_saran(cocok)

    def tampil_saran(self, daftar):
        t = self.teks
        box = t.bbox("insert")
        if not box:
            return
        if not self.pop:
            self.pop = tk.Toplevel(self)
            self.pop.overrideredirect(True)
            self.pop_list = tk.Listbox(self.pop, bd=1, relief="solid", highlightthickness=0,
                                       activestyle="none", exportselection=False, font=self.font)
            self.pop_list.pack()
            self.pop_list.bind("<Double-Button-1>", lambda e: self.terima_saran())
        tm = self.t
        self.pop_list.configure(bg=tm["edit_bg"], fg=tm["edit_fg"], selectbackground=tm["aksen"],
                                selectforeground="#ffffff", height=min(len(daftar), 8),
                                width=max(14, max(len(k) for k in daftar) + 2))
        self.pop_list.delete(0, "end")
        for k in daftar:
            self.pop_list.insert("end", k)
        self.pop_list.selection_set(0)
        x = t.winfo_rootx() + box[0]
        y = t.winfo_rooty() + box[1] + box[3] + 2
        self.pop.geometry(f"+{x}+{y}")

    def tutup_saran(self):
        if self.pop:
            self.pop.destroy()
            self.pop = None
            self.pop_list = None

    def terima_saran(self):
        if not self.pop:
            return
        pilihan = self.pop_list.curselection()
        if pilihan:
            kata = self.pop_list.get(pilihan[0])
            sekarang = self._kata_di_kursor()
            t = self.teks
            t.delete(f"insert-{len(sekarang)}c", "insert")
            t.insert("insert", kata)
            self.jadwal_warna()
        self.tutup_saran()

    def _geser_saran(self, arah):
        n = self.pop_list.size()
        pilihan = self.pop_list.curselection()
        i = (pilihan[0] if pilihan else 0) + arah
        i = max(0, min(n - 1, i))
        self.pop_list.selection_clear(0, "end")
        self.pop_list.selection_set(i)
        self.pop_list.see(i)

    def _saran_bawah(self, _e):
        if self.pop:
            self._geser_saran(1)
            return "break"
        return None

    def _saran_atas(self, _e):
        if self.pop:
            self._geser_saran(-1)
            return "break"
        return None

    def _saran_esc(self, _e):
        if self.pop:
            self.tutup_saran()
            return "break"
        return None

    # ---------- pengeditan baris ----------
    def _duplikat_baris(self, _e):
        t = self.teks
        a, b = self._baris_terpilih()
        isi = t.get(f"{a}.0", f"{b}.0 lineend")
        t.insert(f"{b}.0 lineend", "\n" + isi)
        self.jadwal_warna()
        return "break"

    def _pindah_baris(self, arah):
        t = self.teks
        a, b = self._baris_terpilih()
        total = int(t.index("end-1c").split(".")[0])
        if arah < 0 and a > 1:
            atas = t.get(f"{a - 1}.0", f"{a - 1}.0 lineend")
            t.delete(f"{a - 1}.0", f"{a}.0")
            t.insert(f"{b - 1}.0 lineend", "\n" + atas)
            baru_a, baru_b = a - 1, b - 1
        elif arah > 0 and b < total:
            bawah = t.get(f"{b + 1}.0", f"{b + 1}.0 lineend")
            t.delete(f"{b}.0 lineend", f"{b + 1}.0 lineend")
            t.insert(f"{a}.0", bawah + "\n")
            baru_a, baru_b = a + 1, b + 1
        else:
            return "break"
        t.tag_remove("sel", "1.0", "end")
        t.tag_add("sel", f"{baru_a}.0", f"{baru_b}.0 lineend")
        t.mark_set("insert", f"{baru_b}.0 lineend")
        self.jadwal_warna()
        self.tandai_baris()
        return "break"

    def _baris_terpilih(self):
        t = self.teks
        if t.tag_ranges("sel"):
            a = int(t.index("sel.first").split(".")[0])
            b = int(t.index("sel.last").split(".")[0])
            if b > a and t.index("sel.last").endswith(".0"):
                b -= 1
        else:
            a = b = int(t.index("insert").split(".")[0])
        return a, b

    def _tab(self, _e):
        if self.pop:
            self.terima_saran()
            return "break"
        t = self.teks
        if t.tag_ranges("sel"):
            a, b = self._baris_terpilih()
            for n in range(a, b + 1):
                t.insert(f"{n}.0", "  ")
        else:
            t.insert("insert", "  ")
        self.jadwal_warna()
        return "break"

    def _shift_tab(self, _e):
        t = self.teks
        a, b = self._baris_terpilih()
        for n in range(a, b + 1):
            kepala = t.get(f"{n}.0", f"{n}.2")
            hapus = len(kepala) - len(kepala.lstrip(" "))
            if kepala.startswith("\t"):
                hapus = 1
            if hapus:
                t.delete(f"{n}.0", f"{n}.{hapus}")
        self.jadwal_warna()
        return "break"

    def _komentar(self, _e):
        t = self.teks
        a, b = self._baris_terpilih()
        baris = [t.get(f"{n}.0", f"{n}.0 lineend") for n in range(a, b + 1)]
        isi = [x for x in baris if x.strip()]
        semua_komentar = bool(isi) and all(x.lstrip().startswith("//") for x in isi)
        for n, x in zip(range(a, b + 1), baris):
            if not x.strip():
                continue
            indent = len(x) - len(x.lstrip())
            if semua_komentar:
                sisa = x.lstrip()[2:]
                if sisa.startswith(" "):
                    sisa = sisa[1:]
                baru = x[:indent] + sisa
            else:
                baru = x[:indent] + "// " + x[indent:]
            t.delete(f"{n}.0", f"{n}.0 lineend")
            t.insert(f"{n}.0", baru)
        self.jadwal_warna()
        return "break"

    def _pilih_semua(self, _e):
        self.teks.tag_add("sel", "1.0", "end-1c")
        return "break"

    def _ulang(self, _e):
        try:
            self.teks.edit_redo()
        except tk.TclError:
            pass
        self.jadwal_warna()
        return "break"

    # ---------- cari ----------
    def _buat_bar_cari(self):
        self.bar_cari = ttk.Frame(self, padding=(8, 4))
        self.var_cari = tk.StringVar()
        ttk.Label(self.bar_cari, text="Cari:").pack(side="left")
        self.isian_cari = ttk.Entry(self.bar_cari, textvariable=self.var_cari, width=26)
        self.isian_cari.pack(side="left", padx=6)
        ttk.Button(self.bar_cari, text="Berikutnya", style="Lembut.TButton",
                   command=lambda: self.cari(True)).pack(side="left", padx=2)
        ttk.Button(self.bar_cari, text="Sebelumnya", style="Lembut.TButton",
                   command=lambda: self.cari(False)).pack(side="left", padx=2)
        ttk.Button(self.bar_cari, text="Tutup", style="Lembut.TButton",
                   command=self.tutup_cari).pack(side="right")
        self.isian_cari.bind("<Return>", lambda e: self.cari(True))
        self.isian_cari.bind("<Escape>", lambda e: self.tutup_cari())
        self.bar_cari.grid(row=2, column=0, columnspan=3, sticky="ew")
        self.bar_cari.grid_remove()

    def tampil_cari(self):
        self.bar_cari.grid()
        self.isian_cari.focus_set()
        self.isian_cari.select_range(0, "end")
        return "break"

    def tutup_cari(self):
        self.teks.tag_remove("cocok", "1.0", "end")
        self.bar_cari.grid_remove()
        self.teks.focus_set()

    def cari(self, maju=True):
        t = self.teks
        kata = self.var_cari.get()
        t.tag_remove("cocok", "1.0", "end")
        if not kata:
            return
        # tandai semua yang cocok
        pos = "1.0"
        for _ in range(3000):
            pos = t.search(kata, pos, stopindex="end", nocase=True)
            if not pos:
                break
            akhir = f"{pos}+{len(kata)}c"
            t.tag_add("cocok", pos, akhir)
            pos = akhir
        # loncat ke yang berikutnya / sebelumnya
        if maju:
            mulai = t.index("sel.last") if t.tag_ranges("sel") else t.index("insert")
            hasil = t.search(kata, mulai, stopindex="end", nocase=True) or \
                t.search(kata, "1.0", stopindex="end", nocase=True)
        else:
            mulai = t.index("sel.first") if t.tag_ranges("sel") else t.index("insert")
            hasil = t.search(kata, mulai, stopindex="1.0", backwards=True, nocase=True) or \
                t.search(kata, "end", stopindex="1.0", backwards=True, nocase=True)
        if hasil:
            akhir = f"{hasil}+{len(kata)}c"
            t.tag_remove("sel", "1.0", "end")
            t.tag_add("sel", hasil, akhir)
            t.mark_set("insert", akhir if maju else hasil)
            t.see(hasil)
            self.gambar_gutter()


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
        ttk.Label(self, text="Berkas", style="Judul.TLabel").pack(anchor="w")
        self.var_nama = tk.StringVar(value="(belum ada sketch)")
        self.var_lokasi = tk.StringVar()
        ttk.Label(self, textvariable=self.var_nama, style="Tebal.TLabel").pack(anchor="w", pady=(10, 0))
        ttk.Label(self, textvariable=self.var_lokasi, style="Redup.TLabel", wraplength=290).pack(anchor="w")
        for teks, cmd in (("Sketch baru...", app.baru), ("Buka sketch...", app.buka),
                          ("File baru di sketch...", app.file_baru),
                          ("Simpan semua", app.simpan_file),
                          ("Buka folder di file manager", app.buka_folder)):
            ttk.Button(self, text=teks, command=cmd, style="Lembut.TButton").pack(fill="x", pady=3)

        ttk.Label(self, text="File dalam proyek", style="Judul.TLabel").pack(anchor="w", pady=(14, 4))
        self.lb_file = self._buat_daftar(height=6)
        self.lb_file.bind("<Double-Button-1>", self.buka_file_sketch)
        self.file_sketch = []

        ttk.Label(self, text="Sketch terbaru", style="Judul.TLabel").pack(anchor="w", pady=(14, 4))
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
            self.var_nama.set(os.path.basename(self.app.proyek_idf) + "  (ESP-IDF)")
            self.var_lokasi.set(self.app.proyek_idf)
        elif f:
            self.var_nama.set(os.path.basename(f))
            self.var_lokasi.set(os.path.dirname(f))
        else:
            self.var_nama.set("(belum ada proyek)")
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
        ttk.Label(self, text="Pilih Board", style="Judul.TLabel").pack(anchor="w")
        self.var_cari = tk.StringVar()
        self.var_cari.trace_add("write", lambda *a: self.isi())
        ttk.Entry(self, textvariable=self.var_cari).pack(fill="x", pady=(8, 6))
        self.var_info = tk.StringVar(value="Memuat daftar board...")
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
        ttk.Button(baris, text="Pakai board ini", command=self.pilih).pack(side="left")
        ttk.Button(baris, text="Favorit", style="Lembut.TButton", command=self.favorit).pack(side="left", padx=6)
        ttk.Button(self, text="Konfigurasi board...", style="Lembut.TButton",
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
        self.var_info.set("Memuat daftar board...")
        self.app.json_bg(self.app.arduino("board", "listall", "--format", "json"), self._selesai_muat)

    def _selesai_muat(self, data, galat):
        self.memuat = False
        if galat or data is None:
            self.var_info.set("Gagal memuat board: " + (galat or ""))
            return
        hasil = E.parse_board_listall(data)
        self.daftar = hasil
        if not hasil:
            self.var_info.set("Belum ada board. Pasang core dulu di menu Core.")
        else:
            self.var_info.set(f"{len(hasil)} board. Ketik untuk mencari (mis. s3, c3, uno).")
        self.isi()
        self.app.perbarui_info()

    @staticmethod
    def _chip(nama):
        n = nama.lower().replace("-", "").replace(" ", "").replace("_", "")
        for c in ("esp32s3", "esp32s2", "esp32c3", "esp32c6", "esp32c2", "esp32h2", "esp32p4"):
            if c in n:
                return c.upper()
        return "ESP32 klasik / lainnya"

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
            g = t.insert("", "end", text=f"★  Favorit  ({len(fav)})", open=True, tags=("grup",))
            for b in fav:
                tambah(g, b)
        pop = [b for b in cocok if b["fqbn"] in POPULER]
        if pop:
            g = t.insert("", "end", text=f"Populer  ({len(pop)})", open=True, tags=("grup",))
            for b in pop:
                tambah(g, b)

        per_plat = {}
        for b in cocok:
            per_plat.setdefault((b["plat"], b["pid"]), []).append(b)
        for (nama_plat, pid), anggota in sorted(per_plat.items(), key=lambda x: x[0][0].lower()):
            g = t.insert("", "end", text=f"{nama_plat}  ({len(anggota)})", open=buka, tags=("grup",))
            if len(anggota) > 60 and not buka:
                sub = {}
                for b in anggota:
                    sub.setdefault(self._chip(b["nama"]), []).append(b)
                for nama_sub, isi_sub in sorted(sub.items()):
                    sg = t.insert(g, "end", text=f"{nama_sub}  ({len(isi_sub)})", open=False, tags=("subgrup",))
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
        judul = "Library" if jenis == "lib" else "Core (paket board)"
        ttk.Label(self, text=judul, style="Judul.TLabel").pack(anchor="w")

        mode = ttk.Frame(self)
        mode.pack(fill="x", pady=(8, 6))
        self.btn_terpasang = ttk.Button(mode, text="Terpasang", command=lambda: self.ganti_mode("terpasang"))
        self.btn_cari = ttk.Button(mode, text="Cari & Pasang", command=lambda: self.ganti_mode("cari"))
        self.btn_terpasang.pack(side="left", expand=True, fill="x", padx=(0, 3))
        self.btn_cari.pack(side="left", expand=True, fill="x", padx=(3, 0))

        self.baris_cari = ttk.Frame(self)
        self.var_cari = tk.StringVar()
        isian = ttk.Entry(self.baris_cari, textvariable=self.var_cari)
        isian.pack(side="left", fill="x", expand=True)
        isian.bind("<Return>", lambda e: self.cari())
        ttk.Button(self.baris_cari, text="Cari", command=self.cari).pack(side="left", padx=(6, 0))

        self.var_status = tk.StringVar()
        ttk.Label(self, textvariable=self.var_status, style="Redup.TLabel", wraplength=290).pack(anchor="w", pady=(4, 2))

        bingkai = ttk.Frame(self)
        bingkai.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(bingkai, columns=("versi", "info"), show="tree headings", selectmode="browse")
        self.tree.heading("#0", text="Nama")
        self.tree.heading("versi", text="Versi")
        self.tree.heading("info", text="Keterangan")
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
        ttk.Button(tombol, text="Pasang", command=self.pasang).pack(side="left")
        ttk.Button(tombol, text="Hapus", style="Lembut.TButton", command=self.hapus).pack(side="left", padx=6)
        ttk.Button(tombol, text="Muat ulang", style="Lembut.TButton", command=self.muat_ulang).pack(side="left")
        if jenis == "core":
            ttk.Button(self, text="Perbarui indeks core", style="Lembut.TButton",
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
            self.var_status.set("Ketik kata kunci lalu tekan Enter.")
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
        self.var_status.set("Memuat...")
        cmd = self.app.arduino("lib" if self.jenis == "lib" else "core", "list", "--format", "json")
        self.app.json_bg(cmd, self._hasil_terpasang)

    def cari(self):
        kata = self.var_cari.get().strip()
        if not kata:
            return
        self.var_status.set("Mencari...")
        cmd = self.app.arduino("lib" if self.jenis == "lib" else "core", "search", kata, "--format", "json")
        self.app.json_bg(cmd, self._hasil_cari)

    # ---------- hasil ----------
    def _hasil_terpasang(self, data, galat):
        if galat:
            self.var_status.set("Gagal: " + galat)
            return
        daftar = self._parse(data)
        self.tampilkan(daftar)
        self.var_status.set(f"{len(daftar)} terpasang.")

    def _hasil_cari(self, data, galat):
        if galat:
            self.var_status.set("Gagal: " + galat)
            return
        daftar = self._parse(data)
        self.tampilkan(daftar)
        self.var_status.set(f"{len(daftar)} hasil." if daftar else "Tidak ada hasil.")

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
            self.var_detail.set(f"{d['nama']} {d['versi']}\n{d['info']}")

    def _nama_terpilih(self):
        sel = self.tree.selection()
        if not sel or sel[0] not in self.baris:
            messagebox.showinfo("APD", "Pilih satu item dari daftar dulu.")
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
        if nama and messagebox.askyesno("APD", f"Hapus '{nama}'?"):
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
        ttk.Label(self, text="ESP-IDF", style="Judul.TLabel").pack(anchor="w")
        self.var_idf = tk.StringVar()
        ttk.Label(self, textvariable=self.var_idf, wraplength=300, justify="left").pack(anchor="w", pady=(6, 2))
        ttk.Button(self, text="Pilih folder ESP-IDF...", style="Lembut.TButton",
                   command=app.pilih_folder_idf).pack(fill="x", pady=3)

        ttk.Label(self, text="Proyek", style="Judul.TLabel").pack(anchor="w", pady=(14, 2))
        self.var_proyek = tk.StringVar()
        ttk.Label(self, textvariable=self.var_proyek, wraplength=300, justify="left").pack(anchor="w")
        ttk.Button(self, text="Buka proyek ESP-IDF...", style="Lembut.TButton",
                   command=app.buka_proyek_idf).pack(fill="x", pady=3)
        ttk.Button(self, text="Proyek ESP-IDF baru...", style="Lembut.TButton",
                   command=app.proyek_idf_baru).pack(fill="x", pady=3)

        ttk.Label(self, text="Chip target", style="Judul.TLabel").pack(anchor="w", pady=(14, 4))
        baris = ttk.Frame(self)
        baris.pack(fill="x")
        self.var_target = tk.StringVar(value=app.cfg.get("idf_target", "esp32"))
        ttk.Combobox(baris, textvariable=self.var_target, values=E.IDF_TARGET, state="readonly",
                     width=12).pack(side="left")
        ttk.Button(baris, text="Set target", command=lambda: app.idf_set_target(self.var_target.get())).pack(
            side="left", padx=6)

        ttk.Label(self, text="Aksi", style="Judul.TLabel").pack(anchor="w", pady=(14, 4))
        for teks, cmd in (("Build", app.compile), ("Flash", app.upload),
                          ("Flash + Monitor", app.compile_upload),
                          ("Konfigurasi (menuconfig)", app.idf_menuconfig),
                          ("Ukuran program (size)", lambda: app.idf_jalankan(["size"])),
                          ("Bersihkan build", app.idf_bersihkan),
                          ("Hapus isi flash", app.idf_hapus_flash)):
            ttk.Button(self, text=teks, command=cmd, style="Lembut.TButton").pack(fill="x", pady=2)

        baris2 = ttk.Frame(self)
        baris2.pack(fill="x", pady=(10, 0))
        ttk.Label(baris2, text="Baud flash:").pack(side="left")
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
            self.var_idf.set(f"✔ ESP-IDF ditemukan:\n{a.idf_path}")
        else:
            self.var_idf.set("✘ ESP-IDF belum ditemukan.\nPasang ESP-IDF (lihat docs.espressif.com) lalu pilih "
                             "foldernya di bawah (yang berisi export.sh).")
        if a.proyek_idf:
            target = E.target_proyek(a.proyek_idf)
            self.var_proyek.set(f"{os.path.basename(a.proyek_idf)}\n{a.proyek_idf}\n"
                                f"Target: {target or '(belum diatur, pilih chip lalu Set target)'}")
            if target in E.IDF_TARGET:
                self.var_target.set(target)
        else:
            self.var_proyek.set("Belum ada proyek ESP-IDF yang dibuka.")


class PanelMonitor(ttk.Frame):
    """Serial Monitor dua arah. Mesinnya ada di E.MonitorSerial (pyserial bila ada)."""

    def __init__(self, master, app):
        super().__init__(master, padding=(8, 6))
        self.app = app
        self.mon = None
        self.awal_baris = True

        atas = ttk.Frame(self)
        atas.pack(fill="x")
        ttk.Label(atas, text="Baudrate:").pack(side="left")
        self.var_baud = tk.StringVar(value=str(app.cfg["baud"]))
        kb = ttk.Combobox(atas, textvariable=self.var_baud, values=BAUD, width=9)
        kb.pack(side="left", padx=(4, 12))
        kb.bind("<<ComboboxSelected>>", self.baud_berubah)
        kb.bind("<Return>", self.baud_berubah)

        ttk.Label(atas, text="Akhiran baris:").pack(side="left")
        self.var_akhiran = tk.StringVar(value=app.cfg["akhiran"] if app.cfg["akhiran"] in AKHIRAN else "Newline")
        ka = ttk.Combobox(atas, textvariable=self.var_akhiran, values=list(AKHIRAN), width=24, state="readonly")
        ka.pack(side="left", padx=(4, 12))
        ka.bind("<<ComboboxSelected>>", lambda e: self._simpan())

        self.var_scroll = tk.BooleanVar(value=app.cfg["autoscroll"])
        self.var_ts = tk.BooleanVar(value=app.cfg["timestamp"])
        ttk.Checkbutton(atas, text="Autoscroll", variable=self.var_scroll, command=self._simpan).pack(side="left", padx=4)
        ttk.Checkbutton(atas, text="Timestamp", variable=self.var_ts, command=self._simpan).pack(side="left", padx=4)

        ttk.Button(atas, text="Bersihkan", style="Lembut.TButton", command=self.bersihkan).pack(side="right")
        self.btn_mulai = ttk.Button(atas, text="Mulai", command=self.alih)
        self.btn_mulai.pack(side="right", padx=6)

        tengah = ttk.Frame(self)
        tengah.pack(fill="both", expand=True, pady=6)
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
        ttk.Button(bawah, text="Kirim", command=self.kirim).pack(side="left", padx=(6, 0))
        self.riwayat = []
        self.idx_riwayat = 0

    def tema(self, t):
        self.teks.configure(bg=t["out_bg"], fg=t["out_fg"], insertbackground=t["out_fg"],
                            selectbackground=t["pilih"], selectforeground=t["out_fg"])
        self.teks.tag_configure("kirim", foreground=t["aksen"])
        self.teks.tag_configure("info", foreground=t["redup"])

    def _simpan(self):
        c = self.app.cfg
        c["akhiran"] = self.var_akhiran.get()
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
                self.cetak(f"-- baudrate diganti ke {baud} --\n", "info")
            else:  # mesin cadangan: harus disambung ulang
                self.berhenti()
                self.after(300, self.mulai)

    def mulai(self, tampil=True):
        if self.aktif():
            return
        port = self.app.var_port.get().strip()
        if not port:
            messagebox.showwarning("APD", "Pilih port dulu (ikon refresh di kanan atas).")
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
            messagebox.showerror("APD - Serial Monitor", str(e))
            return
        self.mon = mon
        self.awal_baris = True
        self.cetak(f"-- terhubung ke {port} @ {baud} ({mon.mode}) --\n", "info")
        self.btn_mulai.configure(text="Berhenti")
        if tampil:
            self.app.tampil_tab("monitor")

    def berhenti(self):
        mon, self.mon = self.mon, None
        if mon is not None:
            mon.hentikan()
            self.cetak("-- terputus --\n", "info")
        self.btn_mulai.configure(text="Mulai")

    def putus(self, mon, kode):
        if self.mon is mon:  # berhenti sendiri (misal kabel dicabut)
            self.mon = None
            self.btn_mulai.configure(text="Mulai")
            self.cetak(f"-- koneksi berakhir (kode {kode}). Cek kabel lalu klik Mulai. --\n", "info")
            self.app.refresh_port()

    def terima(self, t):
        t = t.replace("\r\n", "\n").replace("\r", "\n")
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
            messagebox.showinfo("APD", "Monitor belum berjalan. Klik Mulai dulu.")
            return
        pesan = self.var_kirim.get()
        akhiran = AKHIRAN.get(self.var_akhiran.get(), "\n")
        try:
            self.mon.kirim(pesan + akhiran)
        except OSError as e:
            self.cetak(f"-- gagal mengirim: {e} --\n", "info")
            return
        self.cetak(f"> {pesan}\n", "kirim")
        self.awal_baris = True
        if pesan and (not self.riwayat or self.riwayat[-1] != pesan):
            self.riwayat.append(pesan)
        self.idx_riwayat = len(self.riwayat)
        self.var_kirim.set("")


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
        self.title("Penyiap APD")
        self.transient(app)
        self.configure(bg=t["bg"])
        self.geometry(f"620x560+{app.winfo_rootx() + 120}+{app.winfo_rooty() + 60}")
        self.protocol("WM_DELETE_WINDOW", self._tutup_x)

        # ---------- halaman 1: persetujuan ----------
        self.hal1 = ttk.Frame(self, padding=20)
        self.hal1.pack(fill="both", expand=True)
        ttk.Label(self.hal1, text="Selamat datang di APD", style="Judul.TLabel").pack(anchor="w")
        ttk.Label(self.hal1, text="APD akan menyiapkan hal-hal di bawah ini. Cukup disetujui, sisanya otomatis "
                                  "dan hanya dilakukan sekali.", wraplength=560, justify="left").pack(anchor="w", pady=(6, 10))
        ttk.Label(self.hal1, text="Sistem terdeteksi:", style="Tebal.TLabel").pack(anchor="w")
        ttk.Label(self.hal1, text=SU.ringkas_sistem(sistem), style="Redup.TLabel", wraplength=560,
                  justify="left").pack(anchor="w", pady=(0, 12))
        self.var_pilih = {}
        for l in langkah:
            v = tk.BooleanVar(value=True)
            self.var_pilih[l["id"]] = v
            kotak = ttk.Frame(self.hal1)
            kotak.pack(fill="x", pady=4)
            cb = ttk.Checkbutton(kotak, text=l["judul"] + ("  (wajib)" if l["wajib"] else ""), variable=v)
            cb.pack(anchor="w")
            if l["wajib"]:
                cb.state(["disabled"])
            ttk.Label(kotak, text=l["ket"], style="Redup.TLabel", wraplength=540, justify="left").pack(
                anchor="w", padx=(24, 0))
        ttk.Label(self.hal1, text="Semuanya dipasang di folder Anda sendiri tanpa hak administrator "
                                  "(kecuali izin port serial, yang meminta kata sandi).",
                  style="Redup.TLabel", wraplength=560, justify="left").pack(anchor="w", pady=(14, 0))
        tombol = ttk.Frame(self.hal1)
        tombol.pack(side="bottom", fill="x", pady=(16, 0))
        ttk.Button(tombol, text="Setujui dan pasang", command=self.mulai).pack(side="right")
        ttk.Button(tombol, text="Lewati", style="Lembut.TButton", command=self.lewati).pack(side="right", padx=8)
        ttk.Label(tombol, text="Lewati = tidak ditanya lagi. Bisa dijalankan manual di Pengaturan.",
                  style="Redup.TLabel", wraplength=300, justify="left").pack(side="left")

        # ---------- halaman 2: proses ----------
        self.hal2 = ttk.Frame(self, padding=20)
        ttk.Label(self.hal2, text="Menyiapkan APD", style="Judul.TLabel").pack(anchor="w")
        self.var_status = tk.StringVar(value="Memulai...")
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
        self.btn_selesai = ttk.Button(self.tombol2, text="Selesai", command=self.destroy, state="disabled")
        self.btn_selesai.pack(side="right")
        self.btn_ulang = ttk.Button(self.tombol2, text="Coba lagi", style="Lembut.TButton", command=self.mulai)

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
            self.var_status.set(f"Mengunduh... {terima * 100 // total}%  ({terima // 1024} / {total // 1024} KB)")

    def selesai(self, hasil):
        self.berjalan = False
        self.bar.stop()
        gagal = [h for h in hasil if not h[1]]
        if not gagal:
            SU.tandai_selesai(self.app.cfg, self.s, "selesai")
            self.var_status.set("✔ Selesai. APD siap dipakai.")
            self._catat("\n✔ Semua langkah berhasil.\n")
            self.app.refresh_port()
            self.app.panel["board"].reset()
            self.app.perbarui_info()
        else:
            self.var_status.set("Sebagian langkah gagal. Lihat catatan di bawah, lalu coba lagi atau tutup "
                                "(Anda akan ditanya lagi saat APD dibuka berikutnya).")
            self.btn_ulang.pack(side="right", padx=8)
        self.btn_selesai.configure(state="normal", text="Selesai" if not gagal else "Tutup")


class APD(tk.Tk):
    def __init__(self):
        super().__init__(className="apd")  # WM_CLASS "Apd", dipakai file .desktop
        self.cfg = muat_config()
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
        self.pemisah = []
        self.var_port = tk.StringVar(value=self.cfg["port"])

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
        if not s["didukung"] or s["os"] == "Windows":  # Windows menyusul
            if not self.ac.ada() and not paksa:
                self.peringatan_awal()
            elif paksa:
                messagebox.showinfo("APD", "Penyiap otomatis belum tersedia untuk sistem ini.\n" + SU.ringkas_sistem(s))
            return
        if not paksa and not SU.butuh_penyiap(langkah):
            SU.tandai_selesai(self.cfg, s, "sudah_lengkap")  # pengguna lama: tidak ada yang perlu disiapkan
            return
        if not langkah:
            messagebox.showinfo("APD", "Semuanya sudah siap. Tidak ada yang perlu dipasang.")
            return
        Penyiap(self, s, langkah, manual=paksa)

    def peringatan_awal(self):
        messagebox.showinfo(
            "APD",
            "arduino-cli dan ESP-IDF belum ditemukan.\n\n"
            "Buka Pengaturan > Diagnosa untuk melihat apa yang kurang, atau isi lokasinya "
            "di Pengaturan.")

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
        self.var_status = tk.StringVar(value="Siap.")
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

        Tombol(kiri, self, "sketch_baru", "", self.baru, "Sketch baru (Ctrl+N)").pack(side="left")
        Tombol(kiri, self, "baru", "", self.file_baru,
               "File baru di sketch: .h, .cpp, dll (Ctrl+Shift+N)").pack(side="left")
        Tombol(kiri, self, "buka", "", self.buka, "Buka sketch (Ctrl+O)").pack(side="left")
        Tombol(kiri, self, "simpan", "", self.simpan_file, "Simpan (Ctrl+S)").pack(side="left")
        pisah()
        self.btn_compile = Tombol(kiri, self, "compile", "Compile", self.compile, "Periksa kode (Ctrl+R)")
        self.btn_upload = Tombol(kiri, self, "upload", "Upload", self.upload, "Kirim ke board (Ctrl+U)")
        self.btn_jalan = Tombol(kiri, self, "jalankan", "Jalankan", self.compile_upload,
                                "Compile lalu Upload (Ctrl+Shift+U)")
        self.btn_monitor = Tombol(kiri, self, "monitor", "Monitor", self.buka_monitor, "Buka Serial Monitor")
        self.btn_stop = Tombol(kiri, self, "stop", "Stop", self.stop, "Hentikan proses yang berjalan")
        for b in (self.btn_compile, self.btn_upload, self.btn_jalan, self.btn_monitor, self.btn_stop):
            b.pack(side="left")
        self.btn_stop.atur_mati(True)

        Tombol(kanan, self, "setelan", "", self.dialog_setelan, "Pengaturan").pack(side="right")
        self.btn_tema = Tombol(kanan, self, "tema", "", self.alih_mode, "Ganti tema cerah / gelap")
        self.btn_tema.pack(side="right")
        Tombol(kanan, self, "refresh", "", self.refresh_port, "Cari ulang port").pack(side="right")
        self.kotak_port = ttk.Combobox(kanan, textvariable=self.var_port, width=14)
        self.kotak_port.pack(side="right", padx=4)
        self.kotak_port.bind("<<ComboboxSelected>>", lambda e: self.simpan_cfg())
        self.btn_board = Tombol(kanan, self, "board", "", lambda: self.alih_panel("idf" if self.mode_idf else "board"),
                                "Pilih board / target")
        self.btn_board.pack(side="right", padx=(0, 4))

        # --- badan: sidebar + panel + area utama ---
        self.badan = tk.Frame(self)
        self.badan.pack(side="top", fill="both", expand=True)

        self.sisi = tk.Frame(self.badan, width=78)
        self.sisi.pack(side="left", fill="y")
        self.sisi.pack_propagate(False)
        for nama, teks, tip in (("berkas", "Berkas", "Sketch dan file"),
                                ("board", "Board", "Pilih dan atur board"),
                                ("library", "Library", "Kelola library"),
                                ("core", "Core", "Kelola paket board (core)"),
                                ("idf", "ESP-IDF", "Proyek dan alat ESP-IDF")):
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
        self.nb.add(f_out, text="Output")
        self.monitor = PanelMonitor(self.nb, self)
        self.nb.add(self.monitor, text="Serial Monitor")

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
        nama = os.path.basename(self.file) if self.file else "(belum ada sketch)"
        self.title(f"APD - {nama}{'*' if ada_ubah else ''}")

    def perbarui_info(self):
        if self.mode_idf:
            target = E.target_proyek(self.proyek_idf) or self.cfg.get("idf_target", "esp32")
            self.btn_board.ganti_ikon("idf")
            self.btn_board.ganti_teks(f"ESP-IDF · {target}")
            self.var_status.set(f"ESP-IDF: {self.proyek_idf}")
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
                nama += " +opsi"
            if len(nama) > 30:
                nama = nama[:28] + "…"
            self.btn_board.ganti_teks(nama)
            self.var_status.set("Board: " + self.fqbn_penuh())
        if "idf" in self.panel:
            self.panel["idf"].segarkan()

    # =====================================================================
    # PENGATURAN & UTILITAS
    # =====================================================================
    def simpan_cfg(self):
        self.cfg["port"] = self.var_port.get().strip()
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
        ttk.Button(bawah, text="OK", command=ok).pack(side="right")
        ttk.Button(bawah, text="Batal", style="Lembut.TButton", command=win.destroy).pack(side="right", padx=6)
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
                cmd += ["--file-filter=Sketch dan kode (*.ino *.c *.cpp *.h *.hpp) | *.ino *.c *.cpp *.cc *.h *.hpp",
                        "--file-filter=Semua file | *"]
            else:
                cmd.append("--directory")
        elif shutil.which("kdialog"):
            cmd = ["kdialog", "--title", judul]
            cmd += (["--getopenfilename", awal, "*.ino *.c *.cpp *.cc *.h *.hpp|Sketch dan kode"] if mode == "buka"
                    else ["--getexistingdirectory", awal])
        if cmd:
            try:
                r = subprocess.run(cmd, capture_output=True, text=True)
                return r.stdout.strip() if r.returncode == 0 else ""
            except OSError:
                pass
        self.var_status.set("Tips: pasang 'zenity' (sudo apt install zenity) agar dialog file memakai file manager sistem.")
        if mode == "buka":
            return filedialog.askopenfilename(initialdir=awal, title=judul,
                                              filetypes=[("Sketch dan kode", "*.ino *.c *.cpp *.cc *.h *.hpp"), ("Semua file", "*.*")])
        return filedialog.askdirectory(initialdir=awal, title=judul)

    def folder_awal(self):
        folder = self.cfg.get("folder_induk", "")
        return folder if folder and os.path.isdir(folder) else os.path.expanduser("~")

    def buka_folder(self):
        if not self.file:
            messagebox.showinfo("APD", "Belum ada sketch yang dibuka.")
            return
        folder = os.path.dirname(self.file)
        if shutil.which("xdg-open"):
            subprocess.Popen(["xdg-open", folder], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            messagebox.showinfo("APD", "Folder sketch:\n" + folder)

    # =====================================================================
    # FILE: baru, buka, simpan
    # =====================================================================
    def boleh_tutup_file(self):
        if any(ed.path and ed.teks.edit_modified() for ed in self.semua_editor()):
            jawab = messagebox.askyesnocancel("APD", "Simpan perubahan sebelum lanjut?")
            if jawab is None:
                return False
            if jawab:
                self.simpan_file()
        return True

    def baru(self):
        if not self.boleh_tutup_file():
            return
        nama = self.tanya("Sketch baru", "Nama sketch (tanpa .ino):")
        if not nama:
            return
        nama = nama.strip()
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,62}", nama):
            messagebox.showwarning("APD", "Nama hanya boleh huruf, angka, garis bawah (_), "
                                          "strip (-), dan titik. Tanpa spasi.")
            return
        induk = self.dialog_native("folder", "Simpan sketch baru di folder mana?", self.folder_awal())
        if not induk:
            return
        folder = os.path.join(induk, nama)
        if os.path.exists(folder):
            messagebox.showerror("APD", f"Folder sudah ada:\n{folder}")
            return
        os.makedirs(folder)  # folder dibuat otomatis
        path = os.path.join(folder, nama + ".ino")
        with open(path, "w", encoding="utf-8") as f:
            f.write(TEMPLATE)
        self.cfg["folder_induk"] = induk
        self.muat_file(path)

    def buka(self):
        if not self.boleh_tutup_file():
            return
        path = self.dialog_native("buka", "Buka sketch atau file proyek", self.folder_awal())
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
            messagebox.showinfo("APD", "File ini bukan sketch (.ino) dan bukan bagian proyek ESP-IDF.\n"
                                       "Dibuka hanya untuk diedit, tidak bisa di-compile.")
            self.buka_tab(path)
            return
        # arduino-cli butuh: NAMA_FOLDER/NAMA_FOLDER.ino
        if os.path.basename(folder) != nama:
            if not messagebox.askyesno(
                    "APD",
                    f"arduino-cli mewajibkan nama folder sama dengan nama file.\n\n"
                    f"Buat folder '{nama}' dan salin file ke dalamnya?"):
                return
            baru = os.path.join(folder, nama)
            tujuan = os.path.join(baru, nama + ".ino")
            if os.path.exists(tujuan):
                messagebox.showerror("APD", f"Sudah ada:\n{tujuan}")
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
        self.var_status.set("Dibuka: " + path)

    def simpan_file(self):
        """Simpan semua tab yang berubah (seperti Arduino IDE)."""
        ada = [ed for ed in self.semua_editor() if ed.path]
        if not ada:
            messagebox.showinfo("APD", "Belum ada sketch. Pakai Sketch baru atau Buka dulu.")
            return False
        for ed in ada:
            if ed.teks.edit_modified():
                with open(ed.path, "w", encoding="utf-8") as f:
                    f.write(ed.ambil())
                ed.teks.edit_modified(False)
        self.perbarui_judul()
        self.var_status.set("Tersimpan.")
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
        nama = os.path.basename(ed.path) if ed.path else "(kosong)"
        return f" {nama}{'*' if ed.teks.edit_modified() else ''} "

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
                    "APD", f"File ini besar ({ukuran // 1024} KB), menampilkannya bisa lambat.\nTetap dibuka?"):
                return None
            with open(path, encoding="utf-8", errors="replace") as f:
                isi = f.read()
        except OSError as e:
            messagebox.showerror("APD", f"Tidak bisa membuka file:\n{path}\n\n{e}")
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
            messagebox.showinfo("APD", "Tab utama sketch tidak bisa ditutup.\n"
                                       "Buka sketch lain atau buat sketch baru untuk menggantinya.")
            return
        if ed.teks.edit_modified():
            jawab = messagebox.askyesnocancel("APD", f"Simpan perubahan ke {os.path.basename(ed.path)}?")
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
            folder = self.dialog_native("folder", "Buat file di folder mana?", self.folder_awal())
            if not folder:
                return
        nama = self.tanya("File baru",
                          f"Nama file beserta ekstensi (mis. fungsi.h, util.cpp):\nDi folder: {folder}")
        if not nama:
            return
        nama = nama.strip()
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*\.[A-Za-z0-9]+", nama):
            messagebox.showwarning("APD", "Tulis nama beserta ekstensinya, tanpa spasi.\nContoh: fungsi.h")
            return
        path = os.path.join(folder, nama)
        if os.path.exists(path):
            messagebox.showerror("APD", f"File sudah ada:\n{path}")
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
        info = "File dibuat: " + path
        if self.mode_idf and ekstensi in (".c", ".cpp", ".cc") and \
                os.path.basename(folder) == "main" and E.tambah_ke_cmake(folder, nama):
            info += "  (sudah ditambahkan ke main/CMakeLists.txt)"
        self.var_status.set(info)

    # =====================================================================
    # KONFIGURASI BOARD (daftar opsi di kiri, pilihan nilai di kanan)
    # =====================================================================
    def dialog_konfigurasi(self):
        base = ":".join(self.cfg["fqbn"].split(":")[:3])
        self.var_status.set("Membaca opsi board...")
        self.json_bg(["arduino-cli", "board", "details", "-b", base, "--format", "json"],
                     lambda d, g: self._tampil_konfigurasi(base, d, g))

    def _tampil_konfigurasi(self, base, data, galat):
        self.var_status.set("Siap.")
        if galat or not isinstance(data, dict):
            messagebox.showerror("APD", f"Gagal membaca detail board:\n{base}\n\n{galat or ''}")
            return
        opsi_list = data.get("config_options", []) or []
        if not opsi_list:
            messagebox.showinfo("APD", "Board ini tidak punya opsi konfigurasi.")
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
        win.title("Konfigurasi Board")
        win.geometry("760x480")
        win.transient(self)
        win.configure(bg=t["bg"])
        ttk.Label(win, text=base, style="Judul.TLabel").pack(anchor="w", padx=14, pady=(12, 2))
        ttk.Label(win, text="Pilih opsi di kiri, lalu pilih nilainya di kanan.",
                  style="Redup.TLabel").pack(anchor="w", padx=14)

        isi = ttk.Frame(win)
        isi.pack(fill="both", expand=True, padx=14, pady=10)
        isi.columnconfigure(0, weight=3)
        isi.columnconfigure(1, weight=2)
        isi.rowconfigure(0, weight=1)

        kiri = ttk.Treeview(isi, columns=("opsi", "nilai"), show="headings", selectmode="browse")
        kiri.heading("opsi", text="Opsi")
        kiri.heading("nilai", text="Nilai saat ini")
        kiri.column("opsi", width=230)
        kiri.column("nilai", width=200)
        kiri.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        kanan = ttk.Treeview(isi, columns=("v",), show="headings", selectmode="browse")
        kanan.heading("v", text="Pilihan nilai")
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
        ttk.Button(bawah, text="Terapkan", command=terapkan).pack(side="right")
        ttk.Button(bawah, text="Batal", style="Lembut.TButton", command=win.destroy).pack(side="right", padx=6)
        ttk.Button(bawah, text="Kembalikan ke bawaan", style="Lembut.TButton", command=reset).pack(side="left")

    # =====================================================================
    # PENGATURAN (tema, font, info compile)
    # =====================================================================
    def dialog_setelan(self):
        t = self.t
        win = tk.Toplevel(self)
        win.title("Pengaturan")
        win.transient(self)
        win.configure(bg=t["bg"])
        win.geometry(f"460x640+{self.winfo_rootx() + 160}+{self.winfo_rooty() + 40}")

        def seksi(judul):
            ttk.Label(win, text=judul, style="Judul.TLabel").pack(anchor="w", padx=16, pady=(14, 4))

        seksi("Tampilan")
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
        ttk.Label(baris, text="Tema:").grid(row=0, column=0, sticky="w", pady=3)
        ttk.Radiobutton(baris, text="Cerah", value="cerah", variable=v_mode, command=ubah).grid(row=0, column=1, padx=8)
        ttk.Radiobutton(baris, text="Gelap", value="gelap", variable=v_mode, command=ubah).grid(row=0, column=2, padx=8)
        ttk.Label(baris, text="Warna:").grid(row=1, column=0, sticky="w", pady=3)
        ttk.Radiobutton(baris, text="Biru", value="biru", variable=v_aksen, command=ubah).grid(row=1, column=1, padx=8)
        ttk.Radiobutton(baris, text="Hijau muda", value="hijau", variable=v_aksen, command=ubah).grid(row=1, column=2, padx=8)
        ttk.Label(baris, text="Ukuran font editor:").grid(row=2, column=0, sticky="w", pady=3)
        sp = ttk.Spinbox(baris, from_=8, to=28, textvariable=v_font, width=5, command=ubah)
        sp.grid(row=2, column=1, padx=8, sticky="w")
        sp.bind("<Return>", ubah)

        seksi("Informasi saat compile / upload")
        v_vc = tk.BooleanVar(value=self.cfg["verbose_compile"])
        v_vu = tk.BooleanVar(value=self.cfg["verbose_upload"])
        v_w = tk.StringVar(value=self.cfg["warnings"])

        def ubah2(*_):
            self.cfg["verbose_compile"] = bool(v_vc.get())
            self.cfg["verbose_upload"] = bool(v_vu.get())
            self.cfg["warnings"] = v_w.get()
            self.simpan_cfg()

        ttk.Checkbutton(win, text="Tampilkan keluaran lengkap (verbose) saat compile",
                        variable=v_vc, command=ubah2).pack(anchor="w", padx=16, pady=3)
        ttk.Checkbutton(win, text="Tampilkan keluaran lengkap (verbose) saat upload",
                        variable=v_vu, command=ubah2).pack(anchor="w", padx=16, pady=3)
        b2 = ttk.Frame(win)
        b2.pack(fill="x", padx=16, pady=6)
        ttk.Label(b2, text="Peringatan compiler:").pack(side="left")
        kw = ttk.Combobox(b2, textvariable=v_w, values=["none", "default", "more", "all"],
                          state="readonly", width=10)
        kw.pack(side="left", padx=8)
        kw.bind("<<ComboboxSelected>>", ubah2)
        ttk.Label(win, text="none = tanpa peringatan, default = normal, more/all = lebih ketat.",
                  style="Redup.TLabel", wraplength=380).pack(anchor="w", padx=16)

        seksi("Lokasi program")
        v_ac = tk.StringVar(value=self.cfg["arduino_cli"])
        baris_ac = ttk.Frame(win)
        baris_ac.pack(fill="x", padx=16)
        ttk.Label(baris_ac, text="arduino-cli:").pack(side="left")
        isian_ac = ttk.Entry(baris_ac, textvariable=v_ac)
        isian_ac.pack(side="left", fill="x", expand=True, padx=8)

        def simpan_ac(*_):
            self.cfg["arduino_cli"] = v_ac.get().strip()
            self.ac = E.ArduinoCLI(self.cfg["arduino_cli"])
            self.simpan_cfg()
            self.refresh_port()
        isian_ac.bind("<Return>", simpan_ac)
        isian_ac.bind("<FocusOut>", simpan_ac)
        ttk.Label(win, text="Kosongkan untuk dicari otomatis. Lokasi ESP-IDF diatur di panel ESP-IDF.",
                  style="Redup.TLabel", wraplength=410).pack(anchor="w", padx=16, pady=(4, 0))
        ttk.Button(win, text="Diagnosa (periksa kelengkapan)...", style="Lembut.TButton",
                   command=self.dialog_diagnosa).pack(fill="x", padx=16, pady=(12, 0))
        ttk.Button(win, text="Jalankan penyiap awal lagi...", style="Lembut.TButton",
                   command=lambda: self.cek_penyiap(paksa=True)).pack(fill="x", padx=16, pady=(6, 0))
        ttk.Label(win, text=f"APD versi {E.VERSI}  ·  config: {E.file_config()}", style="Redup.TLabel",
                  wraplength=410).pack(anchor="w", padx=16, pady=(14, 0))

        ttk.Button(win, text="Tutup", command=win.destroy).pack(side="bottom", pady=14)

    # =====================================================================
    # PORT
    # =====================================================================
    def refresh_port(self):
        """Daftar port: dari arduino-cli (dengan nama board) digabung dengan yang terlihat oleh sistem."""
        sistem = E.daftar_port_sistem()

        def tampilkan(dari_arduino, galat=None):
            daftar = E.gabung_port(dari_arduino, sistem)
            self.kotak_port.configure(values=daftar)
            if daftar and self.var_port.get() not in daftar:
                self.var_port.set(daftar[0])  # mis. ESP32-S3 pindah dari ttyACM0 ke ttyACM1
            info = f"{len(daftar)} port terdeteksi."
            if galat and not daftar:
                info += f" ({galat})"
            self.var_status.set(info)

        if not self.ac.ada():
            tampilkan([], "arduino-cli tidak ditemukan")
            return

        def selesai(data, galat):
            tampilkan([] if galat else [x["alamat"] for x in E.parse_port(data)], galat)
        self.json_bg(self.arduino("board", "list", "--format", "json"), selesai, timeout=30)

    # =====================================================================
    # MENJALANKAN PERINTAH
    # =====================================================================
    def cetak(self, teks, tag=None):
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
            messagebox.showinfo("APD", "Masih ada proses yang berjalan. Klik Stop dulu.")
            return False
        self.tampil_tab("output")
        self.cetak("\n$ " + (tampil or " ".join(cmd)) + "\n", "perintah")
        pr = E.Proses(cmd, cwd=cwd, env=self.env())
        di = self.di_utama
        try:
            pr.mulai(lambda s: di(lambda: self.cetak(s)),
                     lambda k: di(lambda: self.proses_selesai(pr, k, selesai, akhir)))
        except OSError as e:
            self.cetak(f"Tidak bisa menjalankan perintah: {e}\n"
                       "Cek Pengaturan > Diagnosa untuk melihat program apa yang belum ditemukan.\n", "galat")
            return False
        self.proses = pr
        self.atur_sibuk(True)
        self.var_status.set("Berjalan...")
        return True

    def proses_selesai(self, pr, kode, selesai, akhir):
        if self.proses is pr:
            self.proses = None
        self.atur_sibuk(False)
        if pr.diminta_berhenti:
            self.cetak("\n[dihentikan]\n", "peringatan")
            self.var_status.set("Dihentikan.")
        else:
            self.cetak(f"\n[selesai, kode {kode}]\n", "info" if kode == 0 else "galat")
            self.var_status.set("Selesai." if kode == 0 else f"Gagal (kode {kode}).")
            if kode == 0 and selesai:
                selesai()
        if akhir:
            akhir()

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
            messagebox.showinfo("APD", "Belum ada proyek. Pakai Sketch baru, Buka sketch, atau proyek ESP-IDF.")
            return False
        return self.simpan_file()

    def kurang_arduino(self):
        messagebox.showwarning(
            "APD",
            "arduino-cli tidak ditemukan.\n\nPasang arduino-cli, atau isi lokasinya di Pengaturan.\n"
            "Pengaturan > Diagnosa menunjukkan apa saja yang sudah dan belum ada.")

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
            messagebox.showwarning("APD", "Pilih port dulu (ikon refresh di kanan atas).")
            return
        self.simpan_cfg()
        if not self.mode_idf and not self.ac.ada():
            self.kurang_arduino()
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
            messagebox.showinfo("APD", "Buka atau buat proyek ESP-IDF dulu (panel ESP-IDF di samping).")
            return False
        if not self.idf_path:
            messagebox.showwarning(
                "APD", "ESP-IDF belum ditemukan.\nPilih folder ESP-IDF (yang berisi export.sh) di panel ESP-IDF.")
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
        if not messagebox.askyesno("APD", f"Ganti target ke {chip}?\nKonfigurasi build lama akan dibersihkan."):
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
            messagebox.showinfo("APD", "Tidak ada aplikasi terminal yang ditemukan untuk membuka menuconfig.\n"
                                       "Pasang salah satu: sudo apt install xterm")
        else:
            self.var_status.set("menuconfig dibuka di jendela terminal. Setelah selesai, kembali ke sini.")

    def idf_bersihkan(self):
        if self.idf_siap() and messagebox.askyesno("APD", "Hapus semua hasil build (fullclean)?"):
            self.idf_jalankan(["fullclean"])

    def idf_hapus_flash(self):
        port = self.var_port.get().strip()
        if not self.idf_siap():
            return
        if not port:
            messagebox.showwarning("APD", "Pilih port dulu.")
            return
        if messagebox.askyesno("APD", f"Hapus SELURUH isi flash di {port}?"):
            if self.monitor.aktif():
                self.monitor.berhenti()
            self.idf_jalankan(["-p", port, "erase-flash"])

    def pilih_folder_idf(self):
        awal = self.idf_path or os.path.join(os.path.expanduser("~"), "esp")
        if not os.path.isdir(awal):
            awal = os.path.expanduser("~")
        folder = self.dialog_native("folder", "Pilih folder ESP-IDF (berisi export.sh)", awal)
        if not folder:
            return
        if not E._idf_valid(folder):
            messagebox.showerror("APD", "Folder ini bukan instalasi ESP-IDF\n(harus ada export.sh dan tools/idf.py).")
            return
        self.cfg["idf_path"] = folder
        self.idf_path = folder
        self.simpan_cfg()
        self.panel["idf"].segarkan()

    def buka_proyek_idf(self):
        if not self.boleh_tutup_file():
            return
        folder = self.dialog_native("folder", "Buka proyek ESP-IDF (folder berisi CMakeLists.txt)", self.folder_awal())
        if not folder:
            return
        if not E.adalah_proyek_idf(folder):
            messagebox.showerror("APD", "Folder ini bukan proyek ESP-IDF.\n"
                                        "CMakeLists.txt di folder ini harus memuat project.cmake.")
            return
        utama = E.file_utama_proyek(folder)
        if not utama:
            messagebox.showerror("APD", "Tidak ada file kode di folder main/.")
            return
        self.cfg["folder_induk"] = os.path.dirname(folder)
        self.muat_file(utama)

    def proyek_idf_baru(self):
        if not self.boleh_tutup_file():
            return
        nama = self.tanya("Proyek ESP-IDF baru", "Nama proyek (huruf, angka, _ atau -):")
        if not nama:
            return
        induk = self.dialog_native("folder", "Simpan proyek baru di folder mana?", self.folder_awal())
        if not induk:
            return
        try:
            utama = E.buat_proyek_idf(induk, nama.strip())
        except (ValueError, FileExistsError, OSError) as e:
            messagebox.showerror("APD", f"Tidak bisa membuat proyek:\n{e}")
            return
        self.cfg["folder_induk"] = induk
        self.muat_file(utama)

    # =====================================================================
    # DIAGNOSA
    # =====================================================================
    def dialog_diagnosa(self):
        t = self.t
        win = tk.Toplevel(self)
        win.title("Diagnosa")
        win.transient(self)
        win.configure(bg=t["bg"])
        win.geometry(f"640x360+{self.winfo_rootx() + 120}+{self.winfo_rooty() + 100}")
        ttk.Label(win, text="Pemeriksaan lingkungan", style="Judul.TLabel").pack(anchor="w", padx=16, pady=(14, 6))
        isi = ttk.Frame(win)
        isi.pack(fill="both", expand=True, padx=16)
        ttk.Label(isi, text="Memeriksa...", style="Redup.TLabel").pack(anchor="w")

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
        ttk.Button(win, text="Tutup", command=win.destroy).pack(side="bottom", pady=12)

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
                messagebox.showinfo("APD", "Folder ini bukan sketch Arduino maupun proyek ESP-IDF.")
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
