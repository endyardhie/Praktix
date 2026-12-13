"""Nemo context submenu. Encoding runs outside the file-manager process."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import gi
gi.require_version("Nemo", "3.0")
from gi.repository import Nemo, GObject, Gio


class PraktixMenu(GObject.GObject, Nemo.MenuProvider):
    def get_file_items(self, window, files):
        if not files:
            return []
        paths = []
        for item in files:
            path = Gio.File.new_for_uri(item.get_uri()).get_path()
            if item.is_directory() or not path or Path(path).suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp", ".avif", ".pdf"):
                return []
            paths.append(path)
        pdf = [Path(path).suffix.lower() == ".pdf" for path in paths]
        if any(pdf) and not all(pdf):
            return []
        root = Nemo.MenuItem(name="Praktix::Root", label="Praktix", tip="Konversi gambar dan kompres PDF", icon="image-x-generic")
        menu = Nemo.Menu()
        if all(pdf):
            compress = Nemo.MenuItem(name="Praktix::CompressPDF", label="Kompres PDF", tip="Buat PDF lebih ringkas tanpa menimpa file asli")
            presets = Nemo.Menu()
            for mode, label in (("high", "High Quality"), ("standard", "Standard"), ("small", "Small Size")):
                child = Nemo.MenuItem(name="Praktix::CompressPDF::" + mode, label=label, tip="Kompresi PDF — " + label)
                child.connect("activate", self.activate, "compress-pdf", mode, tuple(paths))
                presets.append_item(child)
            compress.set_submenu(presets)
            menu.append_item(compress)
            root.set_submenu(menu)
            return [root]
        for output_format, format_label in (("avif", "Avif"), ("jpg", "Jpg"), ("pdf", "Pdf"), ("png", "Png"), ("webp", "Webp")):
            format_item = Nemo.MenuItem(name="Praktix::" + output_format, label=format_label, tip="Konversi ke " + format_label)
            presets = Nemo.Menu()
            tips = {
                "avif": ("Lossless 8-bit, resolusi asli; hasil diverifikasi",
                         "Maks. 1920 px, kualitas AVIF 60", "Maks. 1280 px, kualitas AVIF 40"),
                "jpg": ("Resolusi asli, kualitas JPG 95 (lossy)",
                        "Maks. 1920 px, kualitas JPG 85", "Maks. 1280 px, kualitas JPG 70"),
                "pdf": ("Satu gambar per PDF, resolusi asli, kualitas 95",
                        "Satu gambar per PDF, maks. 1920 px, kualitas 85", "Satu gambar per PDF, maks. 1280 px, kualitas 70"),
                "png": ("Lossless 8-bit, resolusi asli", "Lossless setelah resize, maks. 1920 px", "Lossless setelah resize, maks. 1280 px"),
                "webp": ("Lossless 8-bit, resolusi asli", "Maks. 1920 px, kualitas WebP 80", "Maks. 1280 px, kualitas WebP 60"),
            }
            for (mode, label), tip in zip((("high", "High Quality"), ("standard", "Standard"), ("small", "Small Size")), tips[output_format]):
                child = Nemo.MenuItem(name="Praktix::" + output_format + "::" + mode, label=label, tip=tip)
                child.connect("activate", self.activate, output_format, mode, tuple(paths))
                presets.append_item(child)
            format_item.set_submenu(presets)
            menu.append_item(format_item)
        root.set_submenu(menu)
        return [root]

    def activate(self, _item, output_format, mode, paths):
        data = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
        script = data / "praktix/convert.py"
        # Request file avoids ARG_MAX even for thousands of selected filenames.
        request = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", suffix=".json", prefix="praktix-request-", delete=False) as stream:
                request = stream.name
                json.dump({"format": output_format, "mode": mode, "files": paths}, stream)
            subprocess.Popen(["/usr/bin/python3", str(script), "--request", request],
                             start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            if request:
                Path(request).unlink(missing_ok=True)
            subprocess.Popen(["zenity", "--error", "--no-markup", "--text=Praktix gagal dimulai. Jalankan ulang installer."])
