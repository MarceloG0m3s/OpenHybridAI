# Simulate an unsupported default and a compatible installation known only to py.
$ErrorActionPreference = 'Stop'
$real = (Get-Command python.exe).Source
$shim = New-Item -ItemType Directory -Path (Join-Path $env:RUNNER_TEMP 'Python selection')
$oldPath = $env:PATH
try {
    Set-Content "$shim\python.cmd" '@exit /b 1' -Encoding ascii
    Set-Content "$shim\py.cmd" @(
        '@if not "%1"=="-0p" exit /b 1'
        "@echo  -V:3.12 *        $real"
    ) -Encoding ascii
    $env:PATH = "$shim;$env:SystemRoot\System32;$env:SystemRoot"
    & "$PSScriptRoot\install-windows.ps1"
    $installed = "$env:LOCALAPPDATA\OpenHybridAI\app-venv\Scripts\python.exe"
    & $installed -I -c 'import sys; assert sys.version_info[:2] == (3,12)'
    if ($LASTEXITCODE) { throw 'Unexpected installed interpreter' }
} finally {
    $env:PATH = $oldPath
}
