# Run from a trusted source checkout with CPython 3.11-3.13 on PATH.
[CmdletBinding()]
param([string]$Python = 'python')
$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT') { throw 'Este instalador requer Windows.' }
$source = Split-Path -Parent $PSScriptRoot
$root = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'OpenHybridAI'
$venv = Join-Path $root 'app-venv'
$exe = Join-Path $venv 'Scripts\python.exe'
& $Python -I -c 'import sys; sys.exit(not ((3,11) <= sys.version_info[:2] <= (3,13)))'
if ($LASTEXITCODE) { throw 'Use Python 3.11, 3.12 ou 3.13.' }
if (!(Test-Path -LiteralPath $exe)) {
    & $Python -I -m venv $venv
    if ($LASTEXITCODE) { throw 'Falha ao criar ambiente Python.' }
}
& $exe -I -m pip install --disable-pip-version-check --force-reinstall --no-deps $source
if ($LASTEXITCODE) { throw 'Falha ao instalar OpenHybridAI.' }
& $exe -I -m openhybridai --version
if ($LASTEXITCODE) { throw 'Falha ao verificar o pacote.' }
$menu = [Environment]::GetFolderPath('Programs')
$shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $menu 'OpenHybridAI.lnk'))
$shortcut.TargetPath = $exe
$shortcut.Arguments = '-I -m openhybridai.windows_launcher'
$shortcut.WorkingDirectory = $root
$shortcut.Save()
Write-Host 'Instalado. Abra OpenHybridAI pelo menu Iniciar.'
