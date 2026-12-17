#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 maxlinux2000
# start-mcp-calculator.sh: arranca el MCP Calculadora en primer plano (Linux/macOS).
# Lo ejecuta KASAII (/bin/sh start-mcp-calculator.sh); también sirve a mano.
# Sin &, nohup ni setsid: el servidor es este mismo proceso (exec).
DIR="$(cd "$(dirname "$0")" && pwd)" || exit 1
cd "$DIR" || exit 1
if [ ! -x "$DIR/.venv/bin/python" ]; then
  echo "ERROR: falta $DIR/.venv; vuelve a ejecutar el instalador." >&2
  exit 1
fi
exec "$DIR/.venv/bin/python" -X utf8 "$DIR/src/server.py" "$@"
