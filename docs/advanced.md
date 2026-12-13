# Panduan teknis Praktix

## Susunan aplikasi

Mesin bersama ada di `src/convert.py`. `src/nemo_praktix.py` menambahkan menu kontekstual ke Nemo dan `src/desktop.py` menyediakan pemilih file. Windows membundel mesin yang sama melalui PyInstaller, disertai ekstensi Explorer native di `windows/context_menu.cpp`.

Praktix menggunakan pypdf untuk optimasi struktur PDF dan Pillow untuk gambar yang aman diolah ulang. Tidak diperlukan Ghostscript untuk modul kompres PDF. Identitas aplikasi dan CLSID Windows berbeda dari Convert Image agar pemasangan/uninstall tidak menghapus milik aplikasi lama.

## CLI

```bash
praktix --format webp standard --no-gui -- '/path/foto.png'
praktix --format pdf high --no-gui -- '/path/nota.jpg'
praktix --format compress-pdf small --no-gui -- '/path/dokumen.pdf'
```

Jika launcher belum masuk PATH, gunakan `~/.local/bin/praktix`. Tanpa argumen, launcher membuka pemilih gambar/PDF.

Linux memakai paket `python-nemo` pada Mint atau `nemo-python` pada Ubuntu/Debian, `python3-gi`, `gir1.2-nemo-3.0`, `python3-pil`, `python3-tk`, `python3-reportlab`, `python3-pypdf`, `libavif-bin`, dan `zenity`.

```bash
bash install-praktix.sh --help
bash install-praktix.sh --no-deps
```

`--no-deps` tetap memeriksa dependensi. Installer tidak mengubah repository APT; perbaiki sumber paket bila `apt-get update` gagal.

## Lokasi file

| Jenis | Linux | Windows |
| --- | --- | --- |
| Aplikasi | `~/.local/share/praktix/` | `%LOCALAPPDATA%/Programs/Praktix/` |
| Konfigurasi | `~/.config/praktix/config.json` | `%LOCALAPPDATA%/Praktix/config/config.json` |
| Log | `~/.cache/praktix/` | `%LOCALAPPDATA%/Praktix/cache/` |
| Backup aplikasi | `~/.local/share/praktix-backups/` | Dikelola installer Windows |

Linux mengikuti XDG_DATA_HOME, XDG_CONFIG_HOME, dan XDG_CACHE_HOME bila diatur. Konfigurasi pengguna dibuat sekali; nilai yang belum ada diisi dari default engine. Tidak ada migrasi otomatis konfigurasi aplikasi lama.

Pengaturan PDF: `compress_standard_dpi=150`, `compress_small_dpi=96`, `compress_standard_quality=80`, dan `compress_small_quality=60`. Batas piksel berlaku berdasarkan ukuran halaman, bukan perhitungan DPI persis dari setiap transformasi gambar. Gambar kecil tidak diperbesar. High Quality tidak mengganti data gambar. Optimasi objek identik digunakan bila versi pypdf menyediakan fungsi tersebut.

## Pengembangan

```bash
python3 -m pip install -r requirements.txt
python3 scripts/build_installer.py
python3 scripts/build_installer.py --check
bash -n install-praktix.sh uninstall.sh
python3 -m unittest discover -s tests -v
```

Source installer terpisah di `scripts/`; jangan mengedit payload installer yang dihasilkan. Windows membutuhkan Python 3.12 x64, Visual C++ Build Tools, dan Inno Setup 6. Jalankan `./windows/build.ps1` melalui PowerShell. Skrip memverifikasi checksum codec libavif, membangun aplikasi/DLL, lalu menguji pemasangan, pembaruan, menu native, konversi, kompresi, dan uninstall.

GitHub Actions menguji Linux serta Windows. Saat versi di `windows/version.json` belum memiliki release, workflow menerbitkan preview setelah kedua job sukses. Release yang sudah ada tidak ditimpa. Naikkan versi Linux dan Windows bersama sebelum rilis berikutnya.

## Batas verifikasi

Pengujian di lingkungan persiapan: JPEG/PNG/WebP, gambar ke PDF, kompresi PDF nyata, request batch Unicode, menu Nemo melalui stub API, serta pengelolaan installer. Tes yang memerlukan avifenc/avifdec atau GUI Windows diberi status skipped ketika komponen tersebut tidak tersedia. Job CI harus sukses sebelum menyatakan installer Windows teruji. Klik kanan pada desktop pengguna masih memerlukan pemeriksaan manual.
