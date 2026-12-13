# Praktix

**Konversi gambar dan kompres PDF, cukup klik kanan.**

Praktix menggabungkan fungsi [Convert-Image](https://github.com/endyardhie/Convert-Image) dan [Nemo-Compress-PDF](https://github.com/endyardhie/Nemo-Compress-PDF) menjadi satu aplikasi untuk **Linux dengan Nemo** dan **Windows 10/11 x64**.

Pemrosesan dilakukan di komputer Anda. File tidak diunggah dan file asli tetap tersimpan.

## Apa yang bisa dilakukan?

| File pilihan | Menu Praktix | Hasil |
| --- | --- | --- |
| JPG/JPEG, PNG, WebP, AVIF | Pilih AVIF, JPG, PDF, PNG, atau WebP | Gambar hasil konversi atau satu PDF per gambar |
| Satu atau beberapa PDF | Kompres PDF | Salinan PDF yang dioptimalkan |

Semua tindakan menyediakan **High Quality**, **Standard**, dan **Small Size**. Anda dapat memproses banyak file sekaligus. Pilih satu kelompok gambar atau satu kelompok PDF; pilihan campuran belum didukung.

## Instalasi

### Linux Mint Cinnamon / Nemo

Unduh [install-praktix.sh](https://raw.githubusercontent.com/endyardhie/Praktix/main/install-praktix.sh), simpan di Downloads, lalu jalankan:

```bash
bash "$(xdg-user-dir DOWNLOAD)/install-praktix.sh"
```

Gunakan akun desktop biasa, tanpa `sudo` di depan installer. Installer meminta sudo hanya untuk memasang paket yang diperlukan. Setelah pemasangan dan aktivitas salin/pindah file selesai:

```bash
nemo -q
```

Buka kembali Nemo. Pilih gambar atau PDF → **klik kanan → Praktix**. Anda juga dapat membuka pemilih file melalui `~/.local/bin/praktix`.

Linux Mint 22.x merupakan target utama. Ubuntu/Debian memerlukan Nemo. Integrasi Nautilus, Dolphin, dan Thunar belum disertakan.

### Windows 10/11 x64

Unduh **Praktix-0.1.0-Windows-x64-Setup.exe** dari [Releases](https://github.com/endyardhie/Praktix/releases). Installer dibuat dan dipublikasikan otomatis hanya setelah pengujian Linux dan Windows di GitHub Actions berhasil. Jika belum tersedia, periksa [status build](https://github.com/endyardhie/Praktix/actions).

Jalankan installer untuk akun Windows Anda. Python dan komponen pengolahan gambar/PDF sudah dibundel; Ghostscript tidak diperlukan. Pilih file di Explorer → **Praktix**, atau buka Praktix dari menu Start. Pada Windows 11, pilih **Show more options / Tampilkan opsi lainnya** jika menu belum terlihat.

Versi pertama ini merupakan **preview**. Installer belum ditandatangani secara digital dan belum ditujukan untuk Windows ARM64 atau 32-bit.

## Memilih kualitas

| Preset | Konversi gambar | Kompresi PDF |
| --- | --- | --- |
| **High Quality** | Resolusi asli. AVIF/WebP/PNG lossless untuk gambar 8-bit yang didukung; JPG/PDF tetap lossy | Optimasi struktur dan stream; gambar tidak diturunkan resolusinya atau di-encode ulang |
| **Standard** | Sisi terpanjang maksimal 1920 px | Gambar RGB/grayscale 8-bit biasa dioptimalkan, dengan batas piksel berdasarkan halaman setara sekitar 150 dpi dan kualitas JPEG 80 |
| **Small Size** | Sisi terpanjang maksimal 1280 px | Batas gambar berdasarkan halaman sekitar 96 dpi, kualitas JPEG 60 |

Rasio gambar dijaga, gambar tidak dipotong, dan gambar kecil tidak diperbesar. Gambar transparan menjadi berlatar putih pada hasil JPG/PDF.

**Kompresi PDF tidak merasterisasi teks menjadi gambar.** Teks, halaman, dan struktur dokumen tetap diproses sebagai PDF. Gambar dengan soft mask/transparansi, indexed color, CMYK, inline, atau kedalaman khusus dipertahankan. Karena itu, beberapa PDF hanya sedikit mengecil atau tidak mengecil sama sekali. Preset PDF Praktix tidak identik dengan preset `/ebook` Ghostscript pada aplikasi lama.

Jika hasil optimasi PDF lebih besar atau sama besar dengan sumbernya, Praktix menyimpan salinan PDF asli sebagai hasil. Tidak ada janji semua file bisa mencapai ukuran tertentu. Periksa hasil sebelum membagikan dokumen penting.

## Hasil konversi

Hasil ada di folder sumber, misalnya `foto-standard.webp` atau `dokumen-compress-small.pdf`. Jika nama tersebut sudah ada, Praktix menambahkan nomor; file sebelumnya tidak ditimpa.

Dialog akhir menunjukkan jumlah file berhasil/gagal, ukuran sebelum–sesudah, dan lokasi log. Tombol batal menghentikan antrean; beberapa operasi Python akan selesai pada bagian file/halaman yang sedang diproses sebelum pembatalan diterapkan. Hasil yang sudah selesai tetap tersimpan.

## Batasan tahap pertama

- Gambar animasi dilewati. High Quality lossless juga melewati PNG/AVIF di atas 8-bit dan gambar dengan model warna tertentu.
- PDF terenkripsi dan PDF bertanda tangan digital dilewati pada kompresi.
- Gambar → PDF masih menghasilkan satu PDF per gambar. Gabung/pisah PDF, OCR, audio, dan video belum termasuk versi ini.
- Kompresi PDF memeriksa ulang jumlah dan ukuran halaman sebelum menyimpan hasil. Pengujian juga mencakup teks, tautan, transparansi, dan keamanan file asli; ini bukan jaminan setiap fitur PDF khusus selalu bertahan pada semua dokumen.
- Gambar dan PDF memakai ruang sementara di folder sumber; folder tersebut harus bisa ditulis.
- AVIF mengutamakan kompresi dengan speed 0 dan bisa memerlukan waktu lama pada gambar besar.

## Memperbarui dan menghapus

Jalankan kembali installer versi baru untuk memperbarui. Pengaturan lama tidak ditimpa dan file aplikasi sebelumnya dicadangkan pada Linux.

**Linux:**

```bash
bash install-praktix.sh --check
bash install-praktix.sh --uninstall
```

Mulai ulang Nemo setelah update/uninstall. **Windows:** Settings → Apps → Praktix → Uninstall. Pengaturan, log, serta gambar/PDF tetap tersimpan.

Praktix memiliki direktori aplikasi, pengaturan, dan identitas ekstensi sendiri. Aplikasi lama tidak dihapus otomatis. Setelah Praktix diuji, Anda boleh menghapus aplikasi lama agar menu klik kanan tidak berulang.

## Pengaturan dan penggunaan lanjutan

Lihat [panduan teknis](docs/advanced.md), [riwayat perubahan](CHANGELOG.md), serta [rencana pengembangan](docs/roadmap.md).

## Lisensi

MIT — **Endy Ardhie**. Lihat [LICENSE](LICENSE) dan [asal pengembangan](docs/provenance.md). Semoga Praktix mempermudah pekerjaan sehari-hari dan bermanfaat bagi banyak orang.
