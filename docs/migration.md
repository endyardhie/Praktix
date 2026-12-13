# Beralih ke Praktix di Linux Mint

Installer v0.3.0 dapat mengganti Convert-Image (termasuk nama lamanya Img2Avif) dan Nemo-Compress-PDF. Tutup proses konversi yang sedang berjalan sebelum memulai.

Unduh [installer Praktix](https://github.com/endyardhie/Praktix/releases/download/v0.3.0/install-praktix.sh), simpan di Downloads, lalu jalankan sebagai pengguna desktop biasa:

```bash
bash "$(xdg-user-dir DOWNLOAD)/install-praktix.sh" --replace-legacy
```

Installer memasang dependensi yang diperlukan, memasang Praktix dan pintasannya, lalu memeriksa aplikasi terpasang. Aplikasi lama baru dilepas jika pemeriksaan tersebut berhasil.

Berkas aplikasi lama yang dikenali dicadangkan di `~/.local/share/praktix-migration-backups/`, mengikuti XDG_DATA_HOME jika diatur. Setiap backup memiliki `manifest.json` yang mencatat lokasi asal dan salinannya. Skrip hanya memeriksa lokasi aplikasi yang diketahui; berkas yang isinya tidak dikenali atau berupa symlink tetap disimpan dan dilaporkan.

Jika paket sistem `nemo-compress-pdf` terpasang, APT diminta menghapus paket itu saja. Tidak ada autoremove; Nemo, Ghostscript, dan dependensi bersama tidak sengaja dibersihkan oleh skrip. Penghapusan paket sistem memerlukan kata sandi sudo.

Foto, PDF, hasil konversi, konfigurasi, dan log lama tetap tersimpan. Pengaturan lama tidak diimpor otomatis ke Praktix. Aplikasi lama yang dipasang secara manual pada lokasi sistem lain memerlukan pemeriksaan terpisah jika menunya masih muncul.

Setelah pemasangan berhasil dan aktivitas salin/pindah file di Nemo selesai:

```bash
nemo -q
```

Buka Nemo kembali. Cari **Praktix** pada daftar aplikasi untuk mengatur watermark, bingkai, kualitas (pemrosesan tetap melalui klik kanan), atau membuka tab **Aplikasi → Hapus Praktix**.

Untuk pemasangan biasa tanpa melepas aplikasi lama, jalankan installer tanpa `--replace-legacy`.
