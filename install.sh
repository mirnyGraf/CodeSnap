#!/bin/bash
set -eu
cd "$(dirname "$0")"
target="${XDG_DATA_HOME:-$HOME/.local/share}/gnome-shell/extensions/codesnap@local"
if [ -e "$target" ]; then echo "Уже существует $target"; exit 1; fi
command -v tesseract >/dev/null
for lang in eng rus; do
    tesseract --list-langs 2>/dev/null | grep -qx "$lang" || { echo "Install tesseract-ocr-$lang"; exit 1; }
done
command -v glib-compile-schemas >/dev/null
/usr/bin/python3 -m unittest -v
mkdir -p "$(dirname "$target")"
stage=$(mktemp -d "$(dirname "$target")/.codesnap.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
cp metadata.json selection.js extension.js engine.py LICENSE "$stage/"
mkdir "$stage/schemas"
cp schemas/*.xml "$stage/schemas/"
glib-compile-schemas --strict "$stage/schemas"
touch "$stage/.codesnap-01"
mv -T "$stage" "$target"
echo 'Выйдите из сеанса GNOME, войдите снова и выполните gnome-extensions enable codesnap@local'
