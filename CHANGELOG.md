# Changelog

## 0.6.0 — 2026-12-21

- Tampilan pengaturan baru bergaya iOS: navigasi samping, kartu membulat, sakelar, tombol dan kolom isian membulat.
- Mode gelap, terang, atau otomatis mengikuti sistem (Aplikasi → Tampilan).
- Update software menampilkan progress bar, persentase, dan ukuran yang sudah diunduh, lalu status pemasangan.
- Halaman pengaturan bisa digulir dan tombol Simpan selalu terlihat di layar kecil.

## 0.5.2 — 2026-12-21

- Perbaiki menu **Praktix** yang tidak muncul di File Explorer dan Arke saat berjalan sebagai administrator (misalnya UAC dimatikan): installer yang punya hak admin kini juga mendaftarkan menu untuk semua pengguna.

## 0.5.1 — 2026-12-21

- Menu **Praktix** untuk Files (Nautilus) di Ubuntu GNOME, memakai paket `python3-nautilus`.
- Menu **Praktix** untuk file manager Arke di Linux (juga Dolphin), lewat KDE service menu.

## 0.5.0 — 2026-12-21

- Jendela pengaturan otomatis memeriksa versi terbaru di GitHub saat dibuka, dengan tombol **Update software** untuk mengunduh, memverifikasi, dan memasangnya.

## 0.4.0 — 2026-12-20

- Tambahkan dukungan Pop!_OS / COSMIC Files melalui `~/.config/cosmic/com.system76.CosmicFiles/v1/context_actions` dan dialog pilihan aksi `zenity`.
- Perbarui installer Linux agar otomatis mendeteksi Nemo dan/atau COSMIC Files (dengan opsi `--file-manager=auto|nemo|cosmic|both`).
- Perbaiki tampilan kecil pada layar HiDPI (mis. skala 200% di Pop!_OS COSMIC) dengan deteksi otomatis `cosmic-randr`, `Xft.dpi`, `GDK_SCALE`, dan override `PRAKTIX_SCALE`.
- Skalakan ukuran jendela, padding, dropdown, checkbox, logo, dan pratinjau agar tajam pada layar beresolusi tinggi.
- Rapikan `README.md` dan tambahkan petunjuk Pop!_OS / COSMIC Files.

## 0.3.0 — 2026-12-14

- Jadikan jendela aplikasi khusus pengaturan; hapus pemilih sumber dan tombol konversi/kompresi.
- Sediakan tab Watermark, Bingkai, Gambar, PDF, dan Aplikasi.
- Tambahkan pratinjau konfigurasi pada ilustrasi contoh tanpa memilih atau memproses file sumber.
- Tambahkan tindakan klik kanan Tambahkan Watermark dan Tambahkan Bingkai pada Nemo/Explorer.
- Pertahankan format gambar pada tindakan edit khusus, simpan salinan bernama baru, dan hindari resize foto.
- Lengkapi pengaturan kualitas JPG, WebP, gambar ke PDF, serta kompresi PDF.
- Bedakan penerapan otomatis saat konversi dengan tindakan watermark/bingkai tersendiri.

## 0.2.0 — 2026-12-14

- Tambahkan pintasan Praktix di daftar aplikasi Linux serta hub pengaturan pada Linux/Windows.
- Sediakan watermark teks/logo, posisi, skala, opasitas, warna, dan font opsional.
- Tambahkan bingkai warna polos tanpa memotong gambar.
- Simpan pengaturan secara atomik; menu klik kanan memakai konfigurasi yang sama.
- Tambahkan tombol uninstall di aplikasi dan aksi Hapus Praktix pada pintasan Linux.
- Bundel uninstaller lokal yang tetap tersedia tanpa mengunduh installer kembali.
- Tambahkan migrasi `--replace-legacy` dengan pemeriksaan Praktix, identifikasi berkas, dan backup.
- Pertahankan dokumen asli, hasil, konfigurasi, log, dan dependensi bersama saat uninstall/migrasi.

## 0.1.0 — 2026-12-14

- Gabungkan konversi gambar dan kompresi PDF dengan nama Praktix.
- Pertahankan konversi AVIF/JPG/PDF/PNG/WebP, tiga preset, batch, dan validasi hasil.
- Tambahkan kompresi PDF lintas platform dengan optimasi struktur serta pengurangan gambar RGB/grayscale yang sesuai.
- Periksa jumlah/ukuran halaman, lewati PDF terenkripsi/bertanda tangan digital, dan pertahankan sumber bila hasil tidak lebih kecil.
- Gunakan menu adaptif untuk gambar dan PDF di Nemo/Explorer, dengan konfigurasi dan identitas instalasi independen.
- Sediakan satu installer untuk masing-masing OS, build Windows x64, pengujian otomatis, dan dokumentasi bahasa Indonesia.
