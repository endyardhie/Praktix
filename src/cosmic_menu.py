#!/usr/bin/python3
"""COSMIC Files context action menu helper. Encoding runs outside the file-manager process."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import unquote, urlparse

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".avif"}
SUPPORTED_EXTENSIONS = IMAGE_EXTENSIONS | {".pdf"}

IMAGE_ACTIONS = (
    ("avif:high", "AVIF — High Quality", "Resolusi asli; lossless untuk gambar 8-bit yang didukung"),
    ("avif:standard", "AVIF — Standard", "Mengikuti preset Standard dan pengaturan edit tersimpan"),
    ("avif:small", "AVIF — Small Size", "Mengikuti preset Small Size dan pengaturan edit tersimpan"),
    ("jpg:high", "JPG — High Quality", "Resolusi asli; kompresi gambar lossy"),
    ("jpg:standard", "JPG — Standard", "Mengikuti preset Standard dan pengaturan edit tersimpan"),
    ("jpg:small", "JPG — Small Size", "Mengikuti preset Small Size dan pengaturan edit tersimpan"),
    ("pdf:high", "PDF — High Quality", "Satu PDF per gambar; resolusi asli (lossy)"),
    ("pdf:standard", "PDF — Standard", "Satu PDF per gambar; mengikuti preset Standard"),
    ("pdf:small", "PDF — Small Size", "Satu PDF per gambar; mengikuti preset Small Size"),
    ("png:high", "PNG — High Quality", "Resolusi asli; lossless untuk gambar 8-bit yang didukung"),
    ("png:standard", "PNG — Standard", "Mengikuti preset Standard dan pengaturan edit tersimpan"),
    ("png:small", "PNG — Small Size", "Mengikuti preset Small Size dan pengaturan edit tersimpan"),
    ("webp:high", "WebP — High Quality", "Resolusi asli; lossless untuk gambar 8-bit yang didukung"),
    ("webp:standard", "WebP — Standard", "Mengikuti preset Standard dan pengaturan edit tersimpan"),
    ("webp:small", "WebP — Small Size", "Mengikuti preset Small Size dan pengaturan edit tersimpan"),
    ("watermark:high", "Tambahkan Watermark", "Format & resolusi asli; sesuai pengaturan tersimpan"),
    ("frame:high", "Tambahkan Bingkai", "Format asli; bingkai menambah dimensi di luar foto"),
)

PDF_ACTIONS = (
    ("compress-pdf:high", "Kompres PDF — High Quality", "Optimalkan dokumen tanpa menurunkan resolusi gambar"),
    ("compress-pdf:standard", "Kompres PDF — Standard", "Kurangi ukuran gambar untuk penggunaan sehari-hari"),
    ("compress-pdf:small", "Kompres PDF — Small Size", "Kompres gambar lebih kuat untuk ukuran ringkas"),
)


def notify_error(text):
    if shutil.which("zenity"):
        subprocess.Popen(
            ["zenity", "--error", "--no-markup", "--title=Praktix", "--width=480", "--text=" + text],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    else:
        print(text, file=sys.stderr)


def resolve_local_path(raw):
    if raw.startswith("file://"):
        parsed = urlparse(raw)
        if parsed.netloc not in ("", "localhost"):
            return None
        return unquote(parsed.path)
    return raw


def classify_files(raw_paths):
    """Validate selected paths and return ('image'|'pdf', list_of_paths)."""
    if not raw_paths:
        raise ValueError("Pilih satu atau beberapa file gambar atau PDF, lalu klik kanan → Praktix.")
    paths = []
    for raw in raw_paths:
        local = resolve_local_path(raw)
        if not local:
            raise ValueError("Praktix hanya mendukung file lokal.")
        path = Path(local)
        if path.is_dir():
            raise ValueError("Pilih file gambar atau PDF saja, bukan folder.")
        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            raise ValueError(
                "Format tidak didukung: "
                + path.name
                + "\n\nPraktix mendukung JPG, JPEG, PNG, WebP, AVIF, dan PDF."
            )
        paths.append(str(path))
    is_pdf = [Path(p).suffix.lower() == ".pdf" for p in paths]
    if any(is_pdf) and not all(is_pdf):
        raise ValueError("Pilih kelompok gambar atau kelompok PDF secara terpisah.")
    return ("pdf" if all(is_pdf) else "image"), paths


def build_zenity_command(kind, count):
    actions = PDF_ACTIONS if kind == "pdf" else IMAGE_ACTIONS
    noun = "PDF" if kind == "pdf" else "gambar"
    height = 280 if kind == "pdf" else 560
    cmd = [
        "zenity", "--list",
        "--title=Praktix",
        "--text=Pilih tindakan untuk {} file {}:".format(count, noun),
        "--width=620",
        "--height=" + str(height),
        "--hide-column=1",
        "--print-column=1",
        "--ok-label=Jalankan",
        "--cancel-label=Batal",
        "--column=ID",
        "--column=Tindakan",
        "--column=Keterangan",
    ]
    for action_id, label, description in actions:
        cmd.extend((action_id, label, description))
    return cmd


def choose_action(kind, count):
    if not shutil.which("zenity"):
        raise RuntimeError("zenity belum tersedia. Jalankan ulang installer Praktix.")
    result = subprocess.run(
        build_zenity_command(kind, count),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        return None
    choice = result.stdout.strip().splitlines()
    if not choice:
        return None
    action_id = choice[0].strip()
    valid = {item[0] for item in (PDF_ACTIONS if kind == "pdf" else IMAGE_ACTIONS)}
    if action_id not in valid:
        raise ValueError("Tindakan tidak dikenal: " + action_id)
    return tuple(action_id.split(":", 1))


def launch_convert(output_format, mode, paths):
    data = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    script = data / "praktix/convert.py"
    if not script.is_file():
        raise RuntimeError("Aplikasi Praktix tidak ditemukan. Jalankan ulang installer.")
    request = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".json",
            prefix="praktix-request-",
            encoding="utf-8",
            delete=False,
        ) as stream:
            request = stream.name
            json.dump({"format": output_format, "mode": mode, "files": paths}, stream, ensure_ascii=False)
        subprocess.Popen(
            ["/usr/bin/python3", str(script), "--request", request],
            start_new_session=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        if request:
            Path(request).unlink(missing_ok=True)
        raise


def main(argv=None):
    raw_paths = sys.argv[1:] if argv is None else list(argv)
    try:
        # Service menus (Arke, Dolphin) pick the action themselves, so no zenity chooser.
        preset = None
        if raw_paths[:1] == ["--action"]:
            preset, raw_paths = tuple(raw_paths[1].split(":", 1)), raw_paths[2:]
        kind, paths = classify_files(raw_paths)
        if preset and ":".join(preset) not in {item[0] for item in (PDF_ACTIONS if kind == "pdf" else IMAGE_ACTIONS)}:
            raise ValueError("Tindakan tidak cocok untuk file yang dipilih.")
        selection = preset or choose_action(kind, len(paths))
        if selection is None:
            return 0
        output_format, mode = selection
        launch_convert(output_format, mode, paths)
        return 0
    except Exception as exc:
        notify_error(str(exc))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
