# Panduan pemilik toko: Google Analytics 4 dan tautan iklan

*For Iwan: the owner-facing how-to for R26 / D42, in Bahasa Indonesia. Steps 1–3 are one-time; step 4 is for every ad.*

Toko mencatat dari iklan mana pembeli datang, dengan dua cara:

- **Laporan → Sumber Iklan** di Admin (`/admin/reports/attribution`). Setiap pesanan menyimpan tautan iklan pertama yang dibuka pembeli (30 hari terakhir). Ini tetap tercatat walaupun pembeli memakai ad blocker atau menekan "Tolak" di banner cookie. **Pakai ini untuk menjawab "iklan mana yang menghasilkan penjualan".**
- **Google Analytics 4 (GA4)** untuk jumlah pengunjung, halaman yang dibuka dan alur belanja. GA4 hanya aktif setelah pengunjung menekan **"Terima"**, jadi angkanya selalu lebih kecil dari jumlah pengunjung sebenarnya.

Keduanya hanya bekerja kalau tautan iklan diberi **label UTM** (langkah 4).

## 1. Buat properti GA4

1. Buka [analytics.google.com](https://analytics.google.com) dengan akun Google milik toko (bukan akun pribadi developer).
2. **Admin** (ikon roda gigi) → **Buat** → **Properti**. Nama: nama toko. Zona waktu: **Indonesia (GMT+07:00) Jakarta**. Mata uang: **Rupiah Indonesia (IDR)**.
3. Isi info bisnis, lalu pilih tujuan **"Mendorong penjualan online"** (atau yang paling mirip).
4. Saat diminta platform, pilih **Web**. Isi URL toko (misalnya `https://tokoanda.id`) dan nama aliran data, lalu **Buat aliran data**.
5. Biarkan **Pengukuran yang disempurnakan** menyala. Di ikon roda gigi-nya, **Tampilan halaman** harus aktif, termasuk **"Perubahan halaman berdasarkan peristiwa histori browser"**. Toko tidak mengirim tampilan halaman sendiri, jadi kalau ini dimatikan, GA4 tidak menghitung halaman sama sekali.
6. **Matikan pengumpulan data yang diberikan pengguna.** Buka **Admin → Pengumpulan dan modifikasi data → Pengumpulan data** dan matikan **Pengumpulan data yang diberikan pengguna** (user-provided data collection). Kalau ada pilihan **deteksi otomatis** email, nomor telepon dan alamat di setelan tag (**Admin → Aliran data → aliran web → Konfigurasi setelan tag**), matikan juga. Toko berjanji tidak mengirim data pribadi pembeli ke Google (D42).

## 2. Ambil Measurement ID

Di halaman aliran data (Admin → Pengumpulan dan modifikasi data → **Aliran data** → pilih aliran web), salin **Measurement ID**. Bentuknya `G-` lalu huruf dan angka, misalnya `G-AB12CD34EF`.

Jangan tempel kode "Google tag" atau `<script>` apa pun ke situs. Toko sudah memasangnya sendiri.

## 3. Masukkan ID ke Render

1. Buka [dashboard.render.com](https://dashboard.render.com) → layanan **petshop-frontend** → **Environment**.
2. Cari `GA_MEASUREMENT_ID` (atau **Add Environment Variable** kalau belum ada), isi dengan ID dari langkah 2, lalu **Save, rebuild, and deploy**.
3. Setelah deploy selesai, buka toko di jendela penyamaran. Banner cookie muncul di bawah. Tekan **Terima**, lalu di GA4 buka **Laporan → Realtime**: kunjungan Anda muncul dalam satu-dua menit.

Untuk mematikan GA4, kosongkan `GA_MEASUREMENT_ID` dan deploy ulang. Banner ikut hilang.

Kotak "GA4 Measurement ID" di Admin → Pengaturan Toko tidak dipakai lagi (D42).

## 4. Beri label UTM pada setiap tautan iklan

Label UTM ditempel di belakang tautan toko. Isinya:

| Label | Arti | Contoh |
|---|---|---|
| `utm_source` | Dari mana | `facebook`, `instagram`, `tiktok`, `google`, `whatsapp` |
| `utm_medium` | Jenis | `paid_social` (iklan medsos), `cpc` (iklan Google), `social` (posting biasa), `broadcast` |
| `utm_campaign` | Nama kampanye | `promo_1212`, `snack_kucing_des` |
| `utm_content` | Versi iklan (opsional) | `video_a`, `carousel_2` |
| `utm_term` | Kata kunci (opsional, iklan Google) | `snack anjing` |

Aturan: **huruf kecil semua, tanpa spasi** (pakai `_`), dan nama yang sama untuk kampanye yang sama. `Promo 12.12` dan `promo_1212` akan terhitung sebagai dua baris berbeda.

Untuk tautan manual, pakai [Campaign URL Builder](https://ga-dev-tools.google/campaign-url-builder/) atau tulis sendiri:

```
https://tokoanda.id/produk/biskuit-ayam?utm_source=instagram&utm_medium=paid_social&utm_campaign=promo_1212&utm_content=reel_kucing
```

### Meta (Facebook dan Instagram)

Di Ads Manager, buka iklan → bagian **Tujuan** / **Pelacakan** → **Parameter URL** → isi:

```
utm_source={{site_source_name}}&utm_medium=paid_social&utm_campaign={{campaign.name}}&utm_content={{ad.name}}
```

`{{site_source_name}}` diisi Meta sendiri (`fb`, `ig`, dst.), begitu juga nama kampanye dan iklan. Tanpa label pun, klik dari Meta biasanya membawa `fbclid` dan tercatat sebagai *facebook / paid_social*, tapi tanpa nama kampanye.

### TikTok Ads

Di TikTok Ads Manager, di pengaturan iklan → **URL** → **Parameter URL** (atau tambahkan langsung ke URL tujuan):

```
utm_source=tiktok&utm_medium=paid_social&utm_campaign=__CAMPAIGN_NAME__&utm_content=__CID_NAME__
```

`__CAMPAIGN_NAME__` dan `__CID_NAME__` diganti TikTok dengan nama kampanye dan nama iklan. Klik tanpa label yang membawa `ttclid` tercatat sebagai *tiktok / paid_social*.

### Google Ads

1. **Admin → Setelan akun → Penandaan otomatis: Aktif.** Setiap klik membawa `gclid` dan tercatat sebagai *google / cpc*.
2. Supaya nama kampanye juga tercatat di Sumber Iklan, isi **Sufiks URL akhir** di tingkat akun atau kampanye:

```
utm_source=google&utm_medium=cpc&utm_campaign={campaignid}&utm_term={keyword}
```

`{campaignid}` dan `{keyword}` diisi Google Ads (ValueTrack). Kalau ingin nama kampanye yang mudah dibaca, tulis namanya langsung, misalnya `utm_campaign=promo_1212`.

3. Hubungkan GA4 dengan Google Ads (langkah 5) supaya `purchase` bisa dipakai sebagai konversi.

### Bukan iklan berbayar

- Link di bio Instagram: `?utm_source=instagram&utm_medium=social&utm_campaign=bio`
- Broadcast WhatsApp: `?utm_source=whatsapp&utm_medium=broadcast&utm_campaign=promo_1212`

*Nama makro (`{{campaign.name}}`, `__CAMPAIGN_NAME__`, `{campaignid}`) mengikuti dokumentasi masing-masing platform per November 2026. Kalau tampilan Ads Manager berubah, cari "URL parameters" atau "dynamic parameters" di pusat bantuannya.*

## 5. Hubungkan GA4 dengan Search Console dan Google Ads

Kata kunci yang diketik orang di **Google** sebelum masuk ke toko tidak terlihat di GA4 maupun di Admin. Google hanya menunjukkannya di **Google Search Console**.

1. **Search Console:** di [search.google.com/search-console](https://search.google.com/search-console) → **Tambahkan properti** → pilih **Awalan URL** (bukan Domain, kecuali Anda mengelola DNS domainnya) → isi alamat toko, misalnya `https://tokoanda.id/`.
   - **Verifikasi** → pilih **Tag HTML** → salin kodenya (boleh seluruh tag `<meta …>` atau hanya isi `content`) → tempel di **Admin → Pengaturan Toko → Google Search Console (kode verifikasi)** → Simpan → kembali ke Search Console, klik **Verifikasi**. Tag langsung muncul di semua halaman toko, tanpa deploy.
   - **Sitemap:** di Search Console → **Sitemap** → isi `sitemap.xml` → **Kirim**. Sitemap dibuat otomatis dari produk dan artikel yang tampil di toko.
2. **Tautkan ke GA4:** pakai akun Google yang menjadi **Pemilik** di Search Console dan **Editor** di GA4. Di GA4: **Admin → Penautan produk → Penautan Search Console → Tautkan**, pilih properti Search Console dan aliran web toko. Setelah itu kata kunci Google muncul di GA4 di **Laporan → Search Console** (kadang perlu ditambahkan lewat **Library**).
3. **Google Ads:** di GA4, **Admin → Penautan produk → Penautan Google Ads → Tautkan**. Lalu di Google Ads impor konversi `purchase` dari GA4 supaya Google Ads tahu iklan mana yang menghasilkan penjualan.

Kedua penautan ini dilakukan pemilik akun Google toko; tidak ada kode yang perlu diubah.

## 6. Membaca hasilnya

- **Admin → Laporan → Kata Kunci Populer:** apa yang dicari pembeli di kotak pencarian toko, dan kata kunci yang **tidak menemukan produk** (tanda produk yang perlu ditambah, atau nama/tag produk yang perlu diperbaiki). Tidak menyimpan siapa yang mencari.
- **Admin → Laporan → Sumber Iklan:** pilih rentang tanggal. Setiap baris = sumber / medium / kampanye, dengan jumlah pesanan lunas, pendapatan (termasuk ongkir, tanpa refund), rata-rata per pesanan dan porsinya. *Langsung / tidak diketahui* = pembeli datang tanpa tautan berlabel. Di detail pesanan (Admin → Pesanan) ada panel **Sumber kunjungan**.
- **GA4:** **Laporan → Akuisisi → Akuisisi traffic** untuk pengunjung per sumber, **Monetisasi → Pembelian e-commerce** untuk produk yang dilihat, dimasukkan keranjang dan dibeli.
- Angka GA4 dan Sumber Iklan **tidak akan sama**: GA4 tidak melihat pengunjung yang menolak cookie atau memakai ad blocker. Untuk keputusan anggaran iklan, pakai Sumber Iklan.

## Privasi (UU PDP)

- GA4 baru berjalan setelah pengunjung menekan **Terima**. "Pengaturan cookie" di footer membuka pilihannya lagi.
- Toko tidak mengirim nama, email, nomor HP atau alamat pembeli ke Google.
- Label iklan disimpan di pesanan hanya untuk laporan ini, tidak dibagikan ke pihak lain.
- Kata kunci pencarian disimpan tanpa data pencarinya. Kata kunci yang mirip email atau nomor HP tidak disimpan.
- Sebaiknya halaman **Kebijakan Privasi** menyebut Google Analytics, apa yang diukur, dan cara mencabut persetujuan (pertanyaan terbuka 15 di `requirements.md`).
