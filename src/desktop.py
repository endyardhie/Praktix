"""Standalone Praktix picker; command-line requests share the same engine."""
import sys
from pathlib import Path
import convert


def choose_files():
    import tkinter as tk
    from tkinter import filedialog, ttk
    root = tk.Tk()
    root.withdraw()
    convert.window_icon(root)
    files = filedialog.askopenfilenames(
        parent=root, title="Pilih gambar atau PDF — Praktix",
        filetypes=[("Gambar dan PDF", "*.jpg *.jpeg *.png *.webp *.avif *.pdf"),
                   ("Gambar", "*.jpg *.jpeg *.png *.webp *.avif"), ("PDF", "*.pdf")])
    if not files:
        root.destroy()
        return False
    pdf = [Path(name).suffix.lower() == ".pdf" for name in files]
    if any(pdf) and not all(pdf):
        root.destroy()
        convert.message("Pilih satu kelompok gambar atau satu kelompok PDF. Pilihan campuran belum didukung.", error=True)
        return False
    root.deiconify()
    root.title("Praktix")
    root.geometry("500x350")
    root.resizable(False, False)
    frame = ttk.Frame(root, padding=24)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text="Praktix", font=("Segoe UI", 19, "bold")).pack(anchor="w")
    ttk.Label(frame, text=str(len(files)) + " file dipilih · file asli tetap tersimpan").pack(anchor="w", pady=(6, 18))
    ttk.Label(frame, text="Tindakan").pack(anchor="w")
    formats = {"Kompres PDF": "compress-pdf"} if all(pdf) else {
        "Simpan sebagai JPG": "jpg", "Simpan sebagai AVIF": "avif",
        "Simpan sebagai PDF": "pdf", "Simpan sebagai PNG": "png", "Simpan sebagai WebP": "webp"}
    output = ttk.Combobox(frame, values=list(formats), state="readonly")
    output.set(next(iter(formats)))
    output.pack(fill="x", pady=(3, 10))
    quality = ttk.Combobox(frame, values=list(convert.MODES.values()), state="readonly")
    quality.set("Standard")
    quality.pack(fill="x")
    result = []

    def start():
        mode = next(key for key, value in convert.MODES.items() if value == quality.get())
        result.extend(["--format", formats[output.get()], mode, "--", *files])
        root.destroy()

    ttk.Button(frame, text="Mulai", command=start).pack(anchor="e", pady=(16, 0))
    root.mainloop()
    if result:
        sys.argv[1:] = result
    return bool(result)


def main():
    if len(sys.argv) == 1 and not choose_files():
        return 0
    return convert.main()


if __name__ == "__main__":
    raise SystemExit(main())
