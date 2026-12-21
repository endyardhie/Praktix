![Praktix — File Beres. Kerja Praktis. Konversi gambar dan kompres PDF untuk Linux (Nemo & COSMIC Files) dan Windows.](assets/branding/poster.png)

<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/branding/wordmark-dark.png">
    <img src="assets/branding/wordmark-light.png" width="280" alt="Praktix">
  </picture>
</h1>
<p align="center"><strong>File Beres. Kerja Praktis.</strong></p>
<p align="center">Konversi gambar dan kompres PDF langsung dari menu klik kanan.<br>Untuk foto produk, dokumen kerja, dan kebutuhan sehari-hari.</p>

<p align="center">
  <strong>🐧 Linux (Nemo, COSMIC &amp; GNOME Files) &nbsp;·&nbsp; 🪟 Windows 10/11 x64 &nbsp;·&nbsp; 🔒 Offline &nbsp;·&nbsp; 💚 Gratis &amp; open source</strong>
</p>

<p align="center">
  <a href="#-mulai-menggunakan"><strong>🚀 Cara menggunakan</strong></a>
  &nbsp; · &nbsp;
  <a href="https://github.com/endyardhie/Praktix/releases/latest"><strong>📦 Rilis</strong></a>
  &nbsp; · &nbsp;
  <a href="#-rencana-pengembangan"><strong>🗺️ Rencana</strong></a>
</p>

## ✨ Satu aplikasi untuk pekerjaan yang berulang

Mengubah foto produk menjadi WebP, menyiapkan gambar AVIF untuk website, atau mengecilkan PDF sebelum dikirim—semuanya dimulai langsung dari folder file Anda. Pilih file, **klik kanan → Praktix**, lalu tentukan tindakan dan kualitasnya.

**🔒 Diproses 100% di komputer Anda.** File Anda tidak pernah diunggah; internet hanya dipakai jendela pengaturan untuk memeriksa dan mengunduh update. Hasil disimpan sebagai file baru, sehingga file asli tetap aman.

## 🧩 Dua proyek, satu Praktix

Praktix menggabungkan dua proyek karya **Endy Ardhie** dalam satu aplikasi:

| Proyek sebelumnya | Fungsi yang disatukan |
| --- | --- |
| 🖼️ [Convert-Image](https://github.com/endyardhie/Convert-Image) | Mengubah format gambar dengan pilihan kualitas dan batch banyak file. |
| 📄 [Nemo-Compress-PDF](https://github.com/endyardhie/Nemo-Compress-PDF) | Mengecilkan ukuran PDF langsung dari menu klik kanan. |

## ⚡ Fitur utama

| Kebutuhan | Yang Praktix lakukan |
| --- | --- |
| 🔄 **Konversi gambar** | Ubah JPG/JPEG, PNG, WebP, dan AVIF ke AVIF, JPG, PNG, WebP, atau PDF. |
| 🏷️ **Tambah watermark** | Klik kanan → Praktix → **Tambahkan Watermark** (teks atau logo, posisi, ukuran, warna, opasitas). |
| 🖼️ **Tambah bingkai** | Klik kanan → Praktix → **Tambahkan Bingkai** polos di luar foto tanpa memotong gambar. |
| 📉 **Kompres PDF** | Optimalkan PDF dengan 3 pilihan kualitas; teks tetap berupa teks, bukan gambar. |
| 📚 **Banyak file sekaligus** | Proses beberapa gambar atau beberapa PDF dalam satu antrean. |
| 🖱️ **Menu klik kanan native** | Terintegrasi di **Nemo**, **COSMIC Files (Pop!_OS)**, dan **File Explorer (Windows)**. |
| ⚙️ **Pengaturan & HiDPI** | Buka Praktix dari daftar aplikasi untuk atur preset & pratinjau; otomatis mengikuti skala layar HiDPI (mis. 200% di Pop!_OS). |
| 🛡️ **Aman untuk file asli** | Hasil selalu disimpan terpisah dengan penomoran otomatis bila nama file sama. |
| 📊 **Progres & ringkasan** | Pantau progres, batalkan antrean, dan lihat perbandingan ukuran sebelum–sesudah. |

> 💡 **Catatan:** Menu *Tambahkan Watermark* dan *Tambahkan Bingkai* mempertahankan format dan resolusi foto asli (bingkai menambah dimensi di luar foto; JPEG tetap dikompresi ulang). Opsi **Terapkan juga saat konversi format gambar** nonaktif secara bawaan. Keduanya tidak diterapkan pada kompresi PDF.

Konversi gambar ke PDF menghasilkan **satu PDF per gambar**. Pilih kelompok gambar atau kelompok PDF secara terpisah.

## 🎚️ Pilihan kualitas

| Preset | 🖼️ Gambar | 📄 PDF |
| --- | --- | --- |
| **High Quality** | Resolusi asli. Mendukung lossless untuk AVIF, PNG, dan WebP pada gambar yang sesuai. | Optimalkan dokumen tanpa menurunkan resolusi atau mengompresi ulang gambar. |
| **Standard** | Seimbang; sisi terpanjang maksimal `1920 px`. | Kurangi ukuran gambar di dalam PDF untuk penggunaan sehari-hari. |
| **Small Size** | Lebih ringkas; sisi terpanjang maksimal `1280 px`. | Kompres gambar lebih kuat untuk ukuran file terkecil. |

Nilai di atas adalah bawaan dan dapat diubah di tab **Gambar** / **PDF**. Rasio gambar terjaga dan gambar kecil tidak diperbesar. **JPG dan gambar ke PDF tetap lossy**, termasuk pada High Quality. Penghematan bergantung pada isi file.

## 🚀 Mulai menggunakan

1. **Pasang Praktix** sesuai sistem operasi Anda di bawah.
2. **Pilih gambar atau PDF** di pengelola file.
3. **Klik kanan → Praktix**, lalu pilih tindakan dan kualitas.
4. **Cek hasilnya di folder yang sama**, berdampingan dengan file asli.

Buka **Praktix** dari daftar aplikasi untuk mengatur **Watermark**, **Bingkai**, **Gambar**, **PDF**, dan **Aplikasi** (pratinjau menggunakan ilustrasi contoh, tidak memproses file Anda). Klik **Simpan pengaturan** untuk menerapkan perubahan.

Untuk menghapus aplikasi, buka **Praktix → Aplikasi → Hapus Praktix** (atau gunakan aksi **Hapus Praktix** pada pintasan Linux).

<details>
<summary><strong>🪐 Pop!_OS / COSMIC Files</strong></summary>

Unduh [installer Linux v0.6.0](https://github.com/endyardhie/Praktix/releases/download/v0.6.0/install-praktix.sh), simpan di **Downloads**, lalu jalankan sebagai pengguna biasa (tanpa `sudo` di depan):

```bash
bash "$(xdg-user-dir DOWNLOAD)/install-praktix.sh"
```

Installer otomatis mendeteksi **COSMIC Files** (`cosmic-files`), memasang dependensi tanpa paket Nemo, dan menambahkan entri klik kanan **Praktix** ke `~/.config/cosmic/com.system76.CosmicFiles/v1/context_actions` tanpa menghapus aksi kustom Anda. Untuk memilih manual, gunakan `--file-manager=cosmic`, `--file-manager=nemo`, atau `--file-manager=both`.

Tutup lalu buka kembali **COSMIC Files** bila menu belum muncul. Jika ingin memaksa skala jendela pengaturan secara manual, jalankan mis. `PRAKTIX_SCALE=2 ~/.local/bin/praktix`.

</details>

<details>
<summary><strong>🍃 Linux Mint Cinnamon / Nemo</strong></summary>

Unduh [installer Linux v0.6.0](https://github.com/endyardhie/Praktix/releases/download/v0.6.0/install-praktix.sh), simpan di **Downloads**, lalu jalankan sebagai pengguna biasa (tanpa `sudo` di depan):

```bash
bash "$(xdg-user-dir DOWNLOAD)/install-praktix.sh"
```

Setelah pemasangan dan aktivitas salin/pindah file selesai, mulai ulang Nemo:

```bash
nemo -q
```

Buka kembali Nemo untuk melihat menu **Praktix**. Pengaturan dapat dibuka dari daftar aplikasi atau `~/.local/bin/praktix`.

</details>

<details>
<summary><strong>🦶 Ubuntu GNOME / Files</strong></summary>

Unduh [installer Linux v0.6.0](https://github.com/endyardhie/Praktix/releases/download/v0.6.0/install-praktix.sh), simpan di **Downloads**, lalu jalankan sebagai pengguna biasa:

```bash
bash "$(xdg-user-dir DOWNLOAD)/install-praktix.sh"
```

Setelah pemasangan, mulai ulang Files dengan `nautilus -q`, lalu klik kanan file gambar atau PDF → **Praktix**.

</details>

<details>
<summary><strong>🏛️ Arke (pratinjau Linux)</strong></summary>

Installer Linux memasang menu untuk [Arke](https://github.com/Koimsurai/Arke) (juga Dolphin). Klik kanan file gambar atau PDF → **More options** → **Praktix**.

</details>

<details>
<summary><strong>🪟 Windows 10/11 x64</strong></summary>

Unduh [installer Windows v0.6.0](https://github.com/endyardhie/Praktix/releases/download/v0.6.0/Praktix-0.6.0-Windows-x64-Setup.exe), lalu ikuti petunjuk pemasangan. Proses file dari klik kanan File Explorer dan buka pengaturan dari menu Start.

Pada Windows 11, buka **Show more options / Tampilkan opsi lainnya** bila menu Praktix belum terlihat.

Status versi saat ini **preview** dan installer belum ditandatangani secara digital. Windows ARM64 dan 32-bit belum didukung.

</details>

## 🗺️ Rencana pengembangan

Fitur di bawah ini masih dalam rencana dan belum tersedia pada versi saat ini:

| Rencana | Manfaat yang dituju |
| --- | --- |
| 🎵 **Konversi & kompresi audio** | Ubah format suara dan perkecil ukuran (MP3, AAC/M4A, Opus, FLAC, WAV). |
| 📑 **PDF lebih lengkap** | Gabungkan gambar ke satu PDF, gabung/pisah PDF, ambil halaman, dan PDF ke gambar. |
| 📐 **Ukuran & preset sendiri** | Atur dimensi dan simpan preset favorit sesuai kebutuhan unggah/berbagi. |
| 🔍 **Perbandingan kompresi** | Bandingkan kualitas dan ukuran hasil sebelum menyimpan. |
| 🎬 **Video & ekstraksi audio** | Konversi/kompres video dan ambil suara dari video melalui modul tambahan. |
| 📝 **OCR dokumen** | Ubah hasil pindai menjadi dokumen dengan teks yang dapat dicari. |

Lihat [rencana lengkap](docs/roadmap.md) atau [ajukan ide](https://github.com/endyardhie/Praktix/issues).

## ❓ Pertanyaan singkat

<details>
<summary><strong>Apakah setiap file pasti menjadi lebih kecil?</strong></summary>

Tidak. File yang sudah efisien mungkin hanya sedikit berubah. Jika hasil kompresi PDF tidak lebih kecil, Praktix menyimpan salinan PDF asli. AVIF dapat memakan waktu lebih lama pada gambar besar.

</details>

<details>
<summary><strong>File apa yang belum dapat diproses?</strong></summary>

Gambar animasi serta PDF terenkripsi atau bertanda tangan digital dilewati. High Quality lossless memiliki batasan kedalaman/model warna tertentu. Gambar transparan menjadi berlatar putih pada hasil JPG/PDF. Folder sumber harus dapat ditulisi. Lihat [panduan lanjutan](docs/advanced.md).

</details>

<details>
<summary><strong>Bagaimana memperbarui atau menghapus Praktix?</strong></summary>

Jalankan installer versi baru untuk memperbarui. Di Linux, jalankan `bash install-praktix.sh --uninstall`, lalu mulai ulang Nemo atau tutup & buka kembali COSMIC Files. Di Windows, buka **Settings → Apps → Praktix → Uninstall**. File asli dan hasil tetap aman.

Untuk mengganti Convert-Image dan Nemo-Compress-PDF sekaligus, jalankan installer Linux dengan `--replace-legacy`. Lihat [panduan migrasi](docs/migration.md).

</details>

---

<p align="center">
  Dibuat oleh <a href="https://github.com/endyardhie"><strong>Endy Ardhie</strong></a> · <a href="LICENSE">Lisensi MIT</a><br>
  <a href="CHANGELOG.md">📋 Riwayat versi</a> · <a href="docs/advanced.md">🛠️ Panduan lanjutan</a> · <a href="docs/provenance.md">🌱 Asal pengembangan</a>
</p>

<p align="center"><em>Semoga Praktix mempermudah pekerjaan sehari-hari, membantu pelaku UMKM menyiapkan materi usahanya, dan membawa manfaat bagi banyak orang.</em></p>
