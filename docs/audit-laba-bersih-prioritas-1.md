# Panduan Prioritas 1 — Verifikasi Angka Laba Bersih Klien

**Tujuan:** membuktikan secara angka apakah selisih laba bersih klien berasal
dari bug voucher (sudah diperbaiki di `fdc317f`) atau dari penyebab lain.

**Yang dibutuhkan:** data transaksi periode yang dikeluhkan, dalam bentuk
export CSV/Excel dari halaman Admin → Keuangan.

---

## Langkah 1 — Minta klien memberi angka

Tanyakan **3 hal** ini saja:

1. **Rentang tanggal** yang mereka pakai saat melihat laporan
   (mis. "1–30 November 2026").
2. **Total Pemasukan** yang tampil.
3. **Laba Bersih** yang tampil.

Kalau mereka hanya menyebut "laba bersih kurang", minta angka pastinya —
tanpa angka, tidak ada yang bisa dibandingkan.

> Kalau klien punya screenshot halaman Keuangan periode itu, itu sudah cukup.

## Langkah 2 — Minta export transaksi

Dari aplikasi, halaman **Admin → Keuangan**:

1. Set **Tanggal Mulai** dan **Tanggal Akhir** persis seperti yang dipakai klien
2. Set filter **Status** = `Semua status`
3. Set filter **Metode** = `Semua metode`
4. Klik **Export Excel** (atau **Export CSV**)

File yang dihasilkan berisi kolom: Nama Member, Email Member, Nama Paket,
Status Membership, Metode Pembayaran, Nominal Pembayaran, Tanggal Transaksi,
Bukti Pembayaran.

Yang penting: **Nominal Pembayaran** dan **Status Membership**.

## Langkah 3 — Jalankan rekonsiliasi

```bash
cd gymfamilly
python3 scripts/reconcile_profit.py path/ke/transaksi.csv --pengeluaran <total>
```

`--pengeluaran` diisi **Total Pengeluaran** yang tampil di halaman Keuangan
pada periode yang sama. Kalau dikosongkan, laba bersih dihitung dengan
pengeluaran Rp 0.

Contoh:

```bash
python3 scripts/reconcile_profit.py ~/Downloads/keuangan-november.csv --pengeluaran 4250000
```

## Langkah 4 — Baca hasilnya

Script mencetak 6 bagian. Yang menentukan:

### Bagian "PERHITUNGAN LABA BERSIH"
Angka yang dihitung ulang dari data mentah. Ini **angka acuan**.

### Bagian "PEMBANDINGAN DENGAN ANGKA KLIEN"
Isi angka klien di sini secara manual, lalu hitung sendiri selisihnya:

```
Selisih = angka_klien - angka_sistem
```

| Hasil | Arti | Tindakan |
|---|---|---|
| **Selisih = 0** | Perhitungan sudah benar | Masalahnya di data input, bukan rumus. Lanjut ke Langkah 5. |
| **Selisih positif** (klien lebih besar) | Klien melihat versi **lama** (sebelum fix voucher) | Deploy `fdc317f`, selesai. |
| **Selisih negatif** (klien lebih kecil) | Ada pengeluaran ganda / transaksi hilang | Lanjut ke Langkah 5. |

**Cara memastikan apakah klien melihat versi lama:** jumlahkan nominal
transaksi yang memakai voucher. Kalau nilainya **sama persis** dengan
selisihnya, itu konfirmasi kuat bahwa penyebabnya bug voucher.

### Bagian "DETEKSI PERUBAHAN HARGA PAKET"
Kalau muncul peringatan seperti:

```
! Paket 'Member Bulanan' punya 2 nominal berbeda:
    Rp 400.000 s/d Rp 500.000  (selisih Rp 100.000)
```

Ada dua kemungkinan: transaksi ber-voucher, **atau** harga paket pernah
diubah. Untuk membedakannya, cek di aplikasi apakah paket tersebut punya
voucher aktif pada periode itu.

Kalau ternyata harga paket pernah diubah **dan** nominal historis ikut
berubah → itu masalah "tidak ada snapshot harga" (prioritas 2).

### Bagian "TRANSAKSI BERNOMINAL NOL"
Transaksi yang paketnya sudah dihapus atau harganya kosong. Ini **tidak**
mengurangi laba, tapi menandakan data tidak lengkap.

---

## Langkah 5 — Kalau selisihnya bukan karena voucher

Periksa tiga hal ini secara berurutan:

**A. Pengeluaran ganda.**
Cocokkan Total Pengeluaran di halaman Keuangan dengan daftar pengeluaran
yang benar-benar dibayar. Satu entri dobel langsung mengurangi laba.

**B. Transaksi masuk periode yang salah.**
Aplikasi memfilter berdasarkan `created_at`, bukan `paid_at`. Membership
yang dibuat 28 Desember tapi dibayar 3 Januari akan terhitung di
**Desember**, bukan Januari. Cek transaksi di sekitar batas periode.

**C. Dashboard vs Keuangan.**
Dashboard memakai rumus berbeda (`AdminController::dashboard`, harga paket
saat ini, tanpa filter periode). Kalau klien membandingkan angka Dashboard
dengan halaman Keuangan, selisihnya wajar dan bukan bug.

---

## Batasan yang perlu dipahami

Script ini menghitung dari **nominal yang tersimpan di export**. Nominal
tersebut dihitung aplikasi dari harga paket dikurangi voucher.

Kalau harga paket pernah diubah setelah transaksi terjadi, export akan
menampilkan harga **sekarang**, bukan harga saat transaksi. Dalam kasus itu
script tetap akan menunjukkan selisih — tapi penyebabnya bukan voucher, dan
itu justru bukti bahwa masalah snapshot harga (prioritas 2) nyata.

---

## Ringkasan alur

```
Angka klien + export CSV
        ↓
python3 scripts/reconcile_profit.py
        ↓
   Selisih = 0?  →  masalah data input
        ↓ tidak
   Sama dengan total voucher?  →  deploy fdc317f, selesai
        ↓ tidak
   Ada peringatan harga paket?  →  prioritas 2 (snapshot harga)
        ↓ tidak
   Cek pengeluaran ganda & basis tanggal
```
