#!/usr/bin/env bash
#
# Cek konsistensi referensi bundle di spa.blade.php dengan file yang
# benar-benar ada di backend/public/assets/.
#
# Latar belakang: produksi pernah mati total karena spa.blade.php menunjuk
# bundle yang tidak pernah di-upload (route /assets/{file} -> abort(404)).
# Jalankan script ini sebelum commit / sebelum deploy.
#
# Exit 0 = aman, exit 1 = ada referensi menggantung.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BLADE="$ROOT/backend/resources/views/spa.blade.php"
ASSETS_DIR="$ROOT/backend/public/assets"

if [ ! -f "$BLADE" ]; then
  echo "ERROR: spa.blade.php tidak ditemukan di $BLADE" >&2
  exit 1
fi

if [ ! -d "$ASSETS_DIR" ]; then
  echo "ERROR: direktori assets tidak ditemukan di $ASSETS_DIR" >&2
  exit 1
fi

# Ambil semua referensi /assets/... dari blade (js & css)
mapfile -t REFS < <(grep -oE '/assets/[A-Za-z0-9._-]+' "$BLADE" | sort -u)

if [ "${#REFS[@]}" -eq 0 ]; then
  echo "ERROR: tidak ada referensi /assets/ ditemukan di spa.blade.php" >&2
  exit 1
fi

MISSING=0
echo "Memeriksa referensi bundle di spa.blade.php:"
for ref in "${REFS[@]}"; do
  file="$ASSETS_DIR/$(basename "$ref")"
  if [ -f "$file" ]; then
    printf '  OK      %s\n' "$ref"
  else
    printf '  MISSING %s  <-- TIDAK ADA di backend/public/assets/\n' "$ref"
    MISSING=$((MISSING + 1))
  fi
done

echo
if [ "$MISSING" -gt 0 ]; then
  echo "GAGAL: $MISSING referensi menggantung."
  echo "Aplikasi akan 404 di produksi. Sinkronkan dulu:"
  echo "  npm run build && cp -f dist/assets/* backend/public/assets/"
  exit 1
fi

# Peringatan tambahan: ada asset yatim (tidak direferensikan & bukan chunk lazy)
echo "Semua referensi valid. Deploy aman."
