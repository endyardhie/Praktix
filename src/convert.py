#!/usr/bin/python3
"""Praktix: shared, validated image conversion for Linux and Windows."""
import argparse
import errno
import io
import json
import os
import re
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import warnings

# Optional user-local PDF dependencies, used when system packages are unavailable.
_vendor = Path(__file__).resolve().parent / "vendor"
if _vendor.is_dir():
    sys.path.insert(0, str(_vendor))

from PIL import Image, ImageOps, ImageCms, ImageDraw, ImageFont

DEFAULTS = {"speed": 0, "threads": 4, "standard_edge": 1920,
            "standard_quality": 60, "small_edge": 1280, "small_quality": 40, "jpg_high_quality": 95,
            "jpg_standard_quality": 85, "jpg_small_quality": 70,
            "pdf_high_quality": 95, "pdf_standard_quality": 85, "pdf_small_quality": 70,
            "webp_standard_quality": 80, "webp_small_quality": 60,
            "compress_standard_dpi": 150, "compress_small_dpi": 96,
            "compress_standard_quality": 80, "compress_small_quality": 60,
            "watermark_enabled": False, "watermark_type": "text",
            "watermark_text": "", "watermark_logo": "", "watermark_font": "",
            "watermark_color": "#FFFFFF", "watermark_opacity": 45,
            "watermark_scale": 25, "watermark_margin": 3,
            "watermark_position": "bottom-right", "frame_enabled": False,
            "frame_width": 2, "frame_color": "#FFFFFF"}
POSITIONS = {"top-left": "Kiri atas", "top-center": "Tengah atas", "top-right": "Kanan atas",
             "center-left": "Kiri tengah", "center": "Tengah", "center-right": "Kanan tengah",
             "bottom-left": "Kiri bawah", "bottom-center": "Tengah bawah", "bottom-right": "Kanan bawah"}
MODES = {"high": "High Quality", "standard": "Standard", "small": "Small Size"}
EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".avif"}
warnings.simplefilter("error", Image.DecompressionBombWarning)


class Cancelled(Exception):
    pass


def windows():
    return sys.platform == "win32"


def user_directory(kind):
    if windows():
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "Praktix"
        return base / kind
    variable = "XDG_CONFIG_HOME" if kind == "config" else "XDG_CACHE_HOME"
    fallback = ".config" if kind == "config" else ".cache"
    return Path(os.environ.get(variable, Path.home() / fallback)) / "praktix"


def find_tool(name):
    if windows():
        # Use the verified bundled codec before anything found in PATH.
        bundle = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        candidate = bundle / "tools" / (name + ".exe")
        if candidate.is_file():
            return str(candidate)
    return shutil.which(name)


def process_options():
    return {"creationflags": subprocess.CREATE_NO_WINDOW} if windows() else {}


def window_icon(window):
    bundle = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    icon = bundle / "app.ico"
    if icon.is_file():
        window.iconbitmap(str(icon))
    else:
        icon = bundle / "logo.png"
        if icon.is_file():
            import tkinter as tk
            window._praktix_icon = tk.PhotoImage(file=str(icon)).subsample(8)
            window.iconphoto(True, window._praktix_icon)


def message(text, error=False):
    if windows():
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        window_icon(root)
        try:
            (messagebox.showerror if error else messagebox.showinfo)("Praktix", text, parent=root)
        finally:
            root.destroy()
        return
    subprocess.run(["zenity", "--error" if error else "--info", "--no-markup",
                    "--title=Praktix", "--width=560", "--text=" + text],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def settings():
    config = user_directory("config") / "config.json"
    result = DEFAULTS.copy()
    if config.exists():
        saved = json.loads(config.read_text(encoding="utf-8"))
        if not isinstance(saved, dict):
            raise ValueError("Konfigurasi harus berupa objek JSON")
        result.update(saved)
    result = validate_settings(result)
    result["threads"] = min(result["threads"], os.cpu_count() or 1)
    return result


def validate_settings(values):
    result = dict(DEFAULTS, **values)
    limits = {"speed": (0, 10), "threads": (1, 64), "standard_edge": (1, 16384),
              "small_edge": (1, 16384), "standard_quality": (1, 99), "small_quality": (1, 99), "jpg_high_quality": (1, 95),
              "jpg_standard_quality": (1, 95), "jpg_small_quality": (1, 95), "pdf_high_quality": (1, 95),
              "pdf_standard_quality": (1, 95), "pdf_small_quality": (1, 95), "webp_standard_quality": (1, 100),
              "webp_small_quality": (1, 100), "compress_standard_dpi": (36, 600),
              "compress_small_dpi": (36, 600), "compress_standard_quality": (1, 95),
              "compress_small_quality": (1, 95), "watermark_opacity": (1, 100),
              "watermark_scale": (1, 90), "watermark_margin": (0, 20), "frame_width": (1, 20)}
    for key, (low, high) in limits.items():
        value = result[key]
        if type(value) is not int or not low <= value <= high:
            raise ValueError("Pengaturan tidak valid: " + key)
    if result["small_edge"] > result["standard_edge"]:
        raise ValueError("small_edge harus <= standard_edge")
    for key in ("watermark_enabled", "frame_enabled"):
        if type(result[key]) is not bool:
            raise ValueError("Pengaturan harus ya/tidak: " + key)
    if result["watermark_type"] not in ("text", "logo") or result["watermark_position"] not in POSITIONS:
        raise ValueError("Jenis atau posisi watermark tidak valid")
    for key in ("watermark_color", "frame_color"):
        if not isinstance(result[key], str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", result[key]):
            raise ValueError("Warna harus dalam bentuk #RRGGBB: " + key)
    for key in ("watermark_text", "watermark_logo", "watermark_font"):
        if not isinstance(result[key], str) or any(ord(char) < 32 for char in result[key]):
            raise ValueError("Teks atau lokasi file tidak valid: " + key)
    if len(result["watermark_text"]) > 200:
        raise ValueError("Teks watermark maksimal 200 karakter")
    if result["watermark_enabled"] and not result["watermark_" + result["watermark_type"]].strip():
        raise ValueError("Isi teks atau pilih logo untuk watermark")
    return result


def save_settings(values):
    """Validate first, then replace atomically; keep the previous file as a backup."""
    values = validate_settings(values)
    config = user_directory("config") / "config.json"
    config.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(prefix=".settings-", dir=config.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(values, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        if config.exists():
            shutil.copy2(config, config.with_suffix(".json.bak"))
        os.replace(name, config)
    finally:
        Path(name).unlink(missing_ok=True)
    return values


def watermark_font(size, cfg):
    if cfg.get("watermark_font"):
        return ImageFont.truetype(cfg["watermark_font"], size)
    import reportlab
    candidates = [Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/segoeui.ttf",
                  Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
                  Path(reportlab.__file__).parent / "fonts/Vera.ttf"]
    for candidate in candidates:
        if candidate.is_file():
            return ImageFont.truetype(str(candidate), size)
    raise ValueError("Font watermark tidak ditemukan; pilih file font TTF/OTF di pengaturan")


def apply_edits(image, cfg):
    """Apply opt-in image decoration after resizing; never used by PDF compression."""
    if not cfg.get("watermark_enabled") and not cfg.get("frame_enabled"):
        return image
    profile = image.info.get("icc_profile")
    image = image.convert("RGBA")
    if cfg.get("watermark_enabled"):
        width, height = image.size
        margin = round(min(width, height) * cfg["watermark_margin"] / 100)
        max_w = min(max(1, round(width * cfg["watermark_scale"] / 100)), max(1, width - margin * 2))
        max_h = max(1, height - margin * 2)
        if cfg["watermark_type"] == "logo":
            with Image.open(cfg["watermark_logo"]) as original:
                if getattr(original, "n_frames", 1) != 1:
                    raise ValueError("Logo watermark harus gambar diam")
                mark = ImageOps.exif_transpose(original).convert("RGBA")
            ratio = min(max_w / mark.width, max_h / mark.height)
            mark = mark.resize((max(1, round(mark.width * ratio)), max(1, round(mark.height * ratio))), Image.Resampling.LANCZOS)
        else:
            text = cfg["watermark_text"].strip()
            if not text:
                raise ValueError("Teks watermark belum diisi")
            font = watermark_font(max(12, min(256, round(width / 20))), cfg)
            box = font.getbbox(text)
            mark = Image.new("RGBA", (max(1, box[2] - box[0] + 4), max(1, box[3] - box[1] + 4)))
            ImageDraw.Draw(mark).text((2 - box[0], 2 - box[1]), text, font=font, fill=cfg["watermark_color"])
            ratio = min(max_w / mark.width, max_h / mark.height)
            mark = mark.resize((max(1, round(mark.width * ratio)), max(1, round(mark.height * ratio))), Image.Resampling.LANCZOS)
        alpha = mark.getchannel("A").point(lambda value: round(value * cfg["watermark_opacity"] / 100))
        mark.putalpha(alpha)
        position = cfg["watermark_position"]
        x = margin if position.endswith("left") else width - margin - mark.width if position.endswith("right") else (width - mark.width) // 2
        y = margin if position.startswith("top") else height - margin - mark.height if position.startswith("bottom") else (height - mark.height) // 2
        image.alpha_composite(mark, (x, y))
    if cfg.get("frame_enabled"):
        border = max(1, round(min(image.size) * cfg["frame_width"] / 100))
        image = ImageOps.expand(image, border=border, fill=cfg["frame_color"])
    image.info.clear()
    if profile:
        image.info["icc_profile"] = profile
    return image


class Progress:
    def __init__(self, mode, count, headless, output_format="avif"):
        self.proc = None
        self.window = None
        self.cancelled = False
        if not headless and windows():
            import tkinter as tk
            from tkinter import ttk
            self.window = tk.Tk()
            self.window.title("Praktix — " + output_format.upper())
            self.window.geometry("560x300")
            self.window.resizable(False, False)
            window_icon(self.window)
            self.window.configure(background="#f1faf6")
            self.window.protocol("WM_DELETE_WINDOW", self.cancel)
            frame = ttk.Frame(self.window, padding=24)
            frame.pack(fill="both", expand=True)
            ttk.Label(frame, text=output_format.upper() + " · " + MODES[mode], font=("Segoe UI", 14, "bold")).pack(anchor="w")
            self.label = tk.StringVar(value="Memproses " + str(count) + " file…")
            ttk.Label(frame, textvariable=self.label, wraplength=510).pack(anchor="w", pady=(12, 8))
            self.bar = ttk.Progressbar(frame, mode="indeterminate")
            self.bar.pack(fill="x")
            self.bar.start(12)
            self.cancel_button = ttk.Button(frame, text="Batalkan", command=self.cancel)
            self.cancel_button.pack(anchor="e", pady=(12, 0))
            self.window.update()
            return
        if not headless:
            self.proc = subprocess.Popen(
                ["zenity", "--progress", "--pulsate", "--auto-close", "--no-markup",
                 "--title=Praktix — " + output_format.upper() + " — " + MODES[mode], "--width=520",
                 "--text=Memproses " + str(count) + " file..."],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                text=True)

    def check(self):
        if self.window:
            self.window.update()
        if self.cancelled:
            raise Cancelled()
        if self.proc and self.proc.poll() is not None:
            raise Cancelled()

    def cancel(self):
        self.cancelled = True
        self.label.set("Membatalkan proses…")
        self.cancel_button.configure(state="disabled")

    def update(self, text):
        self.check()
        if self.window:
            self.label.set(text.replace("\n", " ").replace("\r", " "))
            self.window.update()
        if self.proc:
            try:
                self.proc.stdin.write("# " + text.replace("\n", " ").replace("\r", " ") + "\n")
                self.proc.stdin.flush()
            except (BrokenPipeError, OSError):
                raise Cancelled()

    def close(self):
        if self.window:
            self.bar.stop()
            self.window.destroy()
            self.window = None
        if self.proc:
            try:
                self.proc.stdin.close()
                self.proc.wait(timeout=2)
            except (BrokenPipeError, OSError, subprocess.TimeoutExpired):
                if self.proc.poll() is None:
                    self.proc.terminate()
                    self.proc.wait()


def run(command, progress, log):
    progress.check()
    log.write("COMMAND " + repr(command) + "\n")
    log.flush()
    command = list(command)
    if windows() and command[0] in ("avifenc", "avifdec"):
        command[0] = find_tool(command[0]) or command[0]
    proc = subprocess.Popen(command, stdout=log, stderr=log, **process_options())
    try:
        while proc.poll() is None:
            progress.check()
            time.sleep(0.15)
        progress.check()
        if proc.returncode:
            raise RuntimeError(Path(command[0]).name + " gagal; lihat log")
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


def prepare(source, mode, cfg, output_format="avif"):
    with source.open("rb") as stream:
        header = stream.read(29)
    # Pillow otherwise silently reduces RGB/RGBA 16-bit PNGs to 8-bit.
    if output_format in ("avif", "png", "webp") and mode == "high" and header[:8] == b"\x89PNG\r\n\x1a\n" and len(header) > 24 and header[24] > 8:
        raise ValueError("PNG 16-bit: High Quality dilewati agar tidak menurunkan kedalaman warna")
    with Image.open(source) as original:
        if original.format not in ("JPEG", "PNG", "WEBP"):
            raise ValueError("Isi file bukan JPEG, PNG, atau WebP")
        if getattr(original, "n_frames", 1) != 1:
            raise ValueError("Animasi dilewati; skrip ini untuk gambar diam")
        if output_format in ("avif", "png", "webp") and mode == "high" and original.mode not in ("1", "L", "LA", "P", "RGB", "RGBA"):
            raise ValueError("High Quality memerlukan gambar RGB/grayscale 8-bit; mode " + original.mode + " dilewati")
        image = ImageOps.exif_transpose(original)
        profile = original.info.get("icc_profile")
        # Normalize CMYK JPEGs through their ICC profile for the lossy presets.
        if image.mode == "CMYK":
            if profile:
                srgb = ImageCms.createProfile("sRGB")
                image = ImageCms.profileToProfile(image, ImageCms.ImageCmsProfile(io.BytesIO(profile)), srgb, outputMode="RGB")
                profile = ImageCms.ImageCmsProfile(srgb).tobytes()
            else:
                image = image.convert("RGB")
        alpha = "A" in image.getbands() or "transparency" in image.info
        image = image.convert("RGBA" if alpha else "RGB")
        if mode != "high":
            edge = cfg[mode + "_edge"]
            resampling = getattr(Image, "Resampling", Image)
            image.thumbnail((edge, edge), resampling.LANCZOS)
        # Keep ICC, bake orientation, and omit EXIF/XMP metadata from the PNG.
        image.info.clear()
        if profile:
            image.info["icc_profile"] = profile
        return image


def encoder_args(mode, cfg, modern):
    args = ["avifenc", "--codec", "aom", "--speed", str(cfg["speed"]),
            "--jobs", str(cfg["threads"]), "--depth", "8", "--range", "full"]
    if mode == "high":
        args += ["--lossless", "--yuv", "444", "--cicp", "1/13/0"]
    else:
        args += ["--yuv", "420"]
        quality = cfg[mode + "_quality"]
        if modern:
            args += ["--qcolor", str(quality), "--qalpha", "100"]
        else:
            quantizer = str(round((100 - quality) * 63 / 100))
            args += ["--min", quantizer, "--max", quantizer,
                     "--minalpha", "0", "--maxalpha", "0"]
    return args


def publish(encoded, source, mode, output_format="avif"):
    """No overwrite even when separate jobs target the same name."""
    base = source.stem + "-" + mode
    for index in range(10000):
        suffix = "" if index == 0 else "-" + str(index)
        target = source.with_name(base + suffix + "." + output_format)
        try:
            os.link(encoded, target)
            return target
        except FileExistsError:
            continue
        except OSError as exc:
            if exc.errno not in (errno.EPERM, errno.EOPNOTSUPP, errno.ENOSYS, errno.EXDEV):
                raise
            # FAT/SMB may not support hard links. Exclusive create is still safe.
            try:
                descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            except FileExistsError:
                continue
            try:
                with os.fdopen(descriptor, "wb") as output, encoded.open("rb") as data:
                    shutil.copyfileobj(data, output)
                return target
            except BaseException:
                target.unlink(missing_ok=True)
                raise
    raise RuntimeError("Terlalu banyak hasil dengan nama yang sama")


def encode_pdf(image, encoded, mode, cfg, progress):
    """One image per page, preserving aspect ratio with no margins or cropping."""
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.lib.utils import ImageReader
    from pypdf import PdfReader

    progress.update("Encoding PDF")
    jpeg = io.BytesIO()
    image.save(jpeg, format="JPEG", quality=cfg["pdf_" + mode + "_quality"],
               subsampling=0 if mode == "high" else 2, optimize=True, progressive=True)
    jpeg.seek(0)
    progress.check()
    # Nominal 96 dpi; keep unusually wide/tall pages within the PDF page limit.
    scale = min(72 / 96, 14400 / max(image.size))
    width, height = (edge * scale for edge in image.size)
    canvas = Canvas(str(encoded), pagesize=(width, height), pageCompression=1, invariant=1)
    canvas.setTitle("Converted image")
    canvas.drawImage(ImageReader(jpeg), 0, 0, width=width, height=height)
    canvas.showPage()
    canvas.save()
    progress.check()
    with encoded.open("rb") as stream:
        reader = PdfReader(stream, strict=True)
        if len(reader.pages) != 1:
            raise RuntimeError("Verifikasi PDF gagal: jumlah halaman")
        page = reader.pages[0]
        if abs(float(page.mediabox.width) - width) > 0.01 or abs(float(page.mediabox.height) - height) > 0.01:
            raise RuntimeError("Verifikasi PDF gagal: ukuran halaman")
        objects = page["/Resources"]["/XObject"].get_object()
        images = [obj.get_object() for obj in objects.values() if obj.get_object().get("/Subtype") == "/Image"]
        if len(images) != 1 or (images[0]["/Width"], images[0]["/Height"]) != image.size:
            raise RuntimeError("Verifikasi PDF gagal: dimensi gambar")
        with Image.open(io.BytesIO(images[0].get_data())) as check:
            check.load()
            if check.size != image.size:
                raise RuntimeError("Verifikasi PDF gagal: decode gambar")


def convert(source, mode, cfg, modern, progress, log, output_format="avif", output_tag=None):
    if output_format == "compress-pdf":
        return compress_pdf(source, mode, cfg, progress, log)
    if output_format in ("watermark", "frame"):
        if source.suffix.lower() not in EXTENSIONS:
            raise ValueError("Watermark dan bingkai hanya untuk gambar")
        if mode != "high":
            raise ValueError("Tindakan watermark/bingkai memakai resolusi asli (high)")
        edits = dict(cfg, watermark_enabled=output_format == "watermark", frame_enabled=output_format == "frame")
        if output_format == "watermark" and not edits["watermark_" + edits["watermark_type"]].strip():
            raise ValueError("Isi teks atau pilih logo melalui Pengaturan Praktix terlebih dahulu")
        original_format = source.suffix.lower().lstrip(".")
        return convert(source, "high", edits, modern, progress, log,
                       "jpg" if original_format == "jpeg" else original_format, output_tag=output_format)
    output_tag = output_tag or mode
    if output_format not in ("avif", "jpg", "pdf", "png", "webp"):
        raise ValueError("Format output tidak didukung")
    if source.suffix.lower() not in EXTENSIONS or not source.is_file():
        raise ValueError("File tidak didukung atau tidak ditemukan")
    with tempfile.TemporaryDirectory(prefix=".praktix-", dir=source.parent) as scratch:
        temp = Path(scratch)
        input_source = source
        if source.suffix.lower() == ".avif":
            # Use libavif even on systems whose Pillow has no AVIF plugin.
            info = temp / "avif-info.txt"
            with info.open("w", encoding="utf-8") as metadata:
                run(["avifdec", "--info", str(source)], progress, metadata)
            report = info.read_text(encoding="utf-8", errors="replace")
            log.write(report)
            frames = re.findall(r"^\s*\*\s+\d+ timescales per second.*?,\s*(\d+) frames?\s*$", report, re.MULTILINE)
            depth = re.findall(r"^\s*\*\s+Bit Depth\s*:\s*(\d+)\s*$", report, re.MULTILINE)
            if not frames or not depth:
                raise ValueError("Tidak dapat memverifikasi metadata AVIF")
            if int(frames[-1]) != 1:
                raise ValueError("Animasi AVIF dilewati; skrip ini untuk gambar diam")
            if int(depth[-1]) > 8 and mode == "high" and output_format in ("avif", "png", "webp"):
                raise ValueError("AVIF di atas 8-bit dilewati pada High Quality lossless")
            input_source = temp / "decoded-input.png"
            run(["avifdec", "--depth", "8", str(source), str(input_source)], progress, log)
        image = apply_edits(prepare(input_source, mode, cfg, output_format), cfg)
        png, encoded, decoded = temp / "input.png", temp / ("output." + output_format), temp / "check.png"
        if output_format in ("png", "webp"):
            progress.update("Encoding " + output_format.upper() + ": " + source.name)
            if output_format == "png":
                image.save(encoded, format="PNG", optimize=True, compress_level=9)
            else:
                if max(image.size) > 16383:
                    raise ValueError("WebP maksimum 16383 piksel per sisi; pilih Standard atau Small Size")
                image.save(encoded, format="WEBP", lossless=mode == "high",
                           quality=100 if mode == "high" else cfg["webp_" + mode + "_quality"],
                           method=6, exact=True, icc_profile=image.info.get("icc_profile", b""))
            progress.check()
            with Image.open(encoded) as check:
                check.load()
                if check.format != output_format.upper() or check.size != image.size:
                    raise RuntimeError("Verifikasi format/dimensi gagal")
                if (output_format == "png" or mode == "high") and check.convert("RGBA").tobytes() != image.convert("RGBA").tobytes():
                    raise RuntimeError("Verifikasi lossless gagal: piksel berubah; hasil tidak disimpan")
            progress.check()
            return publish(encoded, source, output_tag, output_format), image.size
        if output_format in ("jpg", "pdf"):
            # JPEG has no alpha channel; composite on white instead of discarding alpha.
            profile = image.info.get("icc_profile")
            if image.mode == "RGBA":
                background = Image.new("RGB", image.size, "white")
                background.paste(image, mask=image.getchannel("A"))
                image = background
            else:
                image = image.convert("RGB")
            if output_format == "pdf":
                # PDF DeviceRGB uses sRGB pixels rather than an untagged source profile.
                if profile:
                    srgb = ImageCms.createProfile("sRGB")
                    image = ImageCms.profileToProfile(image, ImageCms.ImageCmsProfile(io.BytesIO(profile)), srgb, outputMode="RGB")
                encode_pdf(image, encoded, mode, cfg, progress)
                progress.check()
                return publish(encoded, source, output_tag, output_format), image.size
            progress.update("Encoding JPG: " + source.name)
            image.save(encoded, format="JPEG", quality=cfg["jpg_" + mode + "_quality"],
                       subsampling=0 if mode == "high" else 2, optimize=True,
                       progressive=True, icc_profile=profile)
            progress.check()
            with Image.open(encoded) as check:
                check.load()
                if check.format != "JPEG" or check.size != image.size:
                    raise RuntimeError("Verifikasi JPG gagal")
            target = publish(encoded, source, output_tag, output_format)
            return target, image.size
        image.save(png, format="PNG", compress_level=1)
        run(encoder_args(mode, cfg, modern) + [str(png), str(encoded)], progress, log)
        if not encoded.is_file() or not encoded.stat().st_size:
            raise RuntimeError("Encoder tidak menghasilkan AVIF")
        progress.update("Memeriksa hasil: " + source.name)
        run(["avifdec", str(encoded), str(decoded)], progress, log)
        with Image.open(decoded) as check:
            if check.size != image.size:
                raise RuntimeError("Verifikasi dimensi gagal")
            if mode == "high" and check.convert("RGBA").tobytes() != image.convert("RGBA").tobytes():
                raise RuntimeError("Verifikasi lossless gagal: piksel berubah; hasil tidak disimpan")
        progress.check()
        target = publish(encoded, source, output_tag)
    return target, image.size


def compress_pdf(source, mode, cfg, progress, log):
    """Optimize PDF objects and optionally downsample ordinary 8-bit images.

    Text is never rasterized. Masked, indexed, CMYK, inline, and high-bit-depth
    images are retained. Larger results fall back to an unchanged source copy.
    """
    from pypdf import PdfReader, PdfWriter
    if source.suffix.lower() != ".pdf" or not source.is_file():
        raise ValueError("Kompresi PDF memerlukan file .pdf")
    progress.check()
    with source.open("rb") as stream:
        reader = PdfReader(stream)
        if reader.is_encrypted:
            raise ValueError("PDF terenkripsi dilewati; buka proteksinya terlebih dahulu")
        root = reader.trailer["/Root"]
        fields = reader.get_fields() or {}
        if root.get("/Perms") or any(field.get("/FT") == "/Sig" and field.get("/V") for field in fields.values()):
            raise ValueError("PDF bertanda tangan digital dilewati agar tanda tangan tidak rusak")
        pages = len(reader.pages)
        if not pages:
            raise ValueError("PDF tidak memiliki halaman")
        boxes = [tuple(float(x) for x in p.mediabox) for p in reader.pages]
        writer = PdfWriter(clone_from=reader)
        seen = set()
        for number, page in enumerate(writer.pages, 1):
            progress.update("PDF halaman {}/{} — {}".format(number, pages, source.name))
            if mode != "high":
                # A full-page scan is capped to the chosen page-relative DPI.
                # Smaller illustrations are never enlarged.
                cap = max(1, round(max(float(page.mediabox.width), float(page.mediabox.height)) / 72 * cfg["compress_" + mode + "_dpi"]))
                for image in page.images:
                    progress.check()
                    ref = image.indirect_reference
                    if ref is None or ref.idnum in seen:
                        continue
                    seen.add(ref.idnum)
                    obj = ref.get_object()
                    if (obj.get("/SMask") or obj.get("/Mask") or obj.get("/ImageMask")
                            or obj.get("/Decode") or obj.get("/BitsPerComponent") != 8
                            or obj.get("/ColorSpace") not in ("/DeviceRGB", "/DeviceGray")):
                        log.write("SKIP special/masked PDF image: " + image.name + "\n")
                        continue
                    original = image.image
                    if original is None or original.mode not in ("RGB", "L"):
                        continue
                    candidate = original.copy()
                    candidate.thumbnail((cap, cap), getattr(Image, "Resampling", Image).LANCZOS)
                    quality = cfg["compress_" + mode + "_quality"]
                    trial = io.BytesIO()
                    candidate.save(trial, format="JPEG", quality=quality, optimize=True)
                    if len(trial.getvalue()) >= len(image.data):
                        continue
                    image.replace(candidate, quality=quality, optimize=True)
            progress.check()
            page.compress_content_streams()
        # Available on pypdf >= 5; older Mint packages still compress streams.
        if hasattr(writer, "compress_identical_objects"):
            writer.compress_identical_objects()
        with tempfile.TemporaryDirectory(prefix=".praktix-", dir=source.parent) as scratch:
            encoded = Path(scratch) / "compressed.pdf"
            progress.check()
            writer.write(str(encoded))
            progress.check()
            with encoded.open("rb") as check_stream:
                check = PdfReader(check_stream, strict=True)
                if check.is_encrypted or len(check.pages) != pages:
                    raise RuntimeError("Verifikasi PDF gagal: jumlah halaman/proteksi")
                for page, expected in zip(check.pages, boxes):
                    if any(abs(a - b) > 0.01 for a, b in zip(map(float, page.mediabox), expected)):
                        raise RuntimeError("Verifikasi PDF gagal: ukuran halaman berubah")
            if encoded.stat().st_size >= source.stat().st_size:
                log.write("INFO Tidak ada penghematan; gunakan salinan PDF asli.\n")
                shutil.copyfile(source, encoded)
            progress.check()
            target = publish(encoded, source, "compress-" + mode, "pdf")
        return target, (pages, 0)


def main():
    if windows():
        for stream in (sys.stdout, sys.stderr):
            if stream is not None and hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) == 3 and sys.argv[1] == "--request":
        request = Path(sys.argv[2])
        try:
            payload = json.loads(request.read_text(encoding="utf-8"))
            if not isinstance(payload.get("files"), list) or not payload["files"] or not all(isinstance(p, str) for p in payload["files"]):
                raise ValueError("Daftar file tidak valid")
            options = ["--no-gui"] if payload.get("no_gui") is True else []
            sys.argv[1:] = ["--format", payload.get("format", "avif"), payload["mode"], *options, "--", *payload["files"]]
        finally:
            request.unlink(missing_ok=True)
    parser = argparse.ArgumentParser(description="Praktix — konversi gambar dan kompresi PDF")
    parser.add_argument("--format", choices=("avif", "jpg", "pdf", "png", "webp", "compress-pdf", "watermark", "frame"), default="avif", dest="output_format")
    parser.add_argument("mode", choices=MODES)
    parser.add_argument("--no-gui", action="store_true")
    parser.add_argument("files", nargs="+")
    args = parser.parse_args()
    progress = None
    try:
        encoding_avif = args.output_format == "avif" or (args.output_format in ("watermark", "frame") and any(Path(filename).suffix.lower() == ".avif" for filename in args.files))
        required = (["avifenc", "avifdec"] if encoding_avif else []) + ([] if args.no_gui or windows() else ["zenity"])
        if any(Path(filename).suffix.lower() == ".avif" for filename in args.files) and "avifdec" not in required:
            required.append("avifdec")
        for tool in required:
            if not find_tool(tool):
                raise RuntimeError("Program belum terpasang: " + tool)
        if args.output_format in ("pdf", "compress-pdf"):
            try:
                import reportlab
                import pypdf
            except ImportError as exc:
                raise RuntimeError("Dependensi PDF belum tersedia; jalankan ulang installer: " + str(exc))
        cfg = settings()
        modern = False
        if encoding_avif:
            probe = subprocess.run([find_tool("avifenc"), "--help"], capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", check=True, **process_options())
            modern = "--qcolor" in probe.stdout + probe.stderr
        cache = user_directory("cache")
        cache.mkdir(parents=True, exist_ok=True)
        descriptor, name = tempfile.mkstemp(prefix="convert-", suffix=".log", dir=cache)
        logpath = Path(name)
        done, errors, total_in, total_out = [], [], 0, 0
        cancelled = False
        progress = Progress(args.mode, len(args.files), args.no_gui, args.output_format)
        with os.fdopen(descriptor, "w", encoding="utf-8") as log:
            for number, filename in enumerate(args.files, 1):
                source = Path(os.path.abspath(filename))
                try:
                    progress.update("{}/{} — {} (mohon tunggu)".format(number, len(args.files), source.name))
                    before = source.stat().st_size
                    target, size = convert(source, args.mode, cfg, modern, progress, log, args.output_format)
                    after = target.stat().st_size
                    total_in += before
                    total_out += after
                    dimensions = str(size[0]) + " halaman" if args.output_format == "compress-pdf" else "{}×{}".format(*size)
                    line = "{} → {} | {} | {} → {} byte".format(source.name, target.name, dimensions, before, after)
                    done.append(line)
                    log.write("OK " + line + "\n")
                except Cancelled:
                    cancelled = True
                    log.write("DIBATALKAN\n")
                    break
                except Exception as exc:
                    line = source.name + ": " + str(exc)
                    errors.append(line)
                    log.write("GAGAL " + line + "\n")
                log.flush()
        progress.close()
        progress = None
        summary = "{}\nBerhasil: {} | Gagal/dilewati: {}".format(args.output_format.upper() + " — " + MODES[args.mode], len(done), len(errors))
        if cancelled:
            summary += "\nDibatalkan. Hasil yang sudah selesai tetap tersimpan."
        if total_in:
            summary += "\nTotal: {:.1f} KB → {:.1f} KB ({:+.1f}%)".format(total_in / 1024, total_out / 1024, (total_out / total_in - 1) * 100)
        summary += "\n\nHasil ada di folder file asli.\nLog: " + str(logpath)
        if errors:
            summary += "\n\n" + "\n".join(errors[:4])
        print(summary)
        if not args.no_gui:
            message(summary, error=bool(errors) and not done)
        return 130 if cancelled else (1 if errors else 0)
    except Cancelled:
        return 130
    except Exception as exc:
        print(str(exc))
        if not args.no_gui and (windows() or shutil.which("zenity")):
            message(str(exc), error=True)
        return 1
    finally:
        if progress:
            progress.close()


if __name__ == "__main__":
    def stop(_signum, _frame):
        raise Cancelled()
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    raise SystemExit(main())
