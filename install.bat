@echo off
rem SPDX-License-Identifier: GPL-3.0-or-later
rem Copyright (C) 2026 maxlinux2000
rem install.bat: lanza install.ps1 sin tocar la directiva de ejecucion.
rem Mismas opciones: -Yes -Token -TokenValue X -Service -Status -Uninstall -DryRun -Target DIR
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" %*
set "RC=%ERRORLEVEL%"
rem Pausa solo con doble clic: sin argumentos, fuera de KASAII y abierto por el Explorador.
if not "%~1"=="" goto fin
if defined KASAII goto fin
echo %CMDCMDLINE% | findstr /i /c:"%~nx0" >nul && pause
:fin
exit /b %RC%
