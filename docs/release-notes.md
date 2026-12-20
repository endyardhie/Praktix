# Praktix 0.4.0 — Preview

**Kini mendukung Pop!_OS (COSMIC Files) dan tampilan HiDPI (200%+).**

- **Pop!_OS / COSMIC Files**: installer Linux otomatis mendeteksi `cosmic-files` dan menambahkan menu klik kanan **Praktix** ke `~/.config/cosmic/com.system76.CosmicFiles/v1/context_actions` tanpa menghapus aksi kustom pengguna. Tersedia pula opsi `--file-manager=auto|nemo|cosmic|both`.
- **Menu aksi cepat COSMIC Files**: memilih file gambar atau PDF menampilkan pilihan tindakan Praktix via `zenity` dan menjalankan konversi/kompresi di luar proses file manager.
- **Perbaikan skala HiDPI Linux**: jendela pengaturan Praktix kini otomatis mengikuti skala layar (misalnya 200% di Pop!_OS COSMIC melalui `cosmic-randr`, `Xft.dpi`, atau `GDK_SCALE`) tanpa double-scaling pada XWayland yang sudah diskalakan compositor. Tersedia juga override `PRAKTIX_SCALE`.
- **Logo & pratinjau lebih tajam**: logo header dan ilustrasi pratinjau kini diskalakan sesuai DPI layar menggunakan resampling LANCZOS.
- **Pembaruan tes**: pengujian integrasi kini mencakup COSMIC Files dan deteksi skala HiDPI.

Linux Mint/Nemo, Pop!_OS/COSMIC Files, dan Windows 10/11 x64. Installer Windows belum ditandatangani; ARM64 dan 32-bit belum didukung.
