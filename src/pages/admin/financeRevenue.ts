import type { Membership } from '../../types/models';

/**
 * Menentukan apakah sebuah transaksi membership benar-benar menghasilkan uang
 * masuk ke kas gym.
 *
 * Latar belakang (laporan klien November 2026, "laba bersih berkurang"):
 *
 * 1. Versi lama memakai `status === 'aktif'`. SALAH, karena status berubah
 *    otomatis jadi 'kedaluwarsa' begitu tanggal_berakhir lewat
 *    (MembershipService). Uang yang sudah diterima ikut hilang dari laporan,
 *    dan angkanya turun terus setiap hari. Paling parah pada paket Harian yang
 *    masa aktifnya habis di hari yang sama.
 *
 * 2. Versi perbaikan pertama memakai `paid_at` saja. JUGA SALAH, karena
 *    `paid_at` hanya diisi oleh alur pembayaran Duitku
 *    (DuitkuController). Pembayaran transfer manual / upload bukti yang
 *    diverifikasi admin hanya mengisi `verified_at`, sehingga transaksi sah
 *    terbuang dan laporan menampilkan Rp 0.
 *
 * Aturan yang benar:
 *   - paid_at terisi     -> Duitku, uang sudah diterima otomatis
 *   - verified_at terisi -> transfer manual yang sudah dicek admin
 *   - keduanya kosong    -> tagihan tidak pernah dibayar
 *                           (ExpirePendingDuitku), JANGAN dihitung
 *   - status 'menunggu_pembayaran' yang belum diverifikasi -> belum dihitung
 */
export function isPaidTransaction(payment: Membership): boolean {
  return Boolean(payment.paid_at || payment.verified_at);
}

/**
 * Apakah transaksi ini sudah dibayar tetapi masa aktifnya sudah berakhir.
 * Dipakai untuk memberi keterangan di tabel agar admin tidak bingung melihat
 * transaksi berstatus 'kedaluwarsa' yang tetap masuk hitungan pemasukan.
 */
export function isExpiredButPaid(payment: Membership): boolean {
  return isPaidTransaction(payment) && payment.status !== 'aktif';
}
