#!/usr/bin/env python3
"""
Rekonsiliasi laba bersih Gym Familly.

Tujuan: membandingkan angka Total Pemasukan / Laba Bersih yang tampil di
halaman Admin > Keuangan dengan angka yang seharusnya, lalu menunjukkan
dari mana selisihnya berasal.

Dipakai untuk audit laporan klien ("nominal laba bersih berkurang").

Input: file CSV hasil export halaman Keuangan (tombol Export Excel/CSV),
atau CSV manual dengan kolom minimal:
    - Nominal Pembayaran
    - Status Membership

Kolom opsional yang membuat analisis lebih tajam:
    - Nama Paket
    - Tanggal Transaksi

Pemakaian:
    python3 reconcile_profit.py transaksi.csv
    python3 reconcile_profit.py transaksi.csv --pengeluaran 1500000
    python3 reconcile_profit.py transaksi.csv --harga-paket paket.csv

Exit code 0 = analisis selesai, 1 = input tidak valid.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

# Batas bawah nominal, sama dengan aturan backend
# (DuitkuController::expectedAmountFor, AdminController::verifyPayment).
MIN_AMOUNT = 1000

# Status yang dihitung sebagai pemasukan nyata (lihat AdminFinancePage
# financeSummary: `approved = filteredPayments.filter(status === 'aktif')`).
STATUS_REVENUE = {"aktif"}


# --------------------------------------------------------------------------
# Parsing
# --------------------------------------------------------------------------

def parse_currency(value: str | None) -> int:
    """Ubah 'Rp 500.000' / '500000' / 'Rp500.000,00' menjadi int rupiah."""
    if value is None:
        return 0
    text = str(value).strip()
    if not text or text in {"-", "--"}:
        return 0

    # Buang prefix mata uang dan spasi non-breaking
    text = re.sub(r"(?i)\brp\.?\s*", "", text).replace("\xa0", " ").strip()

    # Format Indonesia: titik = pemisah ribuan, koma = desimal
    text = text.replace(".", "").replace(",", ".")

    # Buang sisa karakter selain digit, minus, titik
    text = re.sub(r"[^\d.\-]", "", text)

    if not text or text in {"-", ".", "-."}:
        return 0

    try:
        return int(round(float(text)))
    except ValueError:
        return 0


def find_column(headers: list[str], *candidates: str) -> str | None:
    """Cari kolom berdasarkan beberapa kemungkinan nama (case-insensitive)."""
    lowered = {h.strip().lower(): h for h in headers}
    for cand in candidates:
        if cand.lower() in lowered:
            return lowered[cand.lower()]
    # Fallback: pencocokan sebagian
    for cand in candidates:
        for low, original in lowered.items():
            if cand.lower() in low:
                return original
    return None


@dataclass
class Row:
    member: str
    package: str
    status: str
    amount: int
    date: str


@dataclass
class Analysis:
    rows: list[Row] = field(default_factory=list)
    skipped: list[Row] = field(default_factory=list)

    @property
    def active(self) -> list[Row]:
        return [r for r in self.rows if r.status in STATUS_REVENUE]

    @property
    def total_revenue(self) -> int:
        return sum(r.amount for r in self.active)

    @property
    def total_all(self) -> int:
        return sum(r.amount for r in self.rows)


def load_csv(path: Path) -> Analysis:
    """Baca CSV export, tangani delimiter ';' (format export aplikasi) dan ','."""
    raw = path.read_bytes()

    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise SystemExit(f"GAGAL: encoding file tidak dikenali: {path}")

    # Deteksi delimiter dari baris pertama
    first_line = text.splitlines()[0] if text.splitlines() else ""
    delimiter = ";" if first_line.count(";") > first_line.count(",") else ","

    reader = csv.DictReader(text.splitlines(), delimiter=delimiter)
    if not reader.fieldnames:
        raise SystemExit("GAGAL: file CSV tidak punya baris header.")

    headers = list(reader.fieldnames)

    col_amount = find_column(headers, "Nominal Pembayaran", "nominal", "amount", "harga")
    col_status = find_column(headers, "Status Membership", "status")
    col_package = find_column(headers, "Nama Paket", "paket", "package")
    col_member = find_column(headers, "Nama Member", "member", "nama")
    col_date = find_column(headers, "Tanggal Transaksi", "tanggal", "date")

    missing = []
    if not col_amount:
        missing.append("Nominal Pembayaran")
    if not col_status:
        missing.append("Status Membership")
    if missing:
        raise SystemExit(
            "GAGAL: kolom wajib tidak ditemukan: " + ", ".join(missing) + "\n"
            "Kolom yang ada: " + ", ".join(headers) + "\n\n"
            "Pastikan memakai file hasil export dari halaman Keuangan\n"
            "(tombol Export Excel / Export CSV)."
        )

    analysis = Analysis()
    for raw_row in reader:
        status = (raw_row.get(col_status) or "").strip().lower()
        # Normalisasi label status yang ditampilkan aplikasi
        status = {
            "menunggu pembayaran": "menunggu_pembayaran",
            "menunggu_pembayaran": "menunggu_pembayaran",
            "aktif": "aktif",
            "kedaluwarsa": "kedaluwarsa",
        }.get(status, status)

        row = Row(
            member=(raw_row.get(col_member) or "-").strip() if col_member else "-",
            package=(raw_row.get(col_package) or "-").strip() if col_package else "-",
            status=status,
            amount=parse_currency(raw_row.get(col_amount)),
            date=(raw_row.get(col_date) or "-").strip() if col_date else "-",
        )
        analysis.rows.append(row)

    return analysis


# --------------------------------------------------------------------------
# Laporan
# --------------------------------------------------------------------------

def rupiah(value: int) -> str:
    sign = "-" if value < 0 else ""
    return f"{sign}Rp {abs(value):,}".replace(",", ".")


def print_report(analysis: Analysis, expenses: int, source: Path) -> None:
    rows = analysis.rows
    active = analysis.active
    pending = [r for r in rows if r.status == "menunggu_pembayaran"]
    expired = [r for r in rows if r.status == "kedaluwarsa"]
    other = [r for r in rows if r.status not in {"aktif", "menunggu_pembayaran", "kedaluwarsa"}]

    revenue = analysis.total_revenue
    profit = revenue - expenses
    zero_amount = [r for r in rows if r.amount == 0]

    print("=" * 68)
    print("REKONSILIASI LABA BERSIH — GYM FAMILLY")
    print("=" * 68)
    print(f"Sumber data    : {source.name}")
    print(f"Jumlah baris   : {len(rows)}")
    print()

    print("-" * 68)
    print("KOMPOSISI TRANSAKSI")
    print("-" * 68)
    print(f"  Aktif              : {len(active):>4} transaksi  {rupiah(sum(r.amount for r in active)):>18}")
    print(f"  Menunggu pembayaran: {len(pending):>4} transaksi  {rupiah(sum(r.amount for r in pending)):>18}")
    print(f"  Kedaluwarsa        : {len(expired):>4} transaksi  {rupiah(sum(r.amount for r in expired)):>18}")
    if other:
        print(f"  Status lain        : {len(other):>4} transaksi  {rupiah(sum(r.amount for r in other)):>18}")
    print(f"  {'TOTAL SEMUA':<19}: {len(rows):>4} transaksi  {rupiah(analysis.total_all):>18}")
    print()

    print("-" * 68)
    print("PERHITUNGAN LABA BERSIH")
    print("-" * 68)
    print(f"  Total Pemasukan (aktif) : {rupiah(revenue):>20}")
    print(f"  Total Pengeluaran       : {rupiah(-expenses):>20}")
    print(f"  {'LABA BERSIH':<24}: {rupiah(profit):>20}")
    print()

    # Bagian inti audit: kesesuaian dengan data klien
    print("-" * 68)
    print("PEMBANDINGAN DENGAN ANGKA KLIEN")
    print("-" * 68)
    print("  Isi angka yang dilihat klien di halaman Keuangan:")
    print()
    print(f"    Total Pemasukan klien : Rp ______________   (sistem: {rupiah(revenue)})")
    print(f"    Laba Bersih klien     : Rp ______________   (sistem: {rupiah(profit)})")
    print()
    print("  Selisih = klien - sistem. Kalau selisihnya NOL, perhitungan")
    print("  sudah benar dan masalahnya di tempat lain (mis. data input).")
    print()

    # Pemeriksaan kualitas data
    issues: list[str] = []
    if zero_amount:
        issues.append(
            f"{len(zero_amount)} transaksi bernominal Rp 0 — kemungkinan paketnya "
            f"sudah dihapus atau harganya kosong."
        )
    if other:
        issues.append(
            f"{len(other)} transaksi berstatus tak dikenal: "
            + ", ".join(sorted({r.status for r in other}))
        )
    if not active:
        issues.append("Tidak ada transaksi berstatus 'aktif' — pemasukan akan tampil Rp 0.")

    if issues:
        print("-" * 68)
        print("PERINGATAN KUALITAS DATA")
        print("-" * 68)
        for issue in issues:
            print(f"  ! {issue}")
        print()

    # Transaksi bernilai 0, berguna untuk ditelusuri
    if zero_amount:
        print("-" * 68)
        print("TRANSAKSI BERNOMINAL NOL")
        print("-" * 68)
        for row in zero_amount[:20]:
            print(f"  {row.date:<16} {row.member[:24]:<24} {row.package[:20]:<20} {row.status}")
        if len(zero_amount) > 20:
            print(f"  ... dan {len(zero_amount) - 20} lainnya")
        print()

    # Ringkasan per paket, untuk mendeteksi harga yang tidak wajar
    by_package: dict[str, list[Row]] = {}
    for row in active:
        by_package.setdefault(row.package, []).append(row)

    if by_package:
        print("-" * 68)
        print("RINCIAN PER PAKET (transaksi aktif)")
        print("-" * 68)
        print(f"  {'Paket':<26} {'Jml':>4} {'Total':>18} {'Rata-rata':>14}")
        for package in sorted(by_package, key=lambda p: -sum(r.amount for r in by_package[p])):
            items = by_package[package]
            total = sum(r.amount for r in items)
            avg = total // len(items)
            print(f"  {package[:26]:<26} {len(items):>4} {rupiah(total):>18} {rupiah(avg):>14}")
        print()

        # Deteksi harga tidak seragam dalam paket yang sama.
        # Ini indikator kuat bahwa harga paket berubah antar waktu
        # (masalah "tidak ada snapshot harga").
        print("-" * 68)
        print("DETEKSI PERUBAHAN HARGA PAKET")
        print("-" * 68)
        found = False
        for package, items in by_package.items():
            amounts = {r.amount for r in items}
            if len(amounts) > 1:
                found = True
                lo, hi = min(amounts), max(amounts)
                print(f"  ! Paket '{package}' punya {len(amounts)} nominal berbeda:")
                print(f"      {rupiah(lo)} s/d {rupiah(hi)}  (selisih {rupiah(hi - lo)})")
                print(f"      Kemungkinan: ada voucher, atau harga paket diubah.")
        if not found:
            print("  Semua transaksi dalam satu paket bernominal seragam.")
        print()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Rekonsiliasi laba bersih dari export CSV halaman Keuangan.",
    )
    parser.add_argument("csv", type=Path, help="File CSV hasil export")
    parser.add_argument(
        "--pengeluaran",
        type=parse_currency,
        default=0,
        help="Total pengeluaran periode (opsional, untuk hitung laba bersih)",
    )
    args = parser.parse_args()

    if not args.csv.exists():
        print(f"GAGAL: file tidak ditemukan: {args.csv}", file=sys.stderr)
        return 1

    analysis = load_csv(args.csv)

    if not analysis.rows:
        print("GAGAL: CSV tidak berisi baris data.", file=sys.stderr)
        return 1

    print_report(analysis, args.pengeluaran, args.csv)
    return 0


if __name__ == "__main__":
    sys.exit(main())
