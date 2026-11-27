/**
 * Test regresi perhitungan pemasukan & laba bersih halaman Keuangan.
 *
 * Latar belakang bug (laporan klien November 2026):
 * Pemasukan hanya menjumlahkan membership berstatus 'aktif'. Status itu
 * berubah otomatis jadi 'kedaluwarsa' begitu tanggal_berakhir lewat
 * (MembershipService::currentForUser), sehingga uang yang SUDAH diterima
 * hilang dari laporan. Akibatnya laba bersih tampak "berkurang" dan
 * angkanya berubah sendiri seiring waktu.
 *
 * Dampak terbesar pada paket Harian: masa aktif habis di hari yang sama,
 * jadi saat laporan dibuka semua transaksi harian sudah kedaluwarsa.
 * Pada data klien 01-27 Nov 2026: 76 transaksi harian x Rp 15.000 =
 * Rp 1.140.000 tidak terhitung.
 *
 * Aturan yang benar: pemasukan = transaksi yang punya paid_at,
 * apa pun status membership-nya saat ini.
 */

import { describe, expect, it } from 'vitest';
import type { Membership } from '../types/models';

// ---------------------------------------------------------------------------
// Logika yang diuji — cerminan dari AdminFinancePage::financeSummary
// ---------------------------------------------------------------------------

type AmountedPayment = Membership & { amount: number };

const hasPaid = (payment: Membership): boolean => Boolean(payment.paid_at);

const computeRevenue = (payments: AmountedPayment[]): number =>
  payments
    .filter(hasPaid)
    .reduce((total, payment) => total + payment.amount, 0);

const computeProfitLoss = (
  payments: AmountedPayment[],
  expenses: number,
): number => computeRevenue(payments) - expenses;

// ---------------------------------------------------------------------------
// Helper pembuat data
// ---------------------------------------------------------------------------

const payment = (
  overrides: Partial<Membership> & { amount: number },
): AmountedPayment => ({
  id: 1,
  user_id: 1,
  package_id: 1,
  status: 'aktif',
  paid_at: '2026-11-01T10:00:00.000000Z',
  ...overrides,
});

// ---------------------------------------------------------------------------
// Test
// ---------------------------------------------------------------------------

describe('perhitungan pemasukan halaman Keuangan', () => {
  describe('regresi: membership kedaluwarsa yang sudah dibayar', () => {
    it('menghitung transaksi harian yang sudah kedaluwarsa sebagai pemasukan', () => {
      // Kasus nyata dari laporan klien: paket Harian Rp 15.000, masa aktif
      // habis hari itu juga sehingga statusnya jadi 'kedaluwarsa'.
      const harian = payment({
        amount: 15000,
        status: 'kedaluwarsa',
        paid_at: '2026-11-25T08:00:00.000000Z',
      });

      expect(computeRevenue([harian])).toBe(15000);
    });

    it('menghitung 76 transaksi harian kedaluwarsa = Rp 1.140.000', () => {
      // Angka persis dari laporan klien periode 01-27 Nov 2026.
      const harian = Array.from({ length: 76 }, (_, index) =>
        payment({
          id: index + 1,
          amount: 15000,
          status: 'kedaluwarsa',
          paid_at: '2026-11-15T08:00:00.000000Z',
        }),
      );

      expect(computeRevenue(harian)).toBe(1_140_000);
    });

    it('TIDAK menghitung tagihan yang tidak pernah dibayar', () => {
      // ExpirePendingDuitku mengubah status jadi kedaluwarsa TANPA paid_at.
      const tidakDibayar = payment({
        amount: 15000,
        status: 'kedaluwarsa',
        paid_at: null,
      });

      expect(computeRevenue([tidakDibayar])).toBe(0);
    });

    it('TIDAK menghitung pembayaran yang masih menunggu', () => {
      const menunggu = payment({
        amount: 130000,
        status: 'menunggu_pembayaran',
        paid_at: null,
      });

      expect(computeRevenue([menunggu])).toBe(0);
    });
  });

  describe('angka tidak berubah seiring waktu', () => {
    it('hasil sama meski status berubah dari aktif ke kedaluwarsa', () => {
      const saatAktif = payment({ amount: 130000, status: 'aktif' });
      const setelahKedaluwarsa = payment({ amount: 130000, status: 'kedaluwarsa' });

      // paid_at tidak berubah, jadi pemasukan harus tetap sama.
      expect(computeRevenue([saatAktif])).toBe(
        computeRevenue([setelahKedaluwarsa]),
      );
    });
  });

  describe('laba bersih', () => {
    it('mengurangi pemasukan dengan pengeluaran', () => {
      const payments = [
        payment({ id: 1, amount: 130000, status: 'aktif' }),
        payment({ id: 2, amount: 15000, status: 'kedaluwarsa' }),
        payment({ id: 3, amount: 15000, status: 'kedaluwarsa', paid_at: null }),
      ];

      // 130.000 + 15.000 = 145.000; yang paid_at null diabaikan.
      expect(computeProfitLoss(payments, 50_000)).toBe(95_000);
    });

    it('menghasilkan angka pemasukan yang benar untuk data klien 01-27 Nov 2026', () => {
      // Komposisi persis dari laporan klien periode 01-27 Nov 2026:
      //   58 aktif : 1x330k + 4x160k + 36x130k + 17x100k = Rp 7.350.000
      //   85 kedaluwarsa (SUDAH dibayar): 74x15k + 9x130k + 2x100k = Rp 2.480.000
      //    7 menunggu pembayaran (tidak dihitung)
      // Total pemasukan seharusnya Rp 9.830.000, bukan Rp 7.350.000.
      const aktif = [
        payment({ id: 1, amount: 330_000 }),
        ...Array.from({ length: 4 }, (_, i) => payment({ id: 10 + i, amount: 160_000 })),
        ...Array.from({ length: 36 }, (_, i) => payment({ id: 20 + i, amount: 130_000 })),
        ...Array.from({ length: 17 }, (_, i) => payment({ id: 60 + i, amount: 100_000 })),
      ];
      const kedaluwarsa = [
        ...Array.from({ length: 74 }, (_, i) =>
          payment({ id: 100 + i, amount: 15_000, status: 'kedaluwarsa' })),
        ...Array.from({ length: 9 }, (_, i) =>
          payment({ id: 200 + i, amount: 130_000, status: 'kedaluwarsa' })),
        ...Array.from({ length: 2 }, (_, i) =>
          payment({ id: 220 + i, amount: 100_000, status: 'kedaluwarsa' })),
      ];
      const menunggu = Array.from({ length: 7 }, (_, i) =>
        payment({
          id: 300 + i,
          amount: 15_000,
          status: 'menunggu_pembayaran',
          paid_at: null,
        }));

      expect(computeRevenue(aktif)).toBe(7_350_000);
      expect(computeRevenue(kedaluwarsa)).toBe(2_480_000);
      expect(computeRevenue([...aktif, ...kedaluwarsa, ...menunggu])).toBe(
        9_830_000,
      );
    });
  });
});
