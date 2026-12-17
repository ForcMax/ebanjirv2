# Paras Air Sungai Kelantan

Pengganti tidak rasmi untuk eBanjir Kelantan. Data disalin daripada publicinfobanjir.water.gov.my (JPS) setiap 30 minit menggunakan GitHub Actions dan dipaparkan melalui GitHub Pages. Semuanya percuma.

## Pasang
1. Cipta repositori **awam** baharu di GitHub dan muat naik semua fail dalam folder ini (termasuk `.github/`).
2. Settings > Pages > Source: **Deploy from a branch**, branch `main`, folder `/ (root)`.
3. Tab Actions > "Kemas kini data" > **Run workflow**. Semak log; jika berjaya, fail `data/latest.json` akan terisi.
4. Laman anda ada di `https://<nama-anda>.github.io/<nama-repo>/`.

## Fail
- `scripts/scrape.py` mengambil dan menghuraikan jadual JPS.
- `data/latest.json` bacaan terkini; `data/history/TARIKH.json` bacaan sepanjang hari untuk jadual harian.
- `index.html` laman web (jadual semua stesen + laporan harian gaya eBanjir).

## Jika gagal
- "Tiada stesen dijumpai": JPS mungkin mengubah struktur halaman. Laraskan `HEADERS`/`DEFAULT` dalam `scrape.py`.
- Ralat sambungan (timeout/403): laman JPS mungkin menyekat pelayan GitHub. Jalankan `python scripts/scrape.py` di PC/Raspberry Pi di Malaysia dengan cron, kemudian `git push` data.
