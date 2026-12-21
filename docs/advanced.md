# Panduan teknis Praktix

## Susunan aplikasi

Mesin bersama ada di `src/convert.py`. `src/nemo_praktix.py` menambahkan menu kontekstual ke Nemo, `src/cosmic_menu.py` menambahkan menu aksi klik kanan untuk COSMIC Files (Pop!_OS) melalui `~/.config/cosmic/com.system76.CosmicFiles/v1/context_actions` dan dialog `zenity`, serta `src/desktop.py` menyediakan jendela pengaturan saja. Windows membundel mesin yang sama melalui PyInstaller, disertai ekstensi Explorer native di `windows/context_menu.cpp`.

Tanpa argumen, `praktix` membuka pengaturan watermark, bingkai, kualitas gambar/PDF, dan uninstall. Tidak ada pemilih file sumber atau tombol proses dalam jendela ini. `praktix --settings` membuka tab pengaturan, `praktix --uninstall` membuka tab Aplikasi dengan tombol hapus, sedangkan `praktix --self-check` memeriksa dependensi tanpa layar. Linux memasang `io.github.endyardhie.Praktix.desktop` ke direktori `applications` pengguna dan menyimpan uninstaller mandiri di direktori aplikasi. Hapus melalui hub atau jalankan `python3 ~/.local/share/praktix/uninstall.py` jika memakai lokasi XDG bawaan.

`watermark_enabled` dan `frame_enabled` mengatur penerapan otomatis saat konversi format, nonaktif secara bawaan. Menu khusus watermark/bingkai selalu menerapkan tindakan yang dipilih saja, tanpa mengikuti flag otomatis. Format asli dan dimensi foto dipertahankan; bingkai menambah dimensi, JPEG dikompresi ulang. Menu watermark memerlukan teks/logo tersimpan. Pratinjau di GUI memakai ilustrasi sintetis, tanpa membuka atau menerbitkan file sumber. Pengaturan edit berlaku setelah resize untuk seluruh konversi gambar; kompresi PDF tidak menerapkannya. Watermark mendukung teks atau logo gambar diam, sembilan posisi, opasitas, skala lebar, jarak tepi, dan font TTF/OTF opsional. Bingkai ditambahkan setelah watermark di luar gambar, dengan ketebalan persentase sisi pendek. Dimensi hasil termasuk bingkai dapat melebihi batas resize. Klaim lossless berlaku relatif terhadap piksel setelah edit jika fitur ini aktif. Simpan pengaturan melalui jendela pengaturan atau `convert.save_settings`; validasi dilakukan sebelum penggantian atomik, dan konfigurasi sebelumnya disalin ke `config.json.bak`.

Lihat [panduan migrasi](migration.md) untuk `--replace-legacy`. Opsi itu hanya berlaku saat install, tidak bersama `--check` atau `--uninstall`.

Praktix menggunakan pypdf untuk optimasi struktur PDF dan Pillow untuk gambar yang aman diolah ulang. Tidak diperlukan Ghostscript untuk modul kompres PDF. Identitas aplikasi dan CLSID Windows berbeda dari Convert Image agar pemasangan/uninstall tidak menghapus milik aplikasi lama.

## CLI

```bash
praktix --format webp standard --no-gui -- '/path/foto.png'
praktix --format pdf high --no-gui -- '/path/nota.jpg'
praktix --format compress-pdf small --no-gui -- '/path/dokumen.pdf'
praktix --format watermark high --no-gui -- '/path/foto.png'
praktix --format frame high --no-gui -- '/path/foto.webp'
```

Jika launcher belum masuk PATH, gunakan `~/.local/bin/praktix`. Tanpa argumen, launcher membuka pengaturan. Argumen proses dan request JSON digunakan oleh menu konteks; tidak ada tindakan proses file dari jendela pengaturan.

Linux memakai paket `python-nemo` pada Mint atau `nemo-python` pada Ubuntu/Debian, `python3-gi`, `gir1.2-nemo-3.0` (Nemo), `python3-nautilus` (GNOME Files), `python3-pil`, `python3-tk`, `python3-reportlab`, `python3-pypdf`, `libavif-bin`, dan `zenity`.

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

## Rincian kualitas dan batasan

High Quality pada AVIF/WebP/PNG memakai jalur lossless untuk gambar 8-bit yang didukung. PNG/AVIF di atas 8-bit serta model warna tertentu dilewati pada jalur tersebut. JPG dan gambar ke PDF tetap memakai kompresi lossy. Gambar animasi dilewati; transparansi menjadi latar putih pada hasil JPG/PDF.

Kompresi PDF tidak merasterisasi teks menjadi gambar. Gambar dengan soft mask/transparansi, indexed color, CMYK, inline, atau kedalaman khusus dipertahankan. Preset Praktix tidak identik dengan preset `/ebook` Ghostscript pada aplikasi lama. PDF terenkripsi dan PDF bertanda tangan digital dilewati.

Sebelum menyimpan, Praktix memeriksa ulang jumlah dan ukuran halaman. Pengujian mencakup teks, tautan, transparansi, dan keamanan file asli, tetapi tidak menjamin seluruh fitur PDF khusus bertahan pada semua dokumen. Periksa hasil sebelum membagikan dokumen penting. Jika hasil optimasi lebih besar atau sama besar, Praktix menyimpan salinan sumber sebagai hasil.

Hasil berada di folder sumber, misalnya `foto-standard.webp` atau `dokumen-compress-small.pdf`. Nama yang sudah ada diberi nomor; file tidak ditimpa. Pemrosesan memakai ruang sementara pada folder sumber sehingga folder tersebut harus dapat ditulisi.

Tombol batal menghentikan antrean. Beberapa operasi akan menyelesaikan bagian file/halaman yang sedang diproses sebelum pembatalan diterapkan. Hasil yang telah selesai tetap tersimpan. AVIF mengutamakan kompresi dengan speed 0, sehingga proses pada gambar besar dapat berlangsung lama.

Untuk memeriksa pemasangan Linux, jalankan `bash install-praktix.sh --check`. Pemasangan ulang mempertahankan konfigurasi dan mencadangkan aplikasi sebelumnya. Mulai ulang Nemo setelah memperbarui atau menghapus Praktix, setelah aktivitas salin/pindah file selesai.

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
