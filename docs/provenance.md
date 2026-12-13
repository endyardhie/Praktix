# Asal pengembangan

Praktix dibuat oleh Endy Ardhie sebagai pengembangan baru dari:

- [Convert-Image](https://github.com/endyardhie/Convert-Image): mesin gambar, menu Nemo, UI Windows, validasi hasil, pengujian, dan fondasi build Windows.
- [Nemo-Compress-PDF](https://github.com/endyardhie/Nemo-Compress-PDF): fungsi kompresi PDF dari menu klik kanan.

Modul kompresi PDF Praktix diimplementasikan ulang menggunakan pypdf/Pillow agar satu mesin dapat berjalan di Linux dan Windows tanpa bundel Ghostscript. Presetnya tidak identik dengan `/ebook` Ghostscript.

Ikon Windows awal memakai aset milik proyek Convert-Image. Logo dan poster baru untuk pengenalan Praktix tersedia pada [direktori identitas visual](../assets/branding/README.md); aset README tersebut belum menggantikan ikon pada installer v0.1.0.

Source Praktix mengikuti lisensi MIT pada [LICENSE](../LICENSE). Komponen pihak ketiga memiliki lisensinya masing-masing; paket Windows menyertakan pemberitahuannya.
