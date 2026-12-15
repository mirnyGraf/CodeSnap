#!/bin/bash
set -eu
cd "$(dirname "$0")"
dir="${XDG_DATA_HOME:-$HOME/.local/share}/gnome-shell/extensions/codesnap@local"
file="$dir/engine.py"
backup="$PWD/engine.previous-0.5.2"
[ -f "$dir/.codesnap-01" ] && [ -f "$file" ] || { echo 'CodeSnap не найден'; exit 1; }
case "${1:-apply}" in
apply)
 tesseract --list-langs 2>/dev/null | grep -qx rus || { echo "Установите sudo apt install tesseract-ocr-rus"; exit 1; }
 /usr/bin/python3 -m unittest -v
 if cmp -s engine.py "$file"; then echo 'Уже обновлено'; exit 0; fi
 [ ! -e "$backup" ] || { echo 'Резервная копия уже есть'; exit 1; }
 cp "$file" "$backup"
 src=engine.py;;
rollback)
 cmp -s engine.py "$file" && [ -f "$backup" ] || exit 1
 src="$backup";;
*) exit 2;;
esac
tmp=$(mktemp "$dir/.engine.XXXXXX")
trap 'rm -f "$tmp"' EXIT
cp "$src" "$tmp"
mv -f "$tmp" "$file"
echo 'Готово'
