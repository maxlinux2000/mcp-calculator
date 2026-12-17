@echo off
rem SPDX-License-Identifier: GPL-3.0-or-later
rem Copyright (C) 2026 maxlinux2000
rem start-mcp-calculator.bat: arranca el MCP Calculadora en primer plano (Windows).
rem Lo ejecuta KASAII (cmd /c start-mcp-calculator.bat); tambien sirve a mano.
rem Sin start, pause ni pythonw: el registro va a stdout/stderr.
cd /d "%~dp0"
if exist "%~dp0.venv\Scripts\python.exe" goto run
echo ERROR: falta la carpeta .venv. Vuelve a ejecutar el instalador. 1>&2
exit /b 1
:run
"%~dp0.venv\Scripts\python.exe" -X utf8 "%~dp0src\server.py" %*
