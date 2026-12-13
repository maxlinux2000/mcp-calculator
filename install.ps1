<#
 install.ps1 — MCP Calculadora · Windows

 Busca un Python 3.10 o superior y le pasa todo a installer\install.py.

 Uso (install.bat hace lo mismo y sirve con doble clic):
   install.bat                        instala o actualiza (pregunta antes)
   install.bat -Yes                   sin preguntas
   powershell -ExecutionPolicy Bypass -File install.ps1 -Home DIR -NoService -Yes   (tienda de KASAII)
   install.bat -Token                 activa auth bearer (genera un token)
   install.bat -TokenValue XYZ        activa auth bearer con ese token
   install.bat -Service               además, arranque al iniciar sesión (uso sin KASAII)
   install.bat -Status                estado
   install.bat -Uninstall             para y borra la carpeta y su arranque automático
   install.bat -DryRun                solo muestra qué haría
 Otras: -IaDir DIR, -Python RUTA, -Lang es|en|fr|it, -NoService (no hace nada).
 Entorno: IA_DIR, KASAII=1, KASAII_TARGET, KASAII_LANG.
#>
[CmdletBinding()]
param(
    # -Home como en el contrato; la variable no puede llamarse $Home (es la automática de PowerShell).
    [Alias('Home')][string]$Target,
    [string]$IaDir,
    [string]$Python,
    [Alias('y')][switch]$Yes,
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
    if ($Python) { $candidates += , @($Python) }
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
    $l = $Lang
    if (-not $l) { $l = $env:KASAII_LANG }
    if (-not $l) { try { $l = (Get-UICulture).TwoLetterISOLanguageName } catch { $l = 'en' } }
    $how = 'https://www.python.org/downloads/windows/  (Add python.exe to PATH)  /  Microsoft Store'
    switch -Wildcard ($l) {
        'es*'   { $msg = 'Hace falta Python 3.10 o superior. Instálalo y vuelve a ejecutar el instalador:' }
        'fr*'   { $msg = "Python 3.10 ou plus récent est nécessaire. Installez-le puis relancez l'installateur :" }
        'it*'   { $msg = "Serve Python 3.10 o superiore. Installalo e riesegui l'installatore:" }
        default { $msg = 'Python 3.10 or newer is required. Install it and run the installer again:' }
    }
    Write-Host "ERROR: $msg $how"
    exit 1
}

$argv = @('-X', 'utf8', (Join-Path $Here 'installer\install.py'))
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
