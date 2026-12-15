#!/bin/bash
set -eu
target="${XDG_DATA_HOME:-$HOME/.local/share}/gnome-shell/extensions/codesnap@local"
[ ! -L "$target" ] && [ -f "$target/.codesnap-01" ] || { echo 'Установка CodeSnap не найдена'; exit 1; }
gnome-extensions disable codesnap@local 2>/dev/null || true
rm -f -- "$target"/{.codesnap-01,metadata.json,selection.js,extension.js,engine.py,LICENSE} "$target"/schemas/{gschemas.compiled,org.gnome.shell.extensions.codesnap.gschema.xml}
rmdir "$target/schemas" "$target"
