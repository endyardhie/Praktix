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


def fetch(url, progress=None):
    """GET `url`; `progress(done, total)` is called per chunk (total 0 when unknown)."""
    request = urllib.request.Request(url, headers={"User-Agent": "Praktix", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        total = int(response.headers.get("Content-Length") or 0)
        chunks, done = [], 0
        while True:
            chunk = response.read(65536)
            if not chunk:
                return b"".join(chunks)
            chunks.append(chunk)
            done += len(chunk)
            if progress:
                progress(done, total)


def download_update(asset, progress=None):
    """Download the installer and refuse it unless GitHub's SHA-256 digest matches."""
    url, digest = asset.get("browser_download_url", ""), asset.get("digest") or ""
    if not url.startswith(DOWNLOAD_PREFIX) or not digest.startswith("sha256:"):
        raise RuntimeError("File update tidak dapat diverifikasi")
    data = fetch(url, progress)
    if "sha256:" + hashlib.sha256(data).hexdigest() != digest:
        raise RuntimeError("Checksum file update tidak sesuai")
    path = Path(tempfile.mkdtemp(prefix="praktix-update-")) / asset["name"]
    path.write_bytes(data)
    return path


def install_update(asset, progress=None):
    path = download_update(asset, progress)
    if progress:
        progress(None, None)  # installing: the installer reports no measurable progress
    if convert.windows():
        # Setup closes Praktix, replaces it, then reopens it because of /update=1.
        subprocess.Popen([str(path), "/SILENT", "/CLOSEAPPLICATIONS", "/update=1"])
        return
    # shortcut: --no-deps because a GUI has no terminal for sudo; a release needing new packages fails with the message below.
    result = subprocess.run(["bash", str(path), "--no-deps"], capture_output=True, text=True, errors="replace")
    if result.returncode:
        raise RuntimeError("Installer gagal. Jalankan di terminal: bash " + str(path) + "\n\n" + (result.stderr or result.stdout)[-600:])


# iOS-style grouped palette in the Praktix colours. Text pairs keep 4.5:1 contrast or more.
THEMES = {
    "light": {"bg": "#F2F2F7", "card": "#FFFFFF", "line": "#E3E3E8", "text": "#142D45", "muted": "#5C6670",
              "field": "#F2F2F7", "field_focus": "#FFFFFF", "accent": "#087F83", "accent_hover": "#096A70",
              "on_accent": "#FFFFFF", "button": "#E9E9EE", "button_hover": "#DDDDE3", "nav_hover": "#E5E5EA",
              "nav_selected": "#D7EEEC", "danger": "#C62828", "trough": "#E3E3E8", "switch_off": "#D1D1D6",
              "knob": "#FFFFFF", "select": "#BFE3E1"},
    "dark": {"bg": "#000000", "card": "#1C1C1E", "line": "#38383A", "text": "#F2F2F7", "muted": "#A1A1A8",
             "field": "#2C2C2E", "field_focus": "#3A3A3C", "accent": "#2BB5AC", "accent_hover": "#45C8BF",
             "on_accent": "#04201F", "button": "#2C2C2E", "button_hover": "#3A3A3C", "nav_hover": "#1C1C1E",
             "nav_selected": "#123B3A", "danger": "#FF6961", "trough": "#2C2C2E", "switch_off": "#3A3A3C",
             "knob": "#FFFFFF", "select": "#1F5F5B"},
}


def theme_preference():
    try:
        value = json.loads((convert.user_directory("config") / "ui.json").read_text(encoding="utf-8")).get("theme")
    except (OSError, ValueError, AttributeError):
        value = None
    return value if value in ("auto", "light", "dark") else "auto"


def save_theme_preference(value):
    path = convert.user_directory("config") / "ui.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"theme": value}) + "\n", encoding="utf-8")


def system_prefers_dark():
    try:
        if convert.windows():
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
                return winreg.QueryValueEx(key, "AppsUseLightTheme")[0] == 0
        cosmic = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "cosmic/com.system76.CosmicTheme.Mode/v1/is_dark"
        if cosmic.is_file():
            return cosmic.read_text(encoding="utf-8").strip() == "true"
        if ":dark" in os.environ.get("GTK_THEME", ""):
            return True
        if shutil.which("gsettings"):
            result = subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"],
                                    capture_output=True, text=True, timeout=2)
            return "dark" in result.stdout
    except (OSError, subprocess.SubprocessError):
        pass
    return False


def rounded_image(size, radius, fill, under, outline=None):
    """PNG of a rounded rectangle. Opaque, corners in the colour it sits on: ttk blends no alpha."""
    s, (w, h) = 4, size
    image = convert.Image.new("RGB", (w * s, h * s), under)
    convert.ImageDraw.Draw(image).rounded_rectangle((0, 0, w * s - 1, h * s - 1), radius=radius * s, fill=fill,
                                                     outline=outline, width=s if outline else 0)
    png = io.BytesIO()
    image.resize(size, convert.Image.Resampling.LANCZOS).save(png, format="PNG")
    return base64.b64encode(png.getvalue())


def switch_image(width, height, on, colors):
    s = 4
    w, h = width * s, height * s
    image = convert.Image.new("RGB", (w, h), colors["card"])
    draw = convert.ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, w - 1, h - 1), radius=h // 2, fill=colors["accent"] if on else colors["switch_off"])
    margin = 2 * s
    knob = h - 2 * margin
    x = w - margin - knob if on else margin
    draw.ellipse((x, margin, x + knob, margin + knob), fill=colors["knob"])
    png = io.BytesIO()
    image.resize((width, height), convert.Image.Resampling.LANCZOS).save(png, format="PNG")
    return base64.b64encode(png.getvalue())


def swap_element(layout, old, new):
    """Replace element `old` in a ttk layout. Its "border" flag goes too: that draws it over its children."""
    result = []
    for name, options in layout:
        if "children" in options:
            options = dict(options, children=swap_element(options["children"], old, new))
        if name == old:
            name, options = new, {key: value for key, value in options.items() if key != "border"}
        result.append((name, options))
    return result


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
        self.font = "Segoe UI" if convert.windows() else "Sans"
        self.vars = {}
        self.images = {}
        self.preview_job = None
        self.update_progress = (0, 0)
        try:
            self.cfg = convert.settings()
            warning = ""
        except (ValueError, OSError) as exc:
            self.cfg = convert.DEFAULTS.copy()
            warning = "Pengaturan lama bermasalah: " + str(exc) + ". Nilai bawaan ditampilkan; file lama dicadangkan saat disimpan."
        root.title("Pengaturan Praktix — File Beres. Kerja Praktis.")
        win_w, win_h = self.px(1120), self.px(800)
        try:
            screen_w = int(root.winfo_screenwidth())
            screen_h = int(root.winfo_screenheight())
            if screen_w > 0 and screen_h > 0:
                win_w = min(win_w, int(screen_w * 0.92))
                win_h = min(win_h, int(screen_h * 0.90))
        except Exception:
            pass
        root.geometry(f"{win_w}x{win_h}")
        root.minsize(min(self.px(1040), win_w), min(self.px(720), win_h))
        convert.window_icon(root)
        self.style = ttk.Style(root)
        self.style.theme_use("clam")
        self.theme_choice = tk.StringVar(value=theme_preference())
        self.apply_theme()
        self.build_elements()
        px = self.px

        header = ttk.Frame(root, style="Bg.TFrame", padding=(px(24), px(18), px(24), px(12)))
        header.pack(fill="x")
        bundle = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        logo = bundle / "logo.png"
        if logo.is_file():
            logo_size = px(52)
            with convert.Image.open(logo) as opened_logo:
                resized_logo = opened_logo.convert("RGBA")
                resized_logo.thumbnail((logo_size, logo_size), convert.Image.Resampling.LANCZOS)
                logo_png = io.BytesIO()
                resized_logo.save(logo_png, format="PNG")
            self.logo = tk.PhotoImage(data=base64.b64encode(logo_png.getvalue()))
            ttk.Label(header, image=self.logo, style="Bg.TLabel").pack(side="left", anchor="n", padx=(0, px(14)))
        title = ttk.Frame(header, style="Bg.TFrame")
        title.pack(side="left", anchor="n")
        ttk.Label(title, text="Praktix", style="Title.TLabel").pack(anchor="w")
        ttk.Label(title, text="Atur di sini. Proses file melalui klik kanan.", style="BgMuted.TLabel").pack(anchor="w")
        updates = ttk.Frame(header, style="Bg.TFrame")
        updates.pack(side="right")
        ttk.Label(updates, text="Versi " + VERSION, style="BgMuted.TLabel").pack(anchor="e")
        self.update_status = tk.StringVar()
        ttk.Label(updates, textvariable=self.update_status, style="Bg.TLabel").pack(anchor="e")
        self.update_bar = ttk.Progressbar(updates, style="Praktix.Horizontal.TProgressbar", length=px(240), maximum=100)
        self.update_button = ttk.Button(updates, text="Update software", style="Accent.TButton", command=self.update_software)
        self.update_asset = None

        footer = ttk.Frame(root, style="Bg.TFrame", padding=(px(24), px(12), px(24), px(18)))
        footer.pack(side="bottom", fill="x")
        self.status = tk.StringVar(value=warning or "Simpan pengaturan untuk dipakai oleh menu klik kanan.")
        ttk.Label(footer, textvariable=self.status, wraplength=px(560), style="BgMuted.TLabel").pack(side="left", fill="x", expand=True)
        ttk.Button(footer, text="Simpan pengaturan", style="Accent.TButton", command=self.save).pack(side="right")
        body = ttk.Frame(root, style="Bg.TFrame", padding=(px(24), px(4), px(24), 0))
        body.pack(fill="both", expand=True)
        sidebar = ttk.Frame(body, style="Bg.TFrame", width=px(180))
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        names = ("Watermark", "Bingkai", "Gambar", "PDF", "Aplikasi")
        self.page_choice = tk.StringVar(value=tab)
        for name in names:
            ttk.Radiobutton(sidebar, text=name, value=name, variable=self.page_choice, style="Nav.TRadiobutton",
                            command=lambda: self.book.select(self.pages[self.page_choice.get()])).pack(fill="x", pady=(0, px(4)))
        ttk.Label(sidebar, text="CARA MENGGUNAKAN", style="BgCaption.TLabel").pack(anchor="w", padx=px(12), pady=(px(22), px(6)))
        ttk.Label(sidebar, text="1. Atur lalu simpan.\n2. Pilih file di file manager atau Explorer.\n3. Klik kanan → Praktix.",
                  style="BgMuted.TLabel", wraplength=px(160), justify="left").pack(anchor="w", padx=px(12))
        preview = ttk.Frame(body, style="Card.TFrame", width=px(280), padding=px(18))
        preview.pack(side="right", fill="y", padx=(px(16), 0), pady=(0, px(6)))
        preview.pack_propagate(False)
        ttk.Label(preview, text="Pratinjau", style="CardHeading.TLabel").pack(anchor="w")
        ttk.Label(preview, text="Contoh pada ilustrasi, bukan file Anda.", wraplength=px(240), style="Muted.TLabel").pack(anchor="w", pady=(px(4), px(14)))
        self.preview_label = ttk.Label(preview)
        self.preview_label.pack(anchor="center", pady=px(8))
        self.preview_status = tk.StringVar()
        ttk.Label(preview, textvariable=self.preview_status, wraplength=px(240), style="Muted.TLabel").pack(anchor="w", pady=px(10))
        self.book = ttk.Notebook(body, style="Hidden.TNotebook")
        self.book.pack(side="left", fill="both", expand=True, padx=(px(16), 0))
        self.pages, self.content, self.canvases = {}, {}, []
        for name in names:
            self.pages[name] = self.scrollable_page(name)
        self.watermark()
        self.frame()
        self.image_settings()
        self.pdf_settings()
        self.application()
        self.book.select(self.pages[tab])
        self.fluid_labels(body)
        self.book.bind("<<NotebookTabChanged>>", self.tab_changed)
        for variable in [*self.vars.values(), self.position]:
            variable.trace_add("write", self.schedule_preview)
        self.refresh_preview()
        root.bind("<Destroy>", self.cleanup_preview, add="+")
        root.protocol("WM_DELETE_WINDOW", self.close)

    def scrollable_page(self, name):
        """A notebook tab whose content scrolls when the window is shorter than the page."""
        tk, ttk, px = self.tk, self.ttk, self.px
        outer = ttk.Frame(self.book, style="Bg.TFrame")
        canvas = tk.Canvas(outer, highlightthickness=0, borderwidth=0, background=self.colors["bg"])
        bar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview, style="Praktix.Vertical.TScrollbar")
        page = ttk.Frame(canvas, style="Bg.TFrame", padding=(px(2), 0, px(10), px(4)))
        window = canvas.create_window(0, 0, window=page, anchor="nw")
        canvas.configure(yscrollcommand=bar.set)
        canvas.pack(side="left", fill="both", expand=True)

        def fit(_event=None):
            canvas.itemconfigure(window, width=canvas.winfo_width())
            canvas.configure(scrollregion=(0, 0, canvas.winfo_width(), page.winfo_reqheight()))
            if page.winfo_reqheight() > canvas.winfo_height() > 1:
                bar.pack(side="right", fill="y")
            else:
                bar.pack_forget()
                canvas.yview_moveto(0)

        def wheel(event):
            if bar.winfo_ismapped():
                canvas.yview_scroll(-1 if event.num == 4 or event.delta > 0 else 1, "units")
        events = ("<MouseWheel>", "<Button-4>", "<Button-5>")
        canvas.bind("<Configure>", fit)
        page.bind("<Configure>", fit)
        canvas.bind("<Enter>", lambda _e: [canvas.bind_all(e, wheel) for e in events])
        canvas.bind("<Leave>", lambda _e: [canvas.unbind_all(e) for e in events])
        self.book.add(outer, text=name)
        self.content[name] = page
        self.canvases.append(canvas)
        return outer

    def fluid_labels(self, parent):
        """Wrapping labels follow their container's width instead of a fixed pixel width."""
        for child in parent.winfo_children():
            self.fluid_labels(child)
            if child.winfo_class() == "TLabel" and int(str(child.cget("wraplength")) or 0) > 0 and child.winfo_manager() == "pack":
                child.pack_configure(fill="x")
                child.bind("<Configure>", lambda e: e.widget.configure(wraplength=max(1, e.width)), add="+")

    def tab_changed(self, event=None):
        self.page_choice.set(self.book.tab(self.book.select(), "text"))
        self.schedule_preview(event)

    def image(self, name, data):
        # Updating a PhotoImage in place restyles every element that uses it.
        if name in self.images:
            self.images[name].configure(data=data)
        else:
            self.images[name] = self.tk.PhotoImage(data=data)

    def apply_theme(self):
        choice = self.theme_choice.get()
        dark = choice == "dark" or (choice == "auto" and system_prefers_dark())
        c = self.colors = THEMES["dark" if dark else "light"]
        px, f, st = self.px, self.font, self.style
        button, field, nav, pill = (px(40), px(34)), (px(40), px(32)), (px(40), px(38)), (px(40), px(8))
        shapes = {"card": ((px(48), px(48)), px(14), c["card"], c["bg"], c["line"]),
                  "field": (field, px(8), c["field"], c["card"], None),
                  "field_focus": (field, px(8), c["field_focus"], c["card"], c["accent"]),
                  "button": (button, px(9), c["button"], c["card"], None),
                  "button_hover": (button, px(9), c["button_hover"], c["card"], None),
                  "accent": (button, px(9), c["accent"], c["bg"], None),
                  "accent_hover": (button, px(9), c["accent_hover"], c["bg"], None),
                  "accent_disabled": (button, px(9), c["button"], c["bg"], None),
                  "nav": (nav, px(9), c["bg"], c["bg"], None),
                  "nav_hover": (nav, px(9), c["nav_hover"], c["bg"], None),
                  "nav_selected": (nav, px(9), c["nav_selected"], c["bg"], None),
                  "segment": ((px(40), px(34)), px(9), c["field"], c["card"], None),
                  "segment_item": ((px(40), px(28)), px(7), c["field"], c["field"], None),
                  "segment_selected": ((px(40), px(28)), px(7), c["card"], c["field"], c["line"]),
                  "trough": (pill, px(4), c["trough"], c["bg"], None),
                  "pbar": (pill, px(4), c["accent"], c["trough"], None)}
        for name, (size, radius, fill, under, outline) in shapes.items():
            self.image(name, rounded_image(size, radius, fill, under, outline))
        for on in (False, True):
            self.image("switch_on" if on else "switch_off", switch_image(px(44), px(26), on, c))
        st.configure(".", background=c["card"], foreground=c["text"], font=(f, 10), focuscolor=c["accent"],
                     bordercolor=c["field"], lightcolor=c["field"], darkcolor=c["field"], troughcolor=c["trough"],
                     selectbackground=c["select"], selectforeground=c["text"], fieldbackground=c["field"],
                     insertcolor=c["text"], arrowcolor=c["muted"])
        st.configure("Bg.TFrame", background=c["bg"])
        st.configure("Muted.TLabel", foreground=c["muted"])
        st.configure("CardHeading.TLabel", font=(f, 12, "bold"))
        for name, color, font in (("Bg", "text", (f, 10)), ("BgMuted", "muted", (f, 10)), ("Title", "text", (f, 21, "bold")),
                                  ("Heading", "text", (f, 16, "bold")), ("BgCaption", "muted", (f, 8, "bold"))):
            st.configure(name + ".TLabel", background=c["bg"], foreground=c[color], font=font)
        st.configure("TButton", foreground=c["text"], anchor="center")
        st.map("TButton", foreground=[("disabled", c["muted"])], background=[])
        st.configure("Accent.TButton", foreground=c["on_accent"], font=(f, 10, "bold"))
        st.map("Accent.TButton", foreground=[("disabled", c["muted"])])
        st.configure("Danger.TButton", foreground=c["danger"])
        st.configure("Small.TButton", foreground=c["text"], padding=0, width=-6)
        st.configure("TCheckbutton", background=c["card"], foreground=c["text"], padding=(0, px(4)))
        st.map("TCheckbutton", background=[], foreground=[("disabled", c["muted"])])
        st.configure("Nav.TRadiobutton", background=c["bg"], foreground=c["text"], padding=(px(14), px(9)), font=(f, 11))
        st.map("Nav.TRadiobutton", background=[], font=[("selected", (f, 11, "bold"))])
        st.configure("Seg.TRadiobutton", background=c["field"], foreground=c["text"], padding=(px(16), px(4)), anchor="center")
        st.map("Seg.TRadiobutton", background=[], font=[("selected", (f, 10, "bold"))])
        st.configure("Seg.TFrame", background=c["field"])
        for name in ("TEntry", "TCombobox", "TSpinbox"):
            st.configure(name, foreground=c["text"], background=c["field"], bordercolor=c["field"], lightcolor=c["field"],
                         darkcolor=c["field"], arrowsize=px(13))
            st.map(name, fieldbackground=[], foreground=[("disabled", c["muted"])], background=[],
                   selectbackground=[("readonly", c["field"])], selectforeground=[("readonly", c["text"])])
        st.configure("Hidden.TNotebook", background=c["bg"], bordercolor=c["bg"], lightcolor=c["bg"], darkcolor=c["bg"],
                     borderwidth=0, padding=0)
        st.configure("Praktix.Horizontal.TProgressbar", thickness=px(8), background=c["bg"])
        self.root.configure(background=c["bg"])
        for canvas in getattr(self, "canvases", []):
            canvas.configure(background=c["bg"])
        st.configure("Praktix.Vertical.TScrollbar", troughcolor=c["bg"], background=c["switch_off"], bordercolor=c["bg"],
                     lightcolor=c["switch_off"], darkcolor=c["switch_off"], arrowsize=px(8), width=px(8), gripcount=0)
        st.map("Praktix.Vertical.TScrollbar", background=[("active", c["muted"])])
        for option, color in (("background", "card"), ("foreground", "text"), ("selectBackground", "accent"), ("selectForeground", "on_accent")):
            self.root.option_add("*TCombobox*Listbox." + option, c[color])
        self.root.option_add("*TCombobox*Listbox.font", (f, 10))
        if convert.windows():
            try:  # Dark or light title bar to match (Windows 10 2004+ / 11).
                import ctypes
                self.root.update_idletasks()
                value = ctypes.c_int(1 if dark else 0)
                ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.windll.user32.GetParent(self.root.winfo_id()), 20,
                                                           ctypes.byref(value), ctypes.sizeof(value))
            except Exception:
                pass

    def build_elements(self):
        st, im, px = self.style, self.images, self.px

        def element(name, base, *states, border, padding=0):
            # Padding defaults to the border in ttk; containers set their own.
            options = {"border": border, "sticky": "nsew", "padding": padding}
            st.element_create(name, "image", im[base], *[(state, im[image]) for state, image in states], **options)

        element("Card.bg", "card", border=px(15))
        element("Praktix.field", "field", ("focus", "field_focus"), border=px(9), padding=(px(10), px(6), px(6), px(6)))
        element("Praktix.button", "button", ("pressed", "button_hover"), ("active", "button_hover"), border=px(10), padding=(px(14), px(7)))
        element("Praktix.small", "button", ("pressed", "button_hover"), ("active", "button_hover"), border=px(9), padding=(px(12), px(5)))
        element("Praktix.accent", "accent", ("disabled", "accent_disabled"), ("pressed", "accent_hover"), ("active", "accent_hover"),
                border=px(10), padding=(px(18), px(8)))
        element("Nav.bg", "nav", ("selected", "nav_selected"), ("active", "nav_hover"), border=px(10))
        element("Seg.bg", "segment", border=px(10))
        element("Seg.item", "segment_item", ("selected", "segment_selected"), border=px(8))
        element("Praktix.trough", "trough", border=px(4))
        element("Praktix.pbar", "pbar", border=px(4))
        st.element_create("Switch.indicator", "image", im["switch_off"], ("selected", im["switch_on"]), sticky="")
        st.layout("TCombobox", [("Praktix.field", {"sticky": "nsew", "children": [
            ("Combobox.downarrow", {"side": "right", "sticky": "ns"}),
            ("Combobox.padding", {"expand": "1", "sticky": "nsew", "children": [("Combobox.textarea", {"sticky": "nsew"})]})]})])
        for name, old in (("TEntry", "Entry.field"), ("TSpinbox", "Spinbox.field")):
            st.layout(name, swap_element(st.layout(name), old, "Praktix.field"))
        st.layout("TButton", swap_element(st.layout("TButton"), "Button.border", "Praktix.button"))
        st.layout("Danger.TButton", st.layout("TButton"))
        st.layout("Small.TButton", swap_element(st.layout("TButton"), "Praktix.button", "Praktix.small"))
        st.layout("Accent.TButton", swap_element(st.layout("TButton"), "Praktix.button", "Praktix.accent"))
        st.layout("Card.TFrame", [("Card.bg", {"sticky": "nsew"})])
        st.layout("Seg.TFrame", [("Seg.bg", {"sticky": "nsew"})])
        # iOS switch: text on the left, toggle on the right.
        st.layout("TCheckbutton", [("Checkbutton.padding", {"sticky": "nsew", "children": [
            ("Switch.indicator", {"side": "right", "sticky": ""}),
            ("Checkbutton.focus", {"side": "left", "sticky": "w", "children": [("Checkbutton.label", {"sticky": "nsew"})]})]})])
        label = [("Radiobutton.padding", {"sticky": "nsew", "children": [
            ("Radiobutton.focus", {"sticky": "nsew", "children": [("Radiobutton.label", {"sticky": "nsew"})]})]})]
        st.layout("Nav.TRadiobutton", [("Nav.bg", {"sticky": "nsew", "children": label})])
        st.layout("Seg.TRadiobutton", [("Seg.item", {"sticky": "nsew", "children": label})])
        st.layout("Praktix.Vertical.TScrollbar", [("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
            ("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})]})])
        st.layout("Hidden.TNotebook.Tab", [])
        st.layout("Hidden.TNotebook", [("Notebook.client", {"sticky": "nsew"})])
        st.layout("Praktix.Horizontal.TProgressbar", [("Praktix.trough", {"sticky": "nsew", "children": [
            ("Praktix.pbar", {"side": "left", "sticky": "ns"})]})])

    def change_theme(self):
        try:
            save_theme_preference(self.theme_choice.get())
        except OSError:
            pass
        self.apply_theme()

    def background(self, work, done, tick=None):
        """Run `work` off the UI thread; Tk is only touched from the polling callbacks."""
        result = []
        def run():
            try:
                result.append((work(), None))
            except Exception as exc:
                result.append((None, exc))
        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        def poll():
            if tick:
                tick()
            if thread.is_alive():
                self.root.after(100, poll)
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
            self.update_status.set("✓ Sudah versi terakhir")

    def update_software(self):
        from tkinter import messagebox
        if self.values() != self.cfg and not messagebox.askyesno("Update Praktix", "Pengaturan yang belum disimpan akan hilang. Lanjutkan update?", parent=self.root):
            return
        self.update_button.state(["disabled"])
        self.update_progress = (0, self.update_asset.get("size") or 0)
        self.update_bar.configure(mode="determinate", value=0)
        self.update_bar.pack(anchor="e", fill="x", pady=(self.px(6), self.px(6)), before=self.update_button)
        self.show_progress()

        def progress(done, total):
            self.update_progress = (done, total or self.update_asset.get("size") or 0)
        self.background(lambda: install_update(self.update_asset, progress), self.finish_update, tick=self.show_progress)

    def show_progress(self):
        done, total = self.update_progress
        if done is None:
            if str(self.update_bar.cget("mode")) != "indeterminate":
                self.update_bar.configure(mode="indeterminate")
                self.update_bar.start(12)
            self.update_status.set("Memasang versi " + self.update_asset["version"] + "…")
        elif total:
            percent = min(100, done * 100 // total)
            self.update_bar.configure(value=percent)
            self.update_status.set("Mengunduh %d%% · %.1f dari %.1f MB" % (percent, done / 1e6, total / 1e6))
        else:
            self.update_status.set("Mengunduh… %.1f MB" % (done / 1e6))

    def finish_update(self, _result, error):
        from tkinter import messagebox
        self.update_bar.stop()
        if error:
            self.update_bar.pack_forget()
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
        """Page title and description on the background, then the first card for its rows."""
        self.ttk.Label(page, text=title, style="Heading.TLabel").pack(anchor="w")
        self.ttk.Label(page, text=description, style="BgMuted.TLabel", wraplength=self.px(520)).pack(anchor="w", pady=(self.px(4), self.px(12)))
        return self.card(page)

    def card(self, page):
        card = self.ttk.Frame(page, style="Card.TFrame", padding=(self.px(18), self.px(12)))
        card.pack(fill="x", pady=(0, self.px(14)))
        return card

    def variable(self, key):
        if key not in self.vars:
            cls = self.tk.BooleanVar if type(convert.DEFAULTS[key]) is bool else self.tk.StringVar
            self.vars[key] = cls(value=self.cfg[key])
        return self.vars[key]

    def row(self, parent, title, key, choices=None, limits=None, browse=None):
        row = self.ttk.Frame(parent)
        row.pack(fill="x", pady=self.px(5))
        self.ttk.Label(row, text=title, width=22).pack(side="left")
        variable = self.variable(key)
        if choices:
            widget = self.ttk.Combobox(row, textvariable=variable, values=choices, state="readonly")
        elif limits:
            widget = self.ttk.Spinbox(row, textvariable=variable, from_=limits[0], to=limits[1], width=10)
        else:
            widget = self.ttk.Entry(row, textvariable=variable)
        widget.pack(side="left", fill="x", expand=True)
        if browse:
            self.ttk.Button(row, text="Pilih…", style="Small.TButton", command=lambda: self.browse(key, browse)).pack(side="right", padx=(self.px(8), 0), before=widget)
        return widget

    def watermark(self):
        page = self.content["Watermark"]
        card = self.label(page, "Identitas pada setiap gambar", "Atur teks atau logo untuk menu klik kanan Tambahkan Watermark. Aktifkan opsi di bawah jika watermark juga ingin dipakai saat konversi format.")
        self.ttk.Checkbutton(card, text="Terapkan juga saat konversi format gambar", variable=self.variable("watermark_enabled")).pack(fill="x", pady=(0, self.px(8)))
        self.row(card, "Jenis (text / logo)", "watermark_type", choices=["text", "logo"])
        self.row(card, "Teks watermark", "watermark_text")
        self.row(card, "File logo", "watermark_logo", browse="logo")
        self.row(card, "Font (opsional)", "watermark_font", browse="font")
        self.row(card, "Warna teks", "watermark_color", browse="color")
        # Display translated names while preserving stable engine keys.
        self.position = self.tk.StringVar(value=convert.POSITIONS[self.cfg["watermark_position"]])
        row = self.ttk.Frame(card); row.pack(fill="x", pady=self.px(5))
        self.ttk.Label(row, text="Posisi", width=24).pack(side="left")
        self.ttk.Combobox(row, textvariable=self.position, values=list(convert.POSITIONS.values()), state="readonly").pack(fill="x", expand=True)
        self.row(card, "Lebar (% gambar)", "watermark_scale", limits=(1, 90))
        self.row(card, "Opasitas (%)", "watermark_opacity", limits=(1, 100))
        self.row(card, "Jarak tepi (%)", "watermark_margin", limits=(0, 20))
        self.ttk.Label(card, text="Watermark sengaja mengubah piksel. High Quality lossless menjaga piksel hasil edit, bukan piksel gambar asli.", wraplength=self.px(480), style="Muted.TLabel").pack(anchor="w", pady=(self.px(10), self.px(4)))

    def frame(self):
        page = self.content["Bingkai"]
        card = self.label(page, "Bingkai sederhana, hasil lebih rapi", "Atur bingkai untuk menu klik kanan Tambahkan Bingkai. Bingkai berada di luar foto, tanpa memotong gambar; dimensi hasil akan bertambah.")
        self.ttk.Checkbutton(card, text="Terapkan juga saat konversi format gambar", variable=self.variable("frame_enabled")).pack(fill="x", pady=(0, self.px(8)))
        self.row(card, "Ketebalan (% sisi pendek)", "frame_width", limits=(1, 20))
        self.row(card, "Warna bingkai", "frame_color", browse="color")
        self.ttk.Label(card, text="Watermark ditempatkan pada foto lebih dahulu, kemudian bingkai ditambahkan. Tidak berlaku untuk kompresi PDF.", style="Muted.TLabel", wraplength=self.px(480)).pack(anchor="w", pady=(self.px(10), self.px(4)))

    def image_settings(self):
        page = self.content["Gambar"]
        card = self.label(page, "Preset gambar", "Atur kualitas menu konversi. High Quality mempertahankan resolusi asli; Standard dan Small Size mengikuti batas di bawah.")
        self.row(card, "Standard: sisi maks. (px)", "standard_edge", limits=(1, 16384))
        self.row(card, "Small Size: sisi maks. (px)", "small_edge", limits=(1, 16384))
        self.row(card, "AVIF Standard (1–99)", "standard_quality", limits=(1, 99))
        self.row(card, "AVIF Small (1–99)", "small_quality", limits=(1, 99))
        self.row(card, "AVIF speed (0 = terpadat)", "speed", limits=(0, 10))
        self.row(card, "Batas thread", "threads", limits=(1, 64))
        self.quality_table(card, [("JPG", "jpg_high_quality", "jpg_standard_quality", "jpg_small_quality"),
                                  ("WebP", None, "webp_standard_quality", "webp_small_quality")])
        self.ttk.Label(card, text="PNG selalu lossless setelah resize/edit. Watermark dan bingkai sengaja mengubah piksel. Menu khusus Watermark/Bingkai memakai resolusi asli dan mengolah ulang gambar; JPEG tetap lossy.", style="Muted.TLabel", wraplength=self.px(480)).pack(anchor="w", pady=(self.px(10), self.px(4)))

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
        page = self.content["PDF"]
        card = self.label(page, "Preset PDF", "Semua pekerjaan PDF dijalankan dari klik kanan. High Quality mengoptimalkan dokumen tanpa menurunkan resolusi gambar di dalamnya.")
        self.row(card, "Standard: resolusi gambar", "compress_standard_dpi", limits=(36, 600))
        self.row(card, "Small: resolusi gambar", "compress_small_dpi", limits=(36, 600))
        self.row(card, "Standard: kualitas gambar", "compress_standard_quality", limits=(1, 95))
        self.row(card, "Small: kualitas gambar", "compress_small_quality", limits=(1, 95))
        self.quality_table(card, [("Gambar → PDF", "pdf_high_quality", "pdf_standard_quality", "pdf_small_quality")])
        self.ttk.Label(card, text="Kompresi PDF mempertahankan teks sebagai teks. Resolusi adalah batas pengolahan gambar berdasarkan ukuran halaman. Watermark dan bingkai hanya untuk gambar, bukan kompres PDF.", style="Muted.TLabel", wraplength=self.px(480)).pack(anchor="w", pady=(self.px(10), self.px(4)))

    def application(self):
        page, ttk, px = self.content["Aplikasi"], self.ttk, self.px
        card = self.label(page, "Praktix di komputer Anda", "Konversi gambar dan kompres PDF · Dikembangkan oleh Endy Ardhie · Lisensi MIT")
        ttk.Label(card, text="Tampilan", style="CardHeading.TLabel").pack(anchor="w")
        segment = ttk.Frame(card, style="Seg.TFrame", padding=px(3))
        segment.pack(anchor="w", pady=(px(8), px(4)))
        for value, text in (("auto", "Otomatis"), ("light", "Terang"), ("dark", "Gelap")):
            ttk.Radiobutton(segment, text=text, value=value, variable=self.theme_choice, style="Seg.TRadiobutton",
                            command=self.change_theme).pack(side="left")
        ttk.Label(card, text="Otomatis mengikuti mode terang/gelap sistem.", style="Muted.TLabel").pack(anchor="w", pady=(0, px(6)))
        card = self.card(page)
        ttk.Label(card, text="Data Anda", style="CardHeading.TLabel").pack(anchor="w")
        ttk.Label(card, text="Pengaturan dan hasil pemrosesan berada di komputer Anda.", wraplength=px(480)).pack(anchor="w", pady=(px(4), px(8)))
        ttk.Label(card, text="Lokasi pengaturan:\n" + str(convert.user_directory("config")), style="Muted.TLabel", wraplength=px(480)).pack(anchor="w", pady=px(4))
        ttk.Label(card, text="Lokasi log:\n" + str(convert.user_directory("cache")), style="Muted.TLabel", wraplength=px(480)).pack(anchor="w", pady=px(4))
        ttk.Button(card, text="Kembalikan pengaturan bawaan", command=self.reset).pack(anchor="w", pady=(px(12), px(4)))
        card = self.card(page)
        ttk.Label(card, text="Hapus Praktix", style="CardHeading.TLabel").pack(anchor="w")
        ttk.Label(card, text="Hapus aplikasi, pintasan, dan menu klik kanan. File asli, hasil konversi, pengaturan, serta log tetap tersimpan.",
                  wraplength=px(480), style="Muted.TLabel").pack(anchor="w", pady=(px(4), px(10)))
        ttk.Button(card, text="Hapus Praktix…", style="Danger.TButton", command=self.uninstall).pack(anchor="w", pady=(0, px(4)))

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
