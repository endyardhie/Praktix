# Praktix 0.1.0 — Preview

Rilis awal gabungan konversi gambar dan kompresi PDF.

- Input gambar: JPG/JPEG, PNG, WebP, AVIF.
- Output gambar: AVIF, JPG, PDF, PNG, WebP.
- Kompresi PDF: High Quality, Standard, Small Size; batch dan teks tidak dirasterisasi.
- Linux/Nemo dan Windows 10/11 x64, dengan UI pemilih file serta menu klik kanan adaptif.
- Semua hasil disimpan sebagai file baru. Kompresi PDF tidak menambah ukuran: bila optimasi tidak lebih kecil, digunakan salinan sumber.

Windows Setup disertakan hanya setelah pengujian build, konversi, kompresi, menu native/COM, install/update/uninstall berhasil di CI. Installer belum ditandatangani. Uji dahulu dengan salinan dokumen; Windows ARM64 dan 32-bit belum didukung.

Belum termasuk gabung/pisah PDF, OCR, audio, atau video. Baca README untuk batasan format dan preset.
