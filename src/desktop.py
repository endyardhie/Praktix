"""Praktix settings only; file processing is launched by the context menus."""
import importlib
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.request
import convert

VERSION = "0.5.2"
RELEASES_URL = "https://api.github.com/repos/endyardhie/Praktix/releases"
DOWNLOAD_PREFIX = "https://github.com/endyardhie/Praktix/releases/download/"


def version_tuple(text):
    match = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", text)
    return tuple(map(int, match.groups())) if match else None


def find_update(releases, current=VERSION, windows=False):
    """Newest published release above `current` that ships this platform's installer, else None."""
    best, newest = None, version_tuple(current)
    for release in releases:
        version = version_tuple(release.get("tag_name", ""))
        if release.get("draft") or not version or version <= newest:
            continue
        wanted = "Praktix-%d.%d.%d-Windows-x64-Setup.exe" % version if windows else "install-praktix.sh"
        for asset in release.get("assets", []):
            if asset.get("name") == wanted:
                best, newest = dict(asset, version="%d.%d.%d" % version), version
    return best


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Praktix", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def download_update(asset):
    """Download the installer and refuse it unless GitHub's SHA-256 digest matches."""
    url, digest = asset.get("browser_download_url", ""), asset.get("digest") or ""
    if not url.startswith(DOWNLOAD_PREFIX) or not digest.startswith("sha256:"):
        raise RuntimeError("File update tidak dapat diverifikasi")
    data = fetch(url)
    if "sha256:" + hashlib.sha256(data).hexdigest() != digest:
        raise RuntimeError("Checksum file update tidak sesuai")
    path = Path(tempfile.mkdtemp(prefix="praktix-update-")) / asset["name"]
    path.write_bytes(data)
    return path


def install_update(asset):
    path = download_update(asset)
    if convert.windows():
        # Setup closes Praktix, replaces it, then reopens it because of /update=1.
        subprocess.Popen([str(path), "/SILENT", "/CLOSEAPPLICATIONS", "/update=1"])
        return
    # shortcut: --no-deps because a GUI has no terminal for sudo; a release needing new packages fails with the message below.
    result = subprocess.run(["bash", str(path), "--no-deps"], capture_output=True, text=True, errors="replace")
    if result.returncode:
        raise RuntimeError("Installer gagal. Jalankan di terminal: bash " + str(path) + "\n\n" + (result.stderr or result.stdout)[-600:])


def parse_cosmic_output_info(kdl_text):
    """Parse `cosmic-randr list --kdl` and return (scale, width) for the primary enabled output."""
    fallback = None
    in_output = False
    enabled = False
    primary = False
    scale = None
    mode_width = None

    def flush():
        nonlocal fallback
        if in_output and enabled and scale is not None:
            info = (scale, mode_width)
            if primary:
                return info
            if fallback is None:
                fallback = info
        return None

    for raw_line in kdl_text.splitlines():
        line = raw_line.strip()
        if line.startswith("output "):
            found = flush()
            if found is not None:
                return found
            in_output = True
            enabled = "enabled=#true" in line
            primary = False
            scale = None
            mode_width = None
        elif in_output:
            if line.startswith("scale "):
                try:
                    value = float(line.split()[1])
                    if 0.5 <= value <= 4.0:
                        scale = value
                except (IndexError, ValueError):
                    pass
            elif line.startswith("xwayland_primary ") and "#true" in line:
                primary = True
            elif line.startswith("mode ") and "current=#true" in line:
                parts = line.split()
                if len(parts) >= 3 and parts[1].isdigit():
                    mode_width = int(parts[1])
    found = flush()
    return found if found is not None else fallback


def parse_xft_dpi(xrdb_text):
    match = re.search(r"^\s*Xft\.dpi\s*:\s*([0-9]+(?:\.[0-9]+)?)\s*$", xrdb_text, re.MULTILINE)
    if not match:
        return None
    try:
        value = float(match.group(1))
    except ValueError:
        return None
    return value if 48.0 <= value <= 480.0 else None


def _clamp_scale(value):
    return max(1.0, min(3.0, float(value)))


def detect_ui_scale(root=None):
    """Detect Linux HiDPI scale factor without double-scaling compositor-scaled XWayland."""
    if convert.windows():
        return 1.0
    override = os.environ.get("PRAKTIX_SCALE", "").strip()
    if override:
        try:
            return _clamp_scale(float(override))
        except ValueError:
            pass
    gdk_scale = os.environ.get("GDK_SCALE", "").strip()
    if gdk_scale:
        try:
            value = float(gdk_scale)
            if value > 1.0:
                return _clamp_scale(value)
        except ValueError:
            pass
    if shutil.which("xrdb"):
        try:
            xrdb = subprocess.run(["xrdb", "-query"], capture_output=True, text=True, timeout=2)
            if xrdb.returncode == 0:
                dpi = parse_xft_dpi(xrdb.stdout)
                if dpi and dpi > 110.0:
                    return _clamp_scale(dpi / 96.0)
        except (OSError, subprocess.SubprocessError):
            pass
    if shutil.which("cosmic-randr"):
        try:
            out = subprocess.run(["cosmic-randr", "list", "--kdl"], capture_output=True, text=True, timeout=2)
            if out.returncode == 0:
                info = parse_cosmic_output_info(out.stdout)
                if info is not None:
                    cosmic_scale, mode_width = info
                    if cosmic_scale > 1.0:
                        if root is not None and mode_width:
                            try:
                                screen_w = int(root.winfo_screenwidth())
                                # If XWayland reports logical width (already scaled by compositor), avoid double scaling.
                                if screen_w < mode_width * 0.85:
                                    return 1.0
                            except Exception:
                                pass
                        return _clamp_scale(cosmic_scale)
        except (OSError, subprocess.SubprocessError):
            pass
    if root is not None:
        try:
            tk_dpi = float(root.winfo_fpixels("1i"))
            if tk_dpi > 110.0:
                return _clamp_scale(tk_dpi / 96.0)
        except Exception:
            pass
    return 1.0


def apply_ui_scale(root):
    scale = detect_ui_scale(root)
    if not convert.windows():
        try:
            root.tk.call("tk", "scaling", (96.0 / 72.0) * scale)
        except Exception:
            pass
    return scale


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
        has_nautilus = (data / "nautilus-python/extensions/nautilus_praktix.py").is_file()
        if not has_nemo and not has_cosmic and not has_nautilus:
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
        self.scale = apply_ui_scale(root)
        font_family = "Segoe UI" if convert.windows() else "Sans"
        self.vars = {}
        self.preview_job = None
        try:
            self.cfg = convert.settings()
            warning = ""
        except (ValueError, OSError) as exc:
            self.cfg = convert.DEFAULTS.copy()
            warning = "Pengaturan lama bermasalah: " + str(exc) + ". Nilai bawaan ditampilkan; file lama dicadangkan saat disimpan."
        root.title("Pengaturan Praktix — File Beres. Kerja Praktis.")
        win_w, win_h = self.px(1100), self.px(780)
        try:
            screen_w = int(root.winfo_screenwidth())
            screen_h = int(root.winfo_screenheight())
            if screen_w > 0 and screen_h > 0:
                win_w = min(win_w, int(screen_w * 0.92))
                win_h = min(win_h, int(screen_h * 0.90))
        except Exception:
            pass
        root.geometry(f"{win_w}x{win_h}")
        root.minsize(min(self.px(1020), win_w), min(self.px(720), win_h))
        root.configure(background="#F3F7F8")
        convert.window_icon(root)
        root.option_add("*TCombobox*Listbox.font", (font_family, 10))
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TFrame", background="#F3F7F8")
        style.configure("TLabel", background="#F3F7F8", foreground="#142D45", font=(font_family, 10))
        style.configure("Title.TLabel", font=(font_family, 24, "bold"))
        style.configure("Heading.TLabel", font=(font_family, 15, "bold"))
        style.configure("Muted.TLabel", foreground="#51697A")
        style.configure("TButton", font=(font_family, 10), padding=(self.px(14), self.px(8)))
        style.configure("Accent.TButton", background="#087F83", foreground="white")
        style.map("Accent.TButton", background=[("active", "#096A70")])
        style.configure("TCheckbutton", background="#F3F7F8", font=(font_family, 10), indicatorsize=self.px(15))
        style.configure("TEntry", padding=(self.px(6), self.px(4)))
        style.configure("TCombobox", arrowsize=self.px(14), padding=(self.px(6), self.px(4)))
        style.configure("TSpinbox", arrowsize=self.px(12), padding=(self.px(6), self.px(4)))
        style.configure("TNotebook", background="#F3F7F8", borderwidth=0)
        style.configure("TNotebook.Tab", padding=(self.px(14), self.px(10)), font=(font_family, 10))
        header = ttk.Frame(root, padding=(self.px(26), self.px(20), self.px(26), self.px(12)))
        header.pack(fill="x")
        bundle = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        logo = bundle / "logo.png"
        if logo.is_file():
            logo_size = self.px(64)
            with convert.Image.open(logo) as opened_logo:
                resized_logo = opened_logo.convert("RGBA")
                resized_logo.thumbnail((logo_size, logo_size), convert.Image.Resampling.LANCZOS)
                logo_png = io.BytesIO()
                resized_logo.save(logo_png, format="PNG")
            self.logo = tk.PhotoImage(data=base64.b64encode(logo_png.getvalue()))
            ttk.Label(header, image=self.logo).pack(side="left", padx=(0, self.px(16)))
        title = ttk.Frame(header)
        title.pack(side="left")
        ttk.Label(title, text="Praktix", style="Title.TLabel").pack(anchor="w")
        ttk.Label(title, text="Atur di sini. Proses file melalui klik kanan.", style="Muted.TLabel").pack(anchor="w")
        updates = ttk.Frame(header)
        updates.pack(side="right")
        ttk.Label(updates, text="v" + VERSION, style="Muted.TLabel").pack(anchor="e")
        self.update_status = tk.StringVar()
        ttk.Label(updates, textvariable=self.update_status, style="Muted.TLabel").pack(anchor="e")
        self.update_button = ttk.Button(updates, text="Update software", style="Accent.TButton", command=self.update_software)
        self.update_asset = None
        body = ttk.Frame(root, padding=(self.px(24), 0, self.px(24), 0))
        body.pack(fill="both", expand=True)
        self.book = ttk.Notebook(body)
        self.book.pack(side="left", fill="both", expand=True)
        preview = ttk.Frame(body, width=self.px(270), padding=(self.px(18), self.px(12), 0, 0))
        preview.pack(side="right", fill="y")
        preview.pack_propagate(False)
        ttk.Label(preview, text="Pratinjau pengaturan", style="Heading.TLabel").pack(anchor="w")
        ttk.Label(preview, text="Contoh pada ilustrasi, bukan file Anda.", wraplength=self.px(250), style="Muted.TLabel").pack(anchor="w", pady=(self.px(8), self.px(14)))
        self.preview_label = ttk.Label(preview)
        self.preview_label.pack(anchor="center", pady=self.px(8))
        self.preview_status = tk.StringVar()
        ttk.Label(preview, textvariable=self.preview_status, wraplength=self.px(245), style="Muted.TLabel").pack(anchor="w", pady=self.px(10))
        ttk.Separator(preview).pack(fill="x", pady=self.px(16))
        ttk.Label(preview, text="Cara menggunakan", font=(font_family, 11, "bold")).pack(anchor="w")
        ttk.Label(preview, text="1. Atur dan simpan konfigurasi.\n\n2. Pilih file di file manager / Explorer.\n\n3. Klik kanan → Praktix → tindakan yang dibutuhkan.", wraplength=self.px(245), style="Muted.TLabel").pack(anchor="w", pady=self.px(10))
        self.pages = {}
        for name in ("Watermark", "Bingkai", "Gambar", "PDF", "Aplikasi"):
            page = ttk.Frame(self.book, padding=self.px(22))
            self.book.add(page, text=name)
            self.pages[name] = page
        self.watermark()
        self.frame()
        self.image_settings()
        self.pdf_settings()
        self.application()
        self.book.select(self.pages[tab])
        footer = ttk.Frame(root, padding=(self.px(24), self.px(14), self.px(24), self.px(18)))
        footer.pack(fill="x")
        self.status = tk.StringVar(value=warning or "Simpan pengaturan untuk dipakai oleh menu klik kanan.")
        ttk.Label(footer, textvariable=self.status, wraplength=self.px(540), style="Muted.TLabel").pack(side="left", fill="x", expand=True)
        ttk.Button(footer, text="Simpan pengaturan", style="Accent.TButton", command=self.save).pack(side="right")
        self.book.bind("<<NotebookTabChanged>>", self.schedule_preview)
        for variable in [*self.vars.values(), self.position]:
            variable.trace_add("write", self.schedule_preview)
        self.refresh_preview()
        root.bind("<Destroy>", self.cleanup_preview, add="+")
        root.protocol("WM_DELETE_WINDOW", self.close)

    def background(self, work, done):
        """Run `work` off the UI thread; Tk is only touched from the polling callback."""
        result = []
        def run():
            try:
                result.append((work(), None))
            except Exception as exc:
                result.append((None, exc))
        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        def poll():
            if thread.is_alive():
                self.root.after(200, poll)
            else:
                done(*result[0])
        poll()

    def check_update(self):
        self.update_status.set("Memeriksa update…")
        self.background(lambda: find_update(json.loads(fetch(RELEASES_URL)), windows=convert.windows()), self.show_update)

    def show_update(self, asset, error):
        self.update_asset = asset
        if error:
            self.update_status.set("Tidak bisa memeriksa update")
        elif asset:
            self.update_status.set("Versi " + asset["version"] + " tersedia")
            self.update_button.pack(anchor="e", pady=(self.px(4), 0))
        else:
            self.update_status.set("Sudah versi terakhir")

    def update_software(self):
        from tkinter import messagebox
        if self.values() != self.cfg and not messagebox.askyesno("Update Praktix", "Pengaturan yang belum disimpan akan hilang. Lanjutkan update?", parent=self.root):
            return
        self.update_button.state(["disabled"])
        self.update_status.set("Mengunduh dan memasang…")
        self.background(lambda: install_update(self.update_asset), self.finish_update)

    def finish_update(self, _result, error):
        from tkinter import messagebox
        if error:
            self.update_button.state(["!disabled"])
            self.update_status.set("Update gagal")
            messagebox.showerror("Update Praktix", str(error), parent=self.root)
        elif convert.windows():
            self.root.destroy()
        else:
            os.execv(sys.executable, [sys.executable, str(Path(__file__).resolve())])

    def px(self, value):
        return max(1, round(value * self.scale)) if value > 0 else 0

    def label(self, page, title, description):
        self.ttk.Label(page, text=title, style="Heading.TLabel").pack(anchor="w")
        self.ttk.Label(page, text=description, style="Muted.TLabel", wraplength=self.px(610)).pack(anchor="w", pady=(self.px(6), self.px(18)))

    def variable(self, key):
        if key not in self.vars:
            cls = self.tk.BooleanVar if type(convert.DEFAULTS[key]) is bool else self.tk.StringVar
            self.vars[key] = cls(value=self.cfg[key])
        return self.vars[key]

    def row(self, parent, title, key, choices=None, limits=None, browse=None):
        row = self.ttk.Frame(parent)
        row.pack(fill="x", pady=self.px(5))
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
            self.ttk.Button(row, text="Pilih…", command=lambda: self.browse(key, browse)).pack(side="left", padx=(self.px(8), 0))
        return widget

    def watermark(self):
        page = self.pages["Watermark"]
        self.label(page, "Identitas pada setiap gambar", "Atur teks atau logo untuk menu klik kanan Tambahkan Watermark. Aktifkan opsi di bawah jika watermark juga ingin dipakai saat konversi format.")
        self.ttk.Checkbutton(page, text="Terapkan juga saat konversi format gambar", variable=self.variable("watermark_enabled")).pack(anchor="w", pady=(0, self.px(10)))
        self.row(page, "Jenis (text / logo)", "watermark_type", choices=["text", "logo"])
        self.row(page, "Teks watermark", "watermark_text")
        self.row(page, "File logo", "watermark_logo", browse="logo")
        self.row(page, "Font (opsional)", "watermark_font", browse="font")
        self.row(page, "Warna teks", "watermark_color", browse="color")
        # Display translated names while preserving stable engine keys.
        self.position = self.tk.StringVar(value=convert.POSITIONS[self.cfg["watermark_position"]])
        row = self.ttk.Frame(page); row.pack(fill="x", pady=self.px(5))
        self.ttk.Label(row, text="Posisi", width=24).pack(side="left")
        self.ttk.Combobox(row, textvariable=self.position, values=list(convert.POSITIONS.values()), state="readonly").pack(fill="x", expand=True)
        self.row(page, "Lebar (% gambar)", "watermark_scale", limits=(1, 90))
        self.row(page, "Opasitas (%)", "watermark_opacity", limits=(1, 100))
        self.row(page, "Jarak tepi (%)", "watermark_margin", limits=(0, 20))
        self.ttk.Label(page, text="Watermark sengaja mengubah piksel. High Quality lossless menjaga piksel hasil edit, bukan piksel gambar asli.", wraplength=self.px(610), style="Muted.TLabel").pack(anchor="w", pady=(self.px(14), 0))

    def frame(self):
        page = self.pages["Bingkai"]
        self.label(page, "Bingkai sederhana, hasil lebih rapi", "Atur bingkai untuk menu klik kanan Tambahkan Bingkai. Bingkai berada di luar foto, tanpa memotong gambar; dimensi hasil akan bertambah.")
        self.ttk.Checkbutton(page, text="Terapkan juga saat konversi format gambar", variable=self.variable("frame_enabled")).pack(anchor="w", pady=(0, self.px(16)))
        self.row(page, "Ketebalan (% sisi pendek)", "frame_width", limits=(1, 20))
        self.row(page, "Warna bingkai", "frame_color", browse="color")
        self.ttk.Label(page, text="Watermark ditempatkan pada foto lebih dahulu, kemudian bingkai ditambahkan. Tidak berlaku untuk kompresi PDF.", style="Muted.TLabel", wraplength=self.px(610)).pack(anchor="w", pady=self.px(22))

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
        self.ttk.Label(page, text="PNG selalu lossless setelah resize/edit. Watermark dan bingkai sengaja mengubah piksel. Menu khusus Watermark/Bingkai memakai resolusi asli dan mengolah ulang gambar; JPEG tetap lossy.", style="Muted.TLabel", wraplength=self.px(610)).pack(anchor="w", pady=self.px(16))

    def quality_table(self, page, rows):
        grid = self.ttk.Frame(page)
        grid.pack(fill="x", pady=(self.px(20), 0))
        for col, text in enumerate(("Kualitas gambar", "High", "Standard", "Small")):
            self.ttk.Label(grid, text=text).grid(row=0, column=col, sticky="w", padx=(0, self.px(16)), pady=self.px(4))
        for row, (name, *keys) in enumerate(rows, 1):
            self.ttk.Label(grid, text=name).grid(row=row, column=0, sticky="w", pady=self.px(5))
            for col, key in enumerate(keys, 1):
                if key is None:
                    self.ttk.Label(grid, text="Lossless").grid(row=row, column=col, sticky="w")
                else:
                    self.ttk.Spinbox(grid, textvariable=self.variable(key), from_=1,
                                     to=100 if name == "WebP" else 95, width=7).grid(row=row, column=col, sticky="w", padx=(0, self.px(16)), pady=self.px(5))

    def pdf_settings(self):
        page = self.pages["PDF"]
        self.label(page, "Preset PDF", "Semua pekerjaan PDF dijalankan dari klik kanan. High Quality mengoptimalkan dokumen tanpa menurunkan resolusi gambar di dalamnya.")
        self.row(page, "Standard: resolusi gambar", "compress_standard_dpi", limits=(36, 600))
        self.row(page, "Small: resolusi gambar", "compress_small_dpi", limits=(36, 600))
        self.row(page, "Standard: kualitas gambar", "compress_standard_quality", limits=(1, 95))
        self.row(page, "Small: kualitas gambar", "compress_small_quality", limits=(1, 95))
        self.quality_table(page, [("Gambar → PDF", "pdf_high_quality", "pdf_standard_quality", "pdf_small_quality")])
        self.ttk.Label(page, text="Kompresi PDF mempertahankan teks sebagai teks. Resolusi adalah batas pengolahan gambar berdasarkan ukuran halaman. Watermark dan bingkai hanya untuk gambar, bukan kompres PDF.", style="Muted.TLabel", wraplength=self.px(610)).pack(anchor="w", pady=self.px(20))

    def application(self):
        page = self.pages["Aplikasi"]
        self.label(page, "Praktix di komputer Anda", "Konversi gambar dan kompres PDF · Dikembangkan oleh Endy Ardhie · Lisensi MIT")
        self.ttk.Label(page, text="Pengaturan dan hasil pemrosesan berada di komputer Anda.", wraplength=self.px(610)).pack(anchor="w", pady=(0, self.px(12)))
        self.ttk.Label(page, text="Lokasi pengaturan:\n" + str(convert.user_directory("config")), style="Muted.TLabel", wraplength=self.px(610)).pack(anchor="w", pady=self.px(8))
        self.ttk.Label(page, text="Lokasi log:\n" + str(convert.user_directory("cache")), style="Muted.TLabel", wraplength=self.px(610)).pack(anchor="w", pady=self.px(8))
        self.ttk.Button(page, text="Kembalikan pengaturan bawaan", command=self.reset).pack(anchor="w", pady=(self.px(20), self.px(12)))
        self.ttk.Separator(page).pack(fill="x", pady=self.px(18))
        self.ttk.Label(page, text="Hapus Praktix", style="Heading.TLabel").pack(anchor="w")
        self.ttk.Label(page, text="Hapus aplikasi, pintasan, dan menu klik kanan. File asli, hasil konversi, pengaturan, serta log tetap tersimpan.", wraplength=self.px(610), style="Muted.TLabel").pack(anchor="w", pady=(self.px(8), self.px(14)))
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
            rendered.thumbnail((self.px(250), self.px(230)), convert.Image.Resampling.LANCZOS)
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
        app = App(root, "Aplikasi" if sys.argv[1:] == ["--uninstall"] else "Watermark")
        app.check_update()
        root.mainloop()
        return 0
    return convert.main()


if __name__ == "__main__":
    raise SystemExit(main())
