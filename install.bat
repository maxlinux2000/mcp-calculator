@echo off
rem install.bat: lanza install.ps1 sin tocar la directiva de ejecucion.
rem Mismas opciones: -Yes -Token -TokenValue X -Service -Status -Uninstall -DryRun -Home DIR
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" %*
set "RC=%ERRORLEVEL%"
rem Si se abrio con doble clic, esperar para que se pueda leer el resultado.
echo %CMDCMDLINE% | findstr /i /c:"%~nx0" >nul && pause
exit /b %RC%
