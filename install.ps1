# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 maxlinux2000
<#
 install.ps1 — MCP Calculadora · Windows

 Busca un Python 3.10 o superior (primero KASAII_PYTHON) y le pasa todo a installer\install.py.

 Uso (install.bat hace lo mismo y sirve con doble clic):
   install.bat                        instala o actualiza (pregunta antes)
   install.bat -Yes                   sin preguntas
   powershell -ExecutionPolicy Bypass -File install.ps1 -Target DIR -NoService   (tienda de KASAII)
   install.bat -Token                 activa auth bearer (genera un token)
   install.bat -TokenValue XYZ        activa auth bearer con ese token
   install.bat -Service               además, arranque al iniciar sesión (uso sin KASAII)
   install.bat -Status                estado
   install.bat -Uninstall             para y borra la carpeta y su arranque automático
   install.bat -DryRun                solo muestra qué haría
 Otras: -IaDir DIR, -Python RUTA, -Lang es|en|fr|it, -NoService (no hace nada).
 Entorno: KASAII_PYTHON, IA_DIR, KASAII=1, KASAII_TARGET, KASAII_LANG.
 El parámetro se llama -Target: $Home es una variable reservada de PowerShell.
#>
[CmdletBinding()]
param(
    [string]$Target,
    [string]$IaDir,
    [string]$Python,
    [switch]$Yes,
    [switch]$Token,
    [string]$TokenValue,
    [switch]$Service,
    [switch]$NoService,
    [switch]$Status,
    [switch]$Uninstall,
    [switch]$Purge,
    [switch]$DryRun,
    [string]$Lang
)

$ErrorActionPreference = 'Stop'
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch { }
$env:PYTHONUTF8 = '1'
$Here = $PSScriptRoot

# Ejecuta un programa sin que su stderr se convierta en excepción (PowerShell 5.1).
function Invoke-Quiet([string]$Exe, [string[]]$Arguments) {
    $old = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $out = & $Exe @Arguments 2>$null
        return @{ Code = $LASTEXITCODE; Out = ((@($out) -join "`n").Trim()) }
    } catch {
        return @{ Code = 9999; Out = '' }
    } finally {
        $ErrorActionPreference = $old
    }
}

function Find-Python {
    $probe = 'import sys, venv; print(sys.executable); sys.exit(0 if sys.version_info >= (3, 10) else 1)'
    $candidates = @()
    # 1) -Python  2) KASAII_PYTHON  3) lanzador py  4) python / python3 del PATH
    if ($Python) { $candidates += , @($Python) }
    if ($env:KASAII_PYTHON) { $candidates += , @($env:KASAII_PYTHON) }
    foreach ($v in @('-3.13', '-3.12', '-3.11', '-3.10', '-3')) { $candidates += , @('py', $v) }
    $candidates += , @('python')
    $candidates += , @('python3')
    foreach ($c in $candidates) {
        $exe = $c[0]
        if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
        $pre = @()
        if ($c.Count -gt 1) { $pre = @($c[1..($c.Count - 1)]) }
        $r = Invoke-Quiet $exe ($pre + @('-c', $probe))
        if ($r.Code -eq 0 -and $r.Out) {
            $path = @($r.Out -split "`n")[-1].Trim()
            if (Test-Path -LiteralPath $path) { return $path }
        }
    }
    return $null
}

$py = Find-Python
if (-not $py) {
    # Idioma: -Lang > KASAII_LANG > inglés. El texto está en i18n\<idioma>.json (clave en español).
    $l = $Lang
    if (-not $l) { $l = $env:KASAII_LANG }
    if ($l) { $l = $l.Substring(0, [Math]::Min(2, $l.Length)).ToLower() }
    if (@('es', 'fr', 'it') -notcontains $l) { $l = 'en' }
    $msg = 'Hace falta Python 3.10 o superior. Instálalo y vuelve a ejecutar el instalador:'
    if ($l -ne 'es') {
        try {
            $table = Get-Content -LiteralPath (Join-Path (Join-Path $Here 'i18n') "$l.json") -Raw -Encoding UTF8 | ConvertFrom-Json
            $prop = $table.PSObject.Properties[$msg]
            if ($prop -and $prop.Value) { $msg = $prop.Value }
        } catch { }
    }
    Write-Host "ERROR: $msg https://www.python.org/downloads/windows/  (Add python.exe to PATH)  /  Microsoft Store"
    exit 1
}

$argv = @('-X', 'utf8', (Join-Path (Join-Path $Here 'installer') 'install.py'))
if ($Target)     { $argv += @('--home', $Target) }
if ($IaDir)      { $argv += @('--ia-dir', $IaDir) }
if ($Yes)        { $argv += '-y' }
if ($TokenValue) { $argv += @('--token', $TokenValue) } elseif ($Token) { $argv += '--token' }
if ($Service)    { $argv += '--service' }
if ($NoService)  { $argv += '--no-service' }
if ($Status)     { $argv += '--status' }
if ($Uninstall -or $Purge) { $argv += '--uninstall' }
if ($DryRun)     { $argv += '--dry-run' }
if ($Lang)       { $argv += @('--lang', $Lang) }

$ErrorActionPreference = 'Continue'      # la salida de error de Python no debe cortar el script
& $py @argv
exit $LASTEXITCODE
