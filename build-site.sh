#!/usr/bin/env bash
# Сборка сайта для Render (Static Site): в интернет публикуется ТОЛЬКО папка public/
# с файлами сайта. Код бота, README и служебные файлы наружу не попадают.
# Render → Settings: Build Command `bash build-site.sh`, Publish Directory `public`.
set -euo pipefail
cd "$(dirname "$0")"
rm -rf public
mkdir public
cp -r index.html robots.txt llms.txt css js data assets admin public/
node scripts/site-assets.cjs
node scripts/geo.cjs
node tests/geo.cjs
echo "Site built: $(find public -type f | wc -l) files"
