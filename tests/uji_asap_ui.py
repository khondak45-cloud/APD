"""Uji asap UI tanpa Tkinter sungguhan: modul tkinter diganti objek tiruan yang menerima apa saja.
Tujuan: menangkap NameError/AttributeError/TypeError saat aplikasi dibangun dan aksi utama dijalankan.
(Tidak menguji tampilan; itu tetap harus dilihat langsung.)"""
import os
os.environ["APD_LANG"] = "id"  # uji memeriksa pesan berbahasa Indonesia
import sys
import tempfile
import types


class Tiruan:
    sudah = 0

    def __init__(self, *a, **k):
        self._isi = {}

    def __getattr__(self, nama):
        if nama.startswith("__"):
            raise AttributeError(nama)
        return Tiruan()

    def __call__(self, *a, **k):
        return Tiruan()

    def __iter__(self):
        return iter(())

    def __int__(self):
        return 1

    def __index__(self):
        return 1

    def __bool__(self):
        return True

    def __str__(self):
        return "1.0"

    def __getitem__(self, k):
        return Tiruan()

    def __setitem__(self, k, v):
        pass

    def __len__(self):
        return 0

    def __lt__(self, o):
        return False

    def __gt__(self, o):
        return False

    def __add__(self, o):
        return Tiruan()

    __radd__ = __add__

    def split(self, *a, **k):
        return ["1", "0"]

    def get(self, *a, **k):
        return ""

    def index(self, *a, **k):
        return "1.0"

    def winfo_screenwidth(self):
        return 1366

    def winfo_screenheight(self):
        return 768

    def winfo_rootx(self):
        return 0

    winfo_rooty = winfo_rootx

    def tabs(self):
        return list(self._isi.keys())

    def add(self, w, **k):
        self._isi[str(id(w))] = w

    def select(self, w=None):
        return next(iter(self._isi), "")

    def nametowidget(self, n):
        return self._isi.get(n, Tiruan())

    def forget(self, w):
        self._isi.pop(str(id(w)), None)

    def edit_modified(self, v=None):
        return False

    def dlineinfo(self, i):
        return None

    def bbox(self, i):
        return None

    def children(self):
        return []

    def winfo_children(self):
        return []

    def after(self, *a, **k):
        return "x"

    def mainloop(self):
        pass


def buat_modul():
    tk = types.ModuleType("tkinter")
    for nama in ("Tk", "Frame", "Canvas", "Label", "Text", "Toplevel", "Listbox", "Menu", "Scrollbar", "Entry"):
        setattr(tk, nama, type(nama, (Tiruan,), {}))
    for nama in ("StringVar", "BooleanVar", "IntVar"):
        setattr(tk, nama, type(nama, (Tiruan,), {"__init__": lambda self, *a, value=None, **k: setattr(self, "_v", value),
                                                "get": lambda self: self._v, "set": lambda self, v: setattr(self, "_v", v)}))
    tk.TclError = type("TclError", (Exception,), {})
    tk.PhotoImage = Tiruan
    ttk = types.ModuleType("tkinter.ttk")
    for nama in ("Frame", "Label", "Button", "Entry", "Combobox", "Treeview", "Scrollbar", "Notebook",
                 "PanedWindow", "Checkbutton", "Radiobutton", "Spinbox", "Style", "Progressbar"):
        setattr(ttk, nama, type(nama, (Tiruan,), {}))
    font = types.ModuleType("tkinter.font")
    font.families = lambda: ["DejaVu Sans Mono"]
    font.Font = type("Font", (Tiruan,), {"measure": lambda self, s: 8})
    mb = types.ModuleType("tkinter.messagebox")
    for nama in ("showinfo", "showwarning", "showerror"):
        setattr(mb, nama, lambda *a, **k: None)
    for nama in ("askyesno", "askyesnocancel", "askokcancel"):
        setattr(mb, nama, lambda *a, **k: True)
    fd = types.ModuleType("tkinter.filedialog")
    fd.askopenfilename = lambda *a, **k: ""
    fd.askdirectory = lambda *a, **k: ""
    tk.ttk, tk.font, tk.messagebox, tk.filedialog = ttk, font, mb, fd
    sys.modules.update({"tkinter": tk, "tkinter.ttk": ttk, "tkinter.font": font,
                        "tkinter.messagebox": mb, "tkinter.filedialog": fd})


buat_modul()
tmp = tempfile.mkdtemp()
os.environ["HOME"] = tmp
os.environ["XDG_CONFIG_HOME"] = os.path.join(tmp, "cfg")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.modules["tkinter.simpledialog"] = sys.modules["tkinter"].simpledialog = type(sys)("tkinter.simpledialog")
import apd_app as A  # noqa: E402


def jalan(nama, fn, *a):
    try:
        fn(*a)
        print("ok  ", nama)
        return True
    except Exception as e:  # noqa: BLE001
        import traceback
        print("GAGAL", nama, "->", type(e).__name__, e)
        traceback.print_exc()
        return False


def utama():
    hasil = []
    app = None
    try:
        app = A.APD()
        print("ok   APD.__init__")
    except Exception:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print("GAGAL APD.__init__")
        sys.exit(1)

    # tema, info, judul
    hasil.append(jalan("terapkan_tema", app.terapkan_tema))
    hasil.append(jalan("perbarui_info (arduino)", app.perbarui_info))
    hasil.append(jalan("perbarui_judul", app.perbarui_judul))

    # proyek Arduino: buat sketch di disk lalu muat
    folder = os.path.join(tmp, "uji")
    os.makedirs(folder)
    ino = os.path.join(folder, "uji.ino")
    open(ino, "w").write(A.template_sketch())
    hasil.append(jalan("muat_file (.ino)", app.muat_file, ino))
    assert app.file == ino and app.proyek_idf is None, (app.file, app.proyek_idf)

    # proyek ESP-IDF
    import apd_engine as E
    utama_c = E.buat_proyek_idf(tmp, "proyek_idf")
    hasil.append(jalan("muat_file (IDF)", app.muat_file, utama_c))
    assert app.proyek_idf == os.path.dirname(os.path.dirname(utama_c)), app.proyek_idf
    hasil.append(jalan("perbarui_info (IDF)", app.perbarui_info))
    hasil.append(jalan("panel berkas segarkan", app.panel["berkas"].segarkan))
    hasil.append(jalan("panel idf segarkan", app.panel["idf"].segarkan))
    hasil.append(jalan("buka_dari_argumen(folder IDF)", app.buka_dari_argumen, app.proyek_idf))

    # perintah: arduino tidak ada -> pesan, bukan crash
    hasil.append(jalan("compile (IDF tanpa idf_path)", app.compile))
    app.proyek_idf = None
    app.file = ino
    hasil.append(jalan("compile (arduino tidak ada)", app.compile))
    hasil.append(jalan("upload tanpa port", app.upload))
    hasil.append(jalan("refresh_port", app.refresh_port))
    hasil.append(jalan("stop tanpa proses", app.stop))
    hasil.append(jalan("fqbn_penuh", lambda: print("   ", app.fqbn_penuh())))

    # jalankan proses sungguhan lewat engine (echo)
    app.proses = None  # lepas compile dari tes sebelumnya
    sel = {}
    def selesai():
        sel["ok"] = True
    hasil.append(jalan("jalankan(echo)", app.jalankan, ["echo", "halo"], selesai))
    import time
    for _ in range(50):
        app.antrian.empty() or None
        try:
            while True:
                app.antrian.get_nowait()()
        except Exception:  # noqa: BLE001
            pass
        if sel.get("ok"):
            break
        time.sleep(0.05)
    print("ok   proses selesai & callback" if sel.get("ok") else "GAGAL callback selesai tidak terpanggil")
    hasil.append(bool(sel.get("ok")))

    # monitor tanpa port -> peringatan
    hasil.append(jalan("monitor.mulai tanpa port", app.monitor.mulai))
    hasil.append(jalan("dialog_diagnosa", app.dialog_diagnosa))
    # ---- penyiap awal ----
    import apd_setup as SU
    s = dict(os="Linux", sistem="Linux", mesin="x86_64", arch="64bit", distro_id="debian", distro_mirip="",
             distro="Debian GNU/Linux 13", pengelola_paket="apt-get", didukung=True)
    langkah = [dict(id="arduino_cli", wajib=True, judul="Pasang arduino-cli", ket="x"),
               dict(id="core_esp32", wajib=False, judul="Pasang board ESP32", ket="y")]
    app.cfg["setup_selesai"] = False
    pen = A.Penyiap(app, s, langkah)
    hasil.append(jalan("Penyiap dibuat", lambda: None))
    pen.var_pilih["core_esp32"].set(False)
    dipanggil = {}
    def palsu(ids, cfg, sistem, log=print, progres=None, mulai_langkah=None):
        dipanggil["ids"] = ids
        log("halo\n"); mulai_langkah("arduino_cli"); progres(50, 100)
        return [(i, True, "") for i in ids]
    SU.jalankan_rencana = palsu
    hasil.append(jalan("Penyiap.mulai", pen.mulai))
    for _ in range(60):
        try:
            while True:
                app.antrian.get_nowait()()
        except Exception:  # noqa: BLE001
            pass
        if app.cfg.get("setup_selesai"):
            break
        time.sleep(0.05)
    print("ok   penyiap selesai & penanda disimpan" if app.cfg.get("setup_selesai") and dipanggil.get("ids") == ["arduino_cli"]
          else f"GAGAL penyiap: {dipanggil} {app.cfg.get('setup_selesai')}")
    hasil.append(bool(app.cfg.get("setup_selesai")) and dipanggil.get("ids") == ["arduino_cli"])
    assert app.cfg["setup_info"]["status"] == "selesai", app.cfg["setup_info"]
    # sekali saja: setelah selesai, cek_penyiap tidak melakukan apa-apa
    SU.deteksi_sistem = lambda: (_ for _ in ()).throw(AssertionError("tidak boleh dipanggil lagi"))
    hasil.append(jalan("cek_penyiap setelah selesai (tidak jalan)", app.cek_penyiap))
    # lewati
    app.cfg["setup_selesai"] = False
    pen2 = A.Penyiap(app, s, langkah)
    hasil.append(jalan("Penyiap.lewati", pen2.lewati))
    assert app.cfg["setup_info"]["status"] == "dilewati"
    hasil.append(jalan("tutup tab", app.tutup_tab))
    hasil.append(jalan("simpan_file", app.simpan_file))
    hasil.append(jalan("tutup", app.tutup))
    print("\nRINGKAS:", sum(hasil), "/", len(hasil), "lulus")
    sys.exit(0 if all(hasil) else 1)


utama()
