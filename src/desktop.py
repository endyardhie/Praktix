"""Praktix settings only; file processing is launched by the context menus."""
import importlib
import base64
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import convert

VERSION = "0.3.0"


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
        app_dir = Path(__file__).resolve().parent
        data = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
        has_nemo = (data / "nemo-python/extensions/nemo_praktix.py").is_file()
        has_cosmic = app_dir.joinpath("cosmic_menu.py").is_file() and (Path.home() / ".local/bin/praktix-menu").is_file()
        if not has_nemo and not has_cosmic:
            raise RuntimeError("Integrasi menu klik kanan Praktix belum terpasang")
        if has_nemo:
            import gi
            gi.require_version("Nemo", "3.0")
            from gi.repository import Nemo
        if has_cosmic and not convert.find_tool("zenity"):
            raise RuntimeError("zenity belum tersedia untuk menu COSMIC Files")
        if not Path(__file__).with_name("uninstall.py").is_file():
            raise RuntimeError("Uninstaller Praktix belum terpasang")
    print(json.dumps({"app": "Praktix", "version": VERSION, "status": "ready"}))
    return 0


class App:
    def __init__(self, root, tab="Watermark"):
        import tkinter as tk
        from tkinter import ttk
        self.tk, self.ttk, self.root = tk, ttk, root
        self.vars = {}
        self.preview_job = None
        try:
            self.cfg = convert.settings()
            warning = ""
        except (ValueError, OSError) as exc:
            self.cfg = convert.DEFAULTS.copy()
            warning = "Pengaturan lama bermasalah: " + str(exc) + ". Nilai bawaan ditampilkan; file lama dicadangkan saat disimpan."
        root.title("Pengaturan Praktix — File Beres. Kerja Praktis.")
        root.geometry("1100x780")
        root.minsize(1020, 720)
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
        ttk.Label(title, text="Atur di sini. Proses file melalui klik kanan.", style="Muted.TLabel").pack(anchor="w")
        ttk.Label(header, text="v" + VERSION + " · Offline", style="Muted.TLabel").pack(side="right")
        body = ttk.Frame(root, padding=(24, 0, 24, 0))
        body.pack(fill="both", expand=True)
        self.book = ttk.Notebook(body)
        self.book.pack(side="left", fill="both", expand=True)
        preview = ttk.Frame(body, width=270, padding=(18, 12, 0, 0))
        preview.pack(side="right", fill="y")
        preview.pack_propagate(False)
        ttk.Label(preview, text="Pratinjau pengaturan", style="Heading.TLabel").pack(anchor="w")
        ttk.Label(preview, text="Contoh pada ilustrasi, bukan file Anda.", wraplength=250, style="Muted.TLabel").pack(anchor="w", pady=(8, 14))
        self.preview_label = ttk.Label(preview)
        self.preview_label.pack(anchor="center", pady=8)
        self.preview_status = tk.StringVar()
        ttk.Label(preview, textvariable=self.preview_status, wraplength=245, style="Muted.TLabel").pack(anchor="w", pady=10)
        ttk.Separator(preview).pack(fill="x", pady=16)
        ttk.Label(preview, text="Cara menggunakan", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        ttk.Label(preview, text="1. Atur dan simpan konfigurasi.\n\n2. Pilih file di Nemo / COSMIC Files / Explorer.\n\n3. Klik kanan → Praktix → tindakan yang dibutuhkan.", wraplength=245, style="Muted.TLabel").pack(anchor="w", pady=10)
        self.pages = {}
        for name in ("Watermark", "Bingkai", "Gambar", "PDF", "Aplikasi"):
            page = ttk.Frame(self.book, padding=22)
            self.book.add(page, text=name)
            self.pages[name] = page
        self.watermark()
        self.frame()
        self.image_settings()
        self.pdf_settings()
        self.application()
        self.book.select(self.pages[tab])
        footer = ttk.Frame(root, padding=(24, 14, 24, 18))
        footer.pack(fill="x")
        self.status = tk.StringVar(value=warning or "Simpan pengaturan untuk dipakai oleh menu klik kanan.")
        ttk.Label(footer, textvariable=self.status, wraplength=540, style="Muted.TLabel").pack(side="left", fill="x", expand=True)
        ttk.Button(footer, text="Simpan pengaturan", style="Accent.TButton", command=self.save).pack(side="right")
        self.book.bind("<<NotebookTabChanged>>", self.schedule_preview)
        for variable in [*self.vars.values(), self.position]:
            variable.trace_add("write", self.schedule_preview)
        self.refresh_preview()
        root.bind("<Destroy>", self.cleanup_preview, add="+")
        root.protocol("WM_DELETE_WINDOW", self.close)

    def label(self, page, title, description):
        self.ttk.Label(page, text=title, style="Heading.TLabel").pack(anchor="w")
        self.ttk.Label(page, text=description, style="Muted.TLabel", wraplength=610).pack(anchor="w", pady=(6, 18))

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

    def watermark(self):
        page = self.pages["Watermark"]
        self.label(page, "Identitas pada setiap gambar", "Atur teks atau logo untuk menu klik kanan Tambahkan Watermark. Aktifkan opsi di bawah jika watermark juga ingin dipakai saat konversi format.")
        self.ttk.Checkbutton(page, text="Terapkan juga saat konversi format gambar", variable=self.variable("watermark_enabled")).pack(anchor="w", pady=(0, 10))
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
        self.ttk.Label(page, text="Watermark sengaja mengubah piksel. High Quality lossless menjaga piksel hasil edit, bukan piksel gambar asli.", wraplength=610, style="Muted.TLabel").pack(anchor="w", pady=(14, 0))

    def frame(self):
        page = self.pages["Bingkai"]
        self.label(page, "Bingkai sederhana, hasil lebih rapi", "Atur bingkai untuk menu klik kanan Tambahkan Bingkai. Bingkai berada di luar foto, tanpa memotong gambar; dimensi hasil akan bertambah.")
        self.ttk.Checkbutton(page, text="Terapkan juga saat konversi format gambar", variable=self.variable("frame_enabled")).pack(anchor="w", pady=(0, 16))
        self.row(page, "Ketebalan (% sisi pendek)", "frame_width", limits=(1, 20))
        self.row(page, "Warna bingkai", "frame_color", browse="color")
        self.ttk.Label(page, text="Watermark ditempatkan pada foto lebih dahulu, kemudian bingkai ditambahkan. Tidak berlaku untuk kompresi PDF.", style="Muted.TLabel", wraplength=610).pack(anchor="w", pady=22)

    def image_settings(self):
        page = self.pages["Gambar"]
        self.label(page, "Preset gambar", "Atur kualitas menu konversi. High Quality mempertahankan resolusi asli; Standard dan Small Size mengikuti batas di bawah.")
        self.row(page, "Standard: sisi maks. (px)", "standard_edge", limits=(1, 16384))
        self.row(page, "Small Size: sisi maks. (px)", "small_edge", limits=(1, 16384))
        self.row(page, "AVIF Standard (1–99)", "standard_quality", limits=(1, 99))
        self.row(page, "AVIF Small (1–99)", "small_quality", limits=(1, 99))
        self.row(page, "AVIF speed (0 = terpadat)", "speed", limits=(0, 10))
        self.row(page, "Batas thread", "threads", limits=(1, 64))
        self.quality_table(page, [("JPG", "jpg_high_quality", "jpg_standard_quality", "jpg_small_quality"),
                                  ("WebP", None, "webp_standard_quality", "webp_small_quality")])
        self.ttk.Label(page, text="PNG selalu lossless setelah resize/edit. Watermark dan bingkai sengaja mengubah piksel. Menu khusus Watermark/Bingkai memakai resolusi asli dan mengolah ulang gambar; JPEG tetap lossy.", style="Muted.TLabel", wraplength=610).pack(anchor="w", pady=16)

    def quality_table(self, page, rows):
        grid = self.ttk.Frame(page)
        grid.pack(fill="x", pady=(20, 0))
        for col, text in enumerate(("Kualitas gambar", "High", "Standard", "Small")):
            self.ttk.Label(grid, text=text).grid(row=0, column=col, sticky="w", padx=(0, 16), pady=4)
        for row, (name, *keys) in enumerate(rows, 1):
            self.ttk.Label(grid, text=name).grid(row=row, column=0, sticky="w", pady=5)
            for col, key in enumerate(keys, 1):
                if key is None:
                    self.ttk.Label(grid, text="Lossless").grid(row=row, column=col, sticky="w")
                else:
                    self.ttk.Spinbox(grid, textvariable=self.variable(key), from_=1,
                                     to=100 if name == "WebP" else 95, width=7).grid(row=row, column=col, sticky="w", padx=(0, 16), pady=5)

    def pdf_settings(self):
        page = self.pages["PDF"]
        self.label(page, "Preset PDF", "Semua pekerjaan PDF dijalankan dari klik kanan. High Quality mengoptimalkan dokumen tanpa menurunkan resolusi gambar di dalamnya.")
        self.row(page, "Standard: resolusi gambar", "compress_standard_dpi", limits=(36, 600))
        self.row(page, "Small: resolusi gambar", "compress_small_dpi", limits=(36, 600))
        self.row(page, "Standard: kualitas gambar", "compress_standard_quality", limits=(1, 95))
        self.row(page, "Small: kualitas gambar", "compress_small_quality", limits=(1, 95))
        self.quality_table(page, [("Gambar → PDF", "pdf_high_quality", "pdf_standard_quality", "pdf_small_quality")])
        self.ttk.Label(page, text="Kompresi PDF mempertahankan teks sebagai teks. Resolusi adalah batas pengolahan gambar berdasarkan ukuran halaman. Watermark dan bingkai hanya untuk gambar, bukan kompres PDF.", style="Muted.TLabel", wraplength=610).pack(anchor="w", pady=20)

    def application(self):
        page = self.pages["Aplikasi"]
        self.label(page, "Praktix di komputer Anda", "Konversi gambar dan kompres PDF · Dikembangkan oleh Endy Ardhie · Lisensi MIT")
        self.ttk.Label(page, text="Pengaturan dan hasil pemrosesan berada di komputer Anda.", wraplength=610).pack(anchor="w", pady=(0, 12))
        self.ttk.Label(page, text="Lokasi pengaturan:\n" + str(convert.user_directory("config")), style="Muted.TLabel", wraplength=610).pack(anchor="w", pady=8)
        self.ttk.Label(page, text="Lokasi log:\n" + str(convert.user_directory("cache")), style="Muted.TLabel", wraplength=610).pack(anchor="w", pady=8)
        self.ttk.Button(page, text="Kembalikan pengaturan bawaan", command=self.reset).pack(anchor="w", pady=(20, 12))
        self.ttk.Separator(page).pack(fill="x", pady=18)
        self.ttk.Label(page, text="Hapus Praktix", style="Heading.TLabel").pack(anchor="w")
        self.ttk.Label(page, text="Hapus aplikasi, pintasan, dan menu klik kanan. File asli, hasil konversi, pengaturan, serta log tetap tersimpan.", wraplength=610, style="Muted.TLabel").pack(anchor="w", pady=(8, 14))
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

    def schedule_preview(self, *_args):
        if self.preview_job is not None:
            self.root.after_cancel(self.preview_job)
        self.preview_job = self.root.after(250, self.refresh_preview)

    def cleanup_preview(self, event):
        if event.widget is self.root and self.preview_job is not None:
            self.root.after_cancel(self.preview_job)
            self.preview_job = None

    def refresh_preview(self):
        if self.preview_job is not None:
            self.root.after_cancel(self.preview_job)
        self.preview_job = None
        try:
            values = self.values()
            page = self.book.tab(self.book.select(), "text")
            values = dict(values, watermark_enabled=page == "Watermark" or values["watermark_enabled"],
                          frame_enabled=page == "Bingkai" or values["frame_enabled"])
            placeholder = values["watermark_enabled"] and values["watermark_type"] == "text" and not values["watermark_text"].strip()
            if placeholder:
                values["watermark_text"] = "Contoh Watermark"
            if values["watermark_enabled"] and values["watermark_type"] == "logo" and not values["watermark_logo"]:
                raise ValueError("Pilih logo untuk melihat pratinjau.")
            # Synthetic sample only. No selected source file is opened or published here.
            sample = convert.Image.new("RGB", (480, 320), "#D9ECEB")
            draw = convert.ImageDraw.Draw(sample)
            draw.rounded_rectangle((30, 30, 450, 290), radius=22, fill="#087F83")
            draw.rounded_rectangle((70, 65, 205, 255), radius=14, fill="#89DCD0")
            draw.rounded_rectangle((235, 90, 408, 112), radius=6, fill="#F4FAF9")
            draw.rounded_rectangle((235, 137, 370, 152), radius=4, fill="#A5E1D9")
            draw.rounded_rectangle((235, 178, 405, 193), radius=4, fill="#A5E1D9")
            rendered = convert.apply_edits(sample, values)
            self.preview_size = rendered.size
            rendered.thumbnail((250, 230), convert.Image.Resampling.LANCZOS)
            # Use Tk's PNG support so Linux needs no extra Pillow ImageTk package.
            png = io.BytesIO()
            rendered.save(png, format="PNG")
            self.preview_photo = self.tk.PhotoImage(data=base64.b64encode(png.getvalue()))
            self.preview_label.configure(image=self.preview_photo)
            self.preview_status.set("Ilustrasi sementara; teks contoh belum disimpan." if placeholder else "Pratinjau mengikuti isian saat ini. Klik Simpan untuk menerapkannya pada menu klik kanan.")
        except Exception as exc:
            self.preview_label.configure(image="")
            self.preview_size = None
            self.preview_status.set("Pratinjau: " + str(exc))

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
            if not values["watermark_enabled"] and values["watermark_" + values["watermark_type"]].strip():
                convert.apply_edits(convert.Image.new("RGBA", (320, 240), "#142D45"),
                                    dict(values, watermark_enabled=True, frame_enabled=False))
            self.cfg = convert.save_settings(values)
            self.reset_requested = False
        except Exception as exc:
            messagebox.showerror("Pengaturan belum disimpan", str(exc), parent=self.root)
            return False
        self.status.set("Tersimpan. Pilih file → klik kanan → Praktix untuk memproses.")
        self.refresh_preview()
        return True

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
                messagebox.showinfo("Praktix dihapus", "Aplikasi dan pintasan telah dihapus.\nSetelah aktivitas salin/pindah file selesai, mulai ulang Nemo atau tutup lalu buka kembali COSMIC Files agar menu klik kanan diperbarui.", parent=self.root)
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
        App(root, "Aplikasi" if sys.argv[1:] == ["--uninstall"] else "Watermark")
        root.mainloop()
        return 0
    return convert.main()


if __name__ == "__main__":
    raise SystemExit(main())
