# Run from a trusted source checkout with CPython 3.11-3.13 on PATH.
[CmdletBinding()]
param([string]$Python)
$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT') { throw 'Este instalador requer Windows.' }
$source = Split-Path -Parent $PSScriptRoot
$root = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'OpenHybridAI'
$venv = Join-Path $root 'app-venv'
$exe = Join-Path $venv 'Scripts\python.exe'
function Test-CompatiblePython([string]$Candidate) {
    if (!$Candidate) { return $false }
    try {
        & $Candidate -I -c 'import sys, venv; sys.exit(not ((3,11) <= sys.version_info[:2] <= (3,13)))' 2>$null
        return ($LASTEXITCODE -eq 0)
    } catch { return $false }
}

function Find-CompatiblePython {
    $default = Get-Command python -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($default -and $default.Source -notlike '*\Microsoft\WindowsApps\python.exe' -and
        (Test-CompatiblePython $default.Source)) { return $default.Source }

    # Enumerate installed runtimes only. Never request installation from the launcher.
    $launcher = Get-Command py -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($launcher) {
        $entries = @()
        try { $entries = & ($launcher.Source) "-0p" 2>$null } catch { $entries = @() }
        foreach ($entry in $entries) {
            if ($entry -match '([A-Za-z]:\\.+\\python\.exe)\s*$') {
                $path = $Matches[1]
                if (Test-CompatiblePython $path) { return $path }
            }
        }
    }
    foreach ($other in @(Get-Command python -CommandType Application -All -ErrorAction SilentlyContinue | Select-Object -Skip 1)) {
        if ($other.Source -notlike '*\Microsoft\WindowsApps\python.exe' -and
            (Test-CompatiblePython $other.Source)) { return $other.Source }
    }
    foreach ($version in '313', '312', '311') {
        foreach ($folder in "$env:LOCALAPPDATA\Programs\Python", $env:ProgramFiles) {
            $path = "$folder\Python$version\python.exe"
            if ((Test-Path -LiteralPath $path) -and (Test-CompatiblePython $path)) { return $path }
        }
    }
}

if ($Python) {
    if (!(Test-CompatiblePython $Python)) { throw 'Confira o caminho em -Python. Use Python 3.11, 3.12 ou 3.13 com venv.' }
} else {
    $Python = Find-CompatiblePython
    if (!$Python) { throw 'Python 3.11, 3.12 ou 3.13 com venv nao encontrado. Confira py -0p ou informe -Python com o caminho do python.exe.' }
}
Write-Host "Python selecionado: $Python"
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
