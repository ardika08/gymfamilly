#!/usr/bin/env bash
#
# Deploy Gym Familly dari GitHub di server cPanel.
#
# Pemakaian:
#   bash deploy.sh                 # deploy penuh (git pull + build + migrate)
#   bash deploy.sh --no-migrate    # lewati migrasi database
#   bash deploy.sh --pull-only     # hanya git pull + clear cache
#
# Aman dijalankan berulang. Berhenti otomatis jika ada langkah gagal.

set -euo pipefail

APP_DIR="${APP_DIR:-}"
BRANCH="${BRANCH:-main}"
REMOTE="${REMOTE:-origin}"

DO_MIGRATE=1
DO_PULL_ONLY=0

for arg in "$@"; do
  case "$arg" in
    --no-migrate) DO_MIGRATE=0 ;;
    --pull-only)  DO_PULL_ONLY=1 ;;
    -h|--help)
      sed -n '3,9p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *) echo "Argumen tidak dikenal: $arg" >&2; exit 1 ;;
  esac
done

step() { printf '\n\033[1;36m==> %s\033[0m\n' "$1"; }
ok()   { printf '\033[1;32m    OK: %s\033[0m\n' "$1"; }
warn() { printf '\033[1;33m    PERINGATAN: %s\033[0m\n' "$1"; }
die()  { printf '\033[1;31m    GAGAL: %s\033[0m\n' "$1" >&2; exit 1; }

# ---------------------------------------------------------------------------
# 1. Tentukan direktori aplikasi
# ---------------------------------------------------------------------------
step "Menentukan direktori aplikasi"

if [ -z "$APP_DIR" ]; then
  # Cari repo git yang berisi backend/artisan
  if [ -f "$PWD/backend/artisan" ]; then
    APP_DIR="$PWD"
  else
    found="$(find "$HOME" -maxdepth 5 -type f -name artisan -not -path "*/vendor/*" 2>/dev/null | head -1)"
    [ -n "$found" ] || die "Tidak menemukan backend/artisan. Set manual: APP_DIR=/path/ke/repo bash deploy.sh"
    APP_DIR="$(cd "$(dirname "$found")/.." && pwd)"
  fi
fi

[ -d "$APP_DIR/.git" ] || die "$APP_DIR bukan repo git. Deploy ini butuh clone dari GitHub, bukan upload manual."
[ -f "$APP_DIR/backend/artisan" ] || die "$APP_DIR/backend/artisan tidak ada."

cd "$APP_DIR"
ok "APP_DIR=$APP_DIR"

# ---------------------------------------------------------------------------
# 2. Cek ada perubahan lokal yang tidak ter-commit
# ---------------------------------------------------------------------------
step "Memeriksa kondisi repository"

if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
  warn "Ada file yang berubah di server dan belum di-commit:"
  git status --short --untracked-files=no
  echo
  echo "     File di atas akan DITIMPA oleh git pull."
  echo "     Kalau itu tidak diinginkan, batalkan sekarang (Ctrl+C) lalu commit/stash dulu."
  echo
  read -r -p "     Lanjutkan? [y/N] " jawab
  case "$jawab" in
    y|Y) ;;
    *) die "Dibatalkan oleh pengguna." ;;
  esac
  git stash push -m "auto-stash sebelum deploy $(date +%Y%m%d-%H%M%S)" >/dev/null
  ok "Perubahan lokal di-stash (bisa dipulihkan: git stash list)"
fi

BEFORE="$(git rev-parse --short HEAD)"
ok "Commit sekarang: $BEFORE"

# ---------------------------------------------------------------------------
# 3. Git pull
# ---------------------------------------------------------------------------
step "Menarik kode terbaru dari $REMOTE/$BRANCH"

git fetch "$REMOTE" "$BRANCH"
git pull --ff-only "$REMOTE" "$BRANCH"

AFTER="$(git rev-parse --short HEAD)"
if [ "$BEFORE" = "$AFTER" ]; then
  ok "Sudah versi terbaru ($AFTER), tidak ada perubahan kode"
else
  ok "Update $BEFORE -> $AFTER"
  git --no-pager log --oneline "$BEFORE..$AFTER" | sed 's/^/    /'
fi

# ---------------------------------------------------------------------------
# 4. Clear cache Laravel (belum build, tapi aman dilakukan lebih awal)
# ---------------------------------------------------------------------------
step "Membersihkan cache Laravel"
# artisan ada di backend/, bukan di root repo. Tanpa cd ini, perintah gagal
# dengan "Could not open input file: artisan" dan cache view tidak terhapus.
( cd backend && php artisan view:clear && php artisan optimize:clear )
ok "Cache dibersihkan"

if [ "$DO_PULL_ONLY" = "1" ]; then
  step "Selesai (mode --pull-only)"
  exit 0
fi

# ---------------------------------------------------------------------------
# 5. Cek asset hasil build ada dan cocok dengan referensi blade
# ---------------------------------------------------------------------------
step "Memeriksa kesesuaian bundle"

BLADE="backend/resources/views/spa.blade.php"
ASSETS="backend/public/assets"

[ -f "$BLADE" ] || die "$BLADE tidak ada"

MISSING=0
while read -r ref; do
  [ -n "$ref" ] || continue
  file="$ASSETS/$(basename "$ref")"
  if [ -f "$file" ]; then
    ok "$ref"
  else
    warn "$ref TIDAK ADA di $ASSETS"
    MISSING=$((MISSING + 1))
  fi
done < <(grep -oE '/assets/[A-Za-z0-9._-]+' "$BLADE" | sort -u)

if [ "$MISSING" -gt 0 ]; then
  echo
  warn "Asset hasil build tidak lengkap di server."
  warn "Repo ini menyimpan dist/ dan assets/ untuk deploy cPanel, jadi"
  warn "seharusnya lengkap setelah git pull. Kalau tidak, ada file yang"
  warn "tidak ter-commit di sisi pengembangan."
  die "Deploy dihentikan agar situs tidak 404 seperti insiden sebelumnya."
fi

ok "Semua referensi bundle valid, situs tidak akan 404"

# ---------------------------------------------------------------------------
# 6. Migrasi database (opsional)
# ---------------------------------------------------------------------------
if [ "$DO_MIGRATE" = "1" ]; then
  step "Menjalankan migrasi database"
  PENDING="$(php artisan migrate:status --no-ansi 2>/dev/null | grep -c "Pending" || true)"
  if [ "${PENDING:-0}" -eq 0 ]; then
    ok "Tidak ada migrasi tertunda"
  else
    echo "    Ada $PENDING migrasi tertunda:"
    php artisan migrate:status --no-ansi | grep "Pending" | sed 's/^/    /'
    echo
    read -r -p "    Jalankan migrasi sekarang? [y/N] " jawab
    case "$jawab" in
      y|Y)
        php artisan migrate --force
        ok "Migrasi selesai"
        ;;
      *) warn "Migrasi dilewati" ;;
    esac
  fi
else
  step "Migrasi database dilewati (--no-migrate)"
fi

# ---------------------------------------------------------------------------
# 7. Ringkasan
# ---------------------------------------------------------------------------
step "Deploy selesai"
echo "    Commit : $AFTER"
echo "    Waktu  : $(date '+%Y-%m-%d %H:%M:%S')"
echo
echo "    Langkah berikutnya (di browser):"
echo "      1. Buka aplikasi, tekan Ctrl+Shift+R (hard refresh)"
echo "      2. Admin -> Keuangan, periode 01/11/2026 - 27/11/2026"
echo "      3. Total Pemasukan harus Rp 9.830.000 (sebelumnya Rp 7.350.000)"
echo
