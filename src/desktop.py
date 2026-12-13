"""Praktix desktop hub, settings and per-user uninstaller."""
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import convert

VERSION = "0.2.0"


def uninstall_command():
    if convert.windows():
        executable = Path(sys.executable).parent / "unins000.exe"
        if not executable.is_file():
            raise RuntimeError("Uninstaller tidak ditemukan. Gunakan Settings → Apps → Praktix.")
        return [str(executable)]
    script = Path(__file__).resolve().parent / "uninstall.py"
    if not script.is_file():
        raise RuntimeError("Uninstaller tidak ditemukan. Jalankan installer Praktix dengan --uninstall.")
    return [sys.executable, str(script)]


def self_check():
    """No display required: used by the installer before removing legacy apps."""
    for name in ("tkinter", "reportlab", "pypdf"):
        importlib.import_module(name)
    cfg = convert.settings()
    convert.apply_edits(convert.Image.new("RGBA", (160, 100), "#142D45"), cfg)
    if not all(convert.find_tool(name) for name in ("avifenc", "avifdec")):
        raise RuntimeError("Codec AVIF belum tersedia")
    if not convert.windows():
        import gi
        gi.require_version("Nemo", "3.0")
        from gi.repository import Nemo
        if not Path(__file__).with_name("uninstall.py").is_file():
            raise RuntimeError("Uninstaller Praktix belum terpasang")
    print(json.dumps({"app": "Praktix", "version": VERSION, "status": "ready"}))
    return 0


class App:
    def __init__(self, root, tab="Konversi"):
        import tkinter as tk
        from tkinter import ttk
        self.tk, self.ttk, self.root = tk, ttk, root
        self.result, self.files, self.vars = [], [], {}
        try:
            self.cfg = convert.settings()
            warning = ""
        except (ValueError, OSError) as exc:
            self.cfg = convert.DEFAULTS.copy()
            warning = "Pengaturan lama bermasalah: " + str(exc) + ". Nilai bawaan ditampilkan; file lama dicadangkan saat disimpan."
        root.title("Praktix — File Beres. Kerja Praktis.")
        root.geometry("900x760")
        root.minsize(820, 720)
        root.configure(background="#F3F7F8")
        convert.window_icon(root)
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TFrame", background="#F3F7F8")
        style.configure("TLabel", background="#F3F7F8", foreground="#142D45", font=("Segoe UI", 10))
        style.configure("Title.TLabel", font=("Segoe UI", 24, "bold"))
        style.configure("Heading.TLabel", font=("Segoe UI", 15, "bold"))
        style.configure("Muted.TLabel", foreground="#51697A")
        style.configure("TButton", font=("Segoe UI", 10), padding=(14, 8))
        style.configure("Accent.TButton", background="#087F83", foreground="white")
        style.map("Accent.TButton", background=[("active", "#096A70")])
        style.configure("TCheckbutton", background="#F3F7F8", font=("Segoe UI", 10))
        style.configure("TNotebook", background="#F3F7F8", borderwidth=0)
        style.configure("TNotebook.Tab", padding=(14, 10), font=("Segoe UI", 10))
        header = ttk.Frame(root, padding=(26, 20, 26, 12))
        header.pack(fill="x")
        bundle = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        logo = bundle / "logo.png"
        if logo.is_file():
            self.logo = tk.PhotoImage(file=str(logo)).subsample(18)
            ttk.Label(header, image=self.logo).pack(side="left", padx=(0, 16))
        title = ttk.Frame(header)
        title.pack(side="left")
        ttk.Label(title, text="Praktix", style="Title.TLabel").pack(anchor="w")
        ttk.Label(title, text="File Beres. Kerja Praktis.", style="Muted.TLabel").pack(anchor="w")
        ttk.Label(header, text="v" + VERSION + " · Offline", style="Muted.TLabel").pack(side="right")
        self.book = ttk.Notebook(root)
        self.book.pack(fill="both", expand=True, padx=24)
        self.pages = {}
        for name in ("Konversi", "Watermark", "Bingkai", "Kualitas", "Aplikasi"):
            page = ttk.Frame(self.book, padding=22)
            self.book.add(page, text=name)
            self.pages[name] = page
        self.home()
        self.watermark()
        self.frame()
        self.quality()
        self.application()
        self.book.select(self.pages[tab])
        footer = ttk.Frame(root, padding=(24, 14, 24, 18))
        footer.pack(fill="x")
        self.status = tk.StringVar(value=warning or "Pengaturan berlaku untuk aplikasi dan menu klik kanan.")
        ttk.Label(footer, textvariable=self.status, wraplength=540, style="Muted.TLabel").pack(side="left", fill="x", expand=True)
        ttk.Button(footer, text="Simpan pengaturan", style="Accent.TButton", command=self.save).pack(side="right")
        root.protocol("WM_DELETE_WINDOW", self.close)

    def label(self, page, title, description):
        self.ttk.Label(page, text=title, style="Heading.TLabel").pack(anchor="w")
        self.ttk.Label(page, text=description, style="Muted.TLabel", wraplength=770).pack(anchor="w", pady=(6, 18))

    def variable(self, key):
        if key not in self.vars:
            cls = self.tk.BooleanVar if type(convert.DEFAULTS[key]) is bool else self.tk.StringVar
            self.vars[key] = cls(value=self.cfg[key])
        return self.vars[key]

    def row(self, parent, title, key, choices=None, limits=None, browse=None):
        row = self.ttk.Frame(parent)
        row.pack(fill="x", pady=5)
        self.ttk.Label(row, text=title, width=24).pack(side="left")
        variable = self.variable(key)
        if choices:
            widget = self.ttk.Combobox(row, textvariable=variable, values=choices, state="readonly")
        elif limits:
            widget = self.ttk.Spinbox(row, textvariable=variable, from_=limits[0], to=limits[1], width=10)
        else:
            widget = self.ttk.Entry(row, textvariable=variable)
        widget.pack(side="left", fill="x", expand=True)
        if browse:
            self.ttk.Button(row, text="Pilih…", command=lambda: self.browse(key, browse)).pack(side="left", padx=(8, 0))
        return widget

    def home(self):
        page = self.pages["Konversi"]
        self.label(page, "Mulai dari file Anda", "Konversi gambar atau kompres PDF. File asli tetap tersimpan; hasil berada di folder yang sama.")
        self.selection = self.tk.StringVar(value="Belum ada file dipilih")
        self.ttk.Button(page, text="Pilih gambar atau PDF…", command=self.pick, style="Accent.TButton").pack(anchor="w")
        self.ttk.Label(page, textvariable=self.selection, wraplength=760).pack(anchor="w", pady=(12, 22))
        self.ttk.Label(page, text="Simpan sebagai / tindakan").pack(anchor="w")
        self.output = self.ttk.Combobox(page, values=["avif", "jpg", "pdf", "png", "webp"], state="readonly")
        self.output.set("avif")
        self.output.pack(fill="x", pady=(5, 16))
        self.ttk.Label(page, text="Pilihan kualitas").pack(anchor="w")
        self.preset = self.ttk.Combobox(page, values=list(convert.MODES.values()), state="readonly")
        self.preset.set("Standard")
        self.preset.pack(fill="x", pady=(5, 20))
        self.ttk.Label(page, text="Watermark dan bingkai dapat diatur melalui tab di atas. Keduanya hanya berlaku untuk gambar, termasuk gambar ke PDF; kompres PDF tidak diberi hiasan.", wraplength=750, style="Muted.TLabel").pack(anchor="w")
        self.ttk.Button(page, text="Simpan pengaturan & mulai", command=self.start, style="Accent.TButton").pack(anchor="e", pady=24)

    def watermark(self):
        page = self.pages["Watermark"]
        self.label(page, "Identitas pada setiap gambar", "Gunakan teks atau logo milik Anda. Pengaturan tersimpan juga dipakai saat konversi gambar lewat klik kanan.")
        self.ttk.Checkbutton(page, text="Aktifkan watermark pada konversi gambar", variable=self.variable("watermark_enabled")).pack(anchor="w", pady=(0, 10))
        self.row(page, "Jenis (text / logo)", "watermark_type", choices=["text", "logo"])
        self.row(page, "Teks watermark", "watermark_text")
        self.row(page, "File logo", "watermark_logo", browse="logo")
        self.row(page, "Font (opsional)", "watermark_font", browse="font")
        self.row(page, "Warna teks", "watermark_color", browse="color")
        # Display translated names while preserving stable engine keys.
        self.position = self.tk.StringVar(value=convert.POSITIONS[self.cfg["watermark_position"]])
        row = self.ttk.Frame(page); row.pack(fill="x", pady=5)
        self.ttk.Label(row, text="Posisi", width=24).pack(side="left")
        self.ttk.Combobox(row, textvariable=self.position, values=list(convert.POSITIONS.values()), state="readonly").pack(fill="x", expand=True)
        self.row(page, "Lebar (% gambar)", "watermark_scale", limits=(1, 90))
        self.row(page, "Opasitas (%)", "watermark_opacity", limits=(1, 100))
        self.row(page, "Jarak tepi (%)", "watermark_margin", limits=(0, 20))
        self.ttk.Label(page, text="Watermark sengaja mengubah piksel. High Quality lossless menjaga piksel hasil edit, bukan piksel gambar asli.", wraplength=760, style="Muted.TLabel").pack(anchor="w", pady=(14, 0))

    def frame(self):
        page = self.pages["Bingkai"]
        self.label(page, "Bingkai sederhana, hasil lebih rapi", "Tambahkan bingkai warna polos di luar gambar. Foto tidak dipotong; dimensi hasil bertambah sesuai ketebalan bingkai.")
        self.ttk.Checkbutton(page, text="Aktifkan bingkai pada konversi gambar", variable=self.variable("frame_enabled")).pack(anchor="w", pady=(0, 16))
        self.row(page, "Ketebalan (% sisi pendek)", "frame_width", limits=(1, 20))
        self.row(page, "Warna bingkai", "frame_color", browse="color")
        self.ttk.Label(page, text="Watermark ditempatkan pada foto lebih dahulu, kemudian bingkai ditambahkan. Tidak berlaku untuk kompresi PDF.", style="Muted.TLabel", wraplength=760).pack(anchor="w", pady=22)

    def quality(self):
        page = self.pages["Kualitas"]
        self.label(page, "Sesuaikan ukuran dan kualitas", "High Quality mempertahankan resolusi gambar. Standard dan Small Size mengikuti batas di bawah; gambar kecil tidak diperbesar.")
        self.row(page, "Standard: sisi maks. (px)", "standard_edge", limits=(1, 16384))
        self.row(page, "Small Size: sisi maks. (px)", "small_edge", limits=(1, 16384))
        self.row(page, "AVIF Standard (1–99)", "standard_quality", limits=(1, 99))
        self.row(page, "AVIF Small (1–99)", "small_quality", limits=(1, 99))
        self.row(page, "AVIF speed (0 = terpadat)", "speed", limits=(0, 10))
        self.row(page, "Batas thread", "threads", limits=(1, 64))
        self.row(page, "PDF Standard: resolusi", "compress_standard_dpi", limits=(36, 600))
        self.row(page, "PDF Small: resolusi", "compress_small_dpi", limits=(36, 600))
        self.row(page, "PDF Standard: kualitas", "compress_standard_quality", limits=(1, 95))
        self.row(page, "PDF Small: kualitas", "compress_small_quality", limits=(1, 95))
        self.ttk.Label(page, text="Resolusi PDF adalah batas pengolahan gambar berdasarkan ukuran halaman. Teks tetap berupa teks. Nilai kualitas lebih tinggi biasanya menghasilkan file lebih besar.", style="Muted.TLabel", wraplength=760).pack(anchor="w", pady=(14, 0))

    def application(self):
        page = self.pages["Aplikasi"]
        self.label(page, "Praktix di komputer Anda", "Konversi gambar dan kompres PDF · Dikembangkan oleh Endy Ardhie · Lisensi MIT")
        self.ttk.Label(page, text="Pengaturan dan hasil pemrosesan berada di komputer Anda.", wraplength=750).pack(anchor="w", pady=(0, 12))
        self.ttk.Label(page, text="Lokasi pengaturan:\n" + str(convert.user_directory("config")), style="Muted.TLabel", wraplength=750).pack(anchor="w", pady=8)
        self.ttk.Label(page, text="Lokasi log:\n" + str(convert.user_directory("cache")), style="Muted.TLabel", wraplength=750).pack(anchor="w", pady=8)
        self.ttk.Button(page, text="Kembalikan pengaturan bawaan", command=self.reset).pack(anchor="w", pady=(20, 12))
        self.ttk.Separator(page).pack(fill="x", pady=18)
        self.ttk.Label(page, text="Hapus Praktix", style="Heading.TLabel").pack(anchor="w")
        self.ttk.Label(page, text="Hapus aplikasi, pintasan, dan menu klik kanan. File asli, hasil konversi, pengaturan, serta log tetap tersimpan.", wraplength=750, style="Muted.TLabel").pack(anchor="w", pady=(8, 14))
        self.ttk.Button(page, text="Hapus Praktix…", command=self.uninstall).pack(anchor="w")

    def browse(self, key, kind):
        from tkinter import filedialog, colorchooser
        if kind == "color":
            result = colorchooser.askcolor(color=self.variable(key).get(), parent=self.root)[1]
        else:
            filetypes = [("Logo PNG / WebP / JPG", "*.png *.webp *.jpg *.jpeg")] if kind == "logo" else [("Font TTF / OTF", "*.ttf *.otf")]
            result = filedialog.askopenfilename(parent=self.root, title="Pilih logo" if kind == "logo" else "Pilih font", filetypes=filetypes)
        if result:
            self.variable(key).set(result)

    def pick(self):
        from tkinter import filedialog, messagebox
        files = filedialog.askopenfilenames(parent=self.root, title="Pilih gambar atau PDF", filetypes=[("Gambar dan PDF", "*.jpg *.jpeg *.png *.webp *.avif *.pdf")])
        if not files:
            return
        pdf = [Path(name).suffix.lower() == ".pdf" for name in files]
        if any(pdf) and not all(pdf):
            messagebox.showerror("Praktix", "Pilih satu kelompok gambar atau satu kelompok PDF.", parent=self.root)
            return
        self.files = files
        self.selection.set(str(len(files)) + " file dipilih · " + Path(files[0]).name)
        choices = ["compress-pdf"] if all(pdf) else ["avif", "jpg", "pdf", "png", "webp"]
        self.output.configure(values=choices)
        self.output.set(choices[0])

    def values(self):
        values = convert.DEFAULTS.copy() if getattr(self, 'reset_requested', False) else self.cfg.copy()
        for key, variable in self.vars.items():
            value = variable.get()
            values[key] = int(value) if type(convert.DEFAULTS[key]) is int else value
        values["watermark_position"] = next(key for key, text in convert.POSITIONS.items() if text == self.position.get())
        return convert.validate_settings(values)

    def save(self):
        from tkinter import messagebox
        try:
            values = self.values()
            # Validate the selected decoration on a disposable image before saving.
            convert.apply_edits(convert.Image.new("RGBA", (320, 240), "#142D45"), values)
            self.cfg = convert.save_settings(values)
            self.reset_requested = False
        except Exception as exc:
            messagebox.showerror("Pengaturan belum disimpan", str(exc), parent=self.root)
            return False
        self.status.set("Tersimpan. Pengaturan dipakai juga oleh menu klik kanan.")
        return True

    def start(self):
        from tkinter import messagebox
        if not self.files:
            messagebox.showinfo("Praktix", "Pilih gambar atau PDF terlebih dahulu.", parent=self.root)
            return
        if not self.save():
            return
        mode = next(key for key, text in convert.MODES.items() if text == self.preset.get())
        self.result = ["--format", self.output.get(), mode, "--", *self.files]
        self.root.destroy()

    def reset(self):
        from tkinter import messagebox
        if messagebox.askyesno("Praktix", "Kembalikan seluruh pengaturan ke nilai bawaan? Klik Simpan untuk menerapkannya.", parent=self.root):
            for key, variable in self.vars.items():
                variable.set(convert.DEFAULTS[key])
            self.position.set(convert.POSITIONS[convert.DEFAULTS["watermark_position"]])
            self.reset_requested = True
            self.status.set("Nilai bawaan ditampilkan. Klik Simpan pengaturan untuk menerapkan.")

    def uninstall(self):
        from tkinter import messagebox
        if not messagebox.askyesno("Hapus Praktix", "Hapus aplikasi, pintasan, dan menu klik kanan Praktix?\n\nFile asli, hasil konversi, pengaturan, dan log tetap tersimpan.", parent=self.root):
            return
        try:
            command = uninstall_command()
            if convert.windows():
                subprocess.Popen(command)
            else:
                result = subprocess.run(command, capture_output=True, text=True, check=True)
                messagebox.showinfo("Praktix dihapus", "Aplikasi dan pintasan telah dihapus.\nSetelah aktivitas salin/pindah file selesai, mulai ulang Nemo agar menu klik kanan diperbarui.", parent=self.root)
        except Exception as exc:
            messagebox.showerror("Belum dapat menghapus Praktix", str(exc), parent=self.root)
            return
        self.root.destroy()

    def close(self):
        from tkinter import messagebox
        try:
            changed = self.values() != self.cfg
        except (ValueError, self.tk.TclError):
            changed = True
        if changed:
            answer = messagebox.askyesnocancel("Praktix", "Simpan perubahan pengaturan sebelum menutup?", parent=self.root)
            if answer is None or (answer and not self.save()):
                return
        self.root.destroy()


def main():
    if sys.argv[1:] == ["--self-check"]:
        return self_check()
    if not sys.argv[1:] or sys.argv[1:] in (["--settings"], ["--uninstall"]):
        import tkinter as tk
        root = tk.Tk(className="Praktix")
        app = App(root, "Aplikasi" if sys.argv[1:] == ["--uninstall"] else "Watermark" if sys.argv[1:] == ["--settings"] else "Konversi")
        root.mainloop()
        if not app.result:
            return 0
        sys.argv[1:] = app.result
    return convert.main()


if __name__ == "__main__":
    raise SystemExit(main())
