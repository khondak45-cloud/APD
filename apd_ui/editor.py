# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Alkha
"""Editor kode."""
import bisect
import re
import time
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk
from apd_i18n import tr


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
        ttk.Label(self.bar_cari, text=tr("Cari:")).pack(side="left")
        self.isian_cari = ttk.Entry(self.bar_cari, textvariable=self.var_cari, width=26)
        self.isian_cari.pack(side="left", padx=6)
        ttk.Button(self.bar_cari, text=tr("Berikutnya"), style="Lembut.TButton",
                   command=lambda: self.cari(True)).pack(side="left", padx=2)
        ttk.Button(self.bar_cari, text=tr("Sebelumnya"), style="Lembut.TButton",
                   command=lambda: self.cari(False)).pack(side="left", padx=2)
        ttk.Button(self.bar_cari, text=tr("Tutup"), style="Lembut.TButton",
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
