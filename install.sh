#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 maxlinux2000
# =============================================================================
#  install.sh — MCP Calculadora · Linux y macOS
#
#  Busca un Python 3.10 o superior (primero KASAII_PYTHON) y le pasa todo a
#  installer/install.py.
#
#  Uso:
#    ./install.sh                       instala o actualiza (pregunta antes)
#    ./install.sh -y                    sin preguntas
#    ./install.sh --home DIR -y         instala en DIR (así lo llama la tienda de KASAII)
#    ./install.sh --token [T]           activa auth bearer (genera token si no se da)
#    ./install.sh --service             además, arranque automático (uso sin KASAII)
#    ./install.sh --status              estado
#    ./install.sh --uninstall           para y borra la carpeta y su arranque automático
#    ./install.sh --dry-run             solo muestra qué haría
#  Otras: --ia-dir DIR, --python RUTA, --lang es|en|fr|it, --no-service (no hace nada).
#  Entorno: KASAII_PYTHON, IA_DIR, KASAII=1, KASAII_TARGET, KASAII_LANG, PYTHON.
# =============================================================================
# Compatible con el bash 3.2 de macOS. Sin readlink -f, sed -i ni grep -P.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"

case "${1:-}" in -h|--help) sed -n '4,/^# ====*$/p' "$0" | sed '1d;$d' | sed 's/^# \{0,1\}//'; exit 0 ;; esac

py_ok() { "$1" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1; }

# 1) --python RUTA  2) KASAII_PYTHON  3) PYTHON  4) búsqueda
PY=""
prev=""
for a in "$@"; do
  [ "$prev" = "--python" ] && PY="$a"
  prev="$a"
done
for cand in "$PY" "${KASAII_PYTHON:-}" "${PYTHON:-}"; do
  [ -n "$cand" ] || continue
  if py_ok "$cand"; then PY="$cand"; break; fi
  echo "⚠ $cand: Python < 3.10 ?" >&2
  PY=""
done
if [ -z "$PY" ]; then
  for c in python3.13 python3.12 python3.11 python3.10 \
           /opt/homebrew/bin/python3 /usr/local/bin/python3 \
           /Library/Frameworks/Python.framework/Versions/Current/bin/python3 python3; do
    p="$(command -v "$c" 2>/dev/null || true)"
    [ -n "$p" ] || continue
    # En macOS, /usr/bin/python3 sin Command Line Tools abre un diálogo de instalación: no tocarlo.
    if [ "$(uname -s)" = Darwin ] && [ "$p" = /usr/bin/python3 ] && ! xcode-select -p >/dev/null 2>&1; then continue; fi
    if py_ok "$p"; then PY="$p"; break; fi
  done
fi

if [ -z "$PY" ]; then
  # Idioma: --lang > KASAII_LANG > inglés. El texto está en i18n/<idioma>.json (clave en español).
  lang="${KASAII_LANG:-en}"
  prev=""
  for a in "$@"; do [ "$prev" = "--lang" ] && lang="$a"; prev="$a"; done
  lang="$(printf '%s' "$lang" | cut -c1-2 | tr '[:upper:]' '[:lower:]')"
  case "$lang" in es|fr|it) ;; *) lang=en ;; esac
  msg="Hace falta Python 3.10 o superior. Instálalo y vuelve a ejecutar el instalador:"
  if [ "$lang" != es ] && [ -f "$HERE/i18n/$lang.json" ]; then
    line="$(grep -F "\"$msg\":" "$HERE/i18n/$lang.json" | head -n 1)"
    [ -n "$line" ] && msg="$(printf '%s\n' "$line" | sed 's/.*": "//; s/",\{0,1\} *$//')"
  fi
  if [ "$(uname -s)" = Darwin ]; then how="brew install python  /  https://www.python.org/downloads/macos/"
  else how="sudo apt install python3 python3-venv  (Debian/Ubuntu)  /  sudo dnf install python3  (Fedora)"; fi
  echo "❌ $msg $how"
  exit 1
fi

exec "$PY" -X utf8 "$HERE/installer/install.py" "$@"
