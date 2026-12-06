# Builds a release: native helper, dashboard, tests, privacy scan, PyInstaller folder, smoke test,
# Inno Setup installer, portable ZIP and SHA-256 checksums. Stops at the first failure.
# Does not sign anything and does not publish anything. See docs/development/building.md.
# SPDX-License-Identifier: GPL-3.0-or-later
[CmdletBinding()]
param(
    # Python of the project virtual environment (with requirements/build.lock installed).
    [string]$Python = '.venv\Scripts\python.exe',
    [switch]$SkipNative,
    [switch]$SkipInstaller
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
Push-Location $root
try {
    function Invoke-Step([string]$Name, [scriptblock]$Body) {
        Write-Host "==> $Name" -ForegroundColor Cyan
        & $Body
        if ($LASTEXITCODE) { throw "$Name failed (exit code $LASTEXITCODE)" }
    }

    if (-not (Test-Path $Python)) { throw "Python not found at $Python. Create the venv first (see docs/development/building.md)." }
    $version = & $Python -c "import sys; sys.path.insert(0, 'src'); import ios_update_helper as m; print(m.__version__)"
    if ($LASTEXITCODE) { throw 'Cannot read the version.' }
    Write-Host "iOS Update Helper $version"

    if (-not $SkipNative) { Invoke-Step 'Native helper' { cmd /c scripts\build\build-native.cmd } }
    Invoke-Step 'Dashboard dependencies' { npm ci --no-audit --no-fund }
    Invoke-Step 'Dashboard type check' { npm run typecheck }
    Invoke-Step 'Dashboard build' { node scripts/build/build-frontend.mjs }
    $env:PYTHONPATH = "$root\src;$root"
    Invoke-Step 'Tests' { & $Python -m unittest discover -s tests -t . }
    Invoke-Step 'Privacy scan' { & $Python scripts/development/privacy_scan.py }
    Remove-Item Env:PYTHONPATH

    $dist = Join-Path $root 'dist'
    $app = Join-Path $dist 'ios-update-helper'
    Invoke-Step 'PyInstaller' {
        & $Python -m PyInstaller --noconfirm --clean --distpath $dist --workpath build/pyinstaller scripts/build/ios-update-helper.spec
    }

    # Smoke test of the frozen build, with its own data folder so nothing touches the user's state.
    $exe = Join-Path $app 'iuh.exe'
    $smokeData = Join-Path $root 'build\smoke-data'
    $env:IUH_DATA_DIR = $smokeData
    try {
        Invoke-Step 'Smoke: --version' { & $exe --version }
        Invoke-Step 'Smoke: status' { & $exe status }
        Invoke-Step 'Smoke: drivers status' { & $exe drivers status }
    } finally { Remove-Item Env:IUH_DATA_DIR }
    foreach ($rel in '_internal\ios_update_helper\windows\ps\Watch-RecoveryDevice.ps1',
                     '_internal\ios_update_helper\windows\ps\IosUpdateHelper.Drivers.psd1',
                     '_internal\ios_update_helper\web\static\index.html',
                     '_internal\ios_update_helper\web\static\app.js') {
        if (-not (Test-Path (Join-Path $app $rel))) { throw "Missing in the build: $rel" }
    }
    if (-not $SkipNative -and -not (Test-Path (Join-Path $app '_internal\ios_update_helper\bin\iuh-driverctl.exe'))) {
        throw 'Missing in the build: iuh-driverctl.exe'
    }

    $artifacts = @()
    if (-not $SkipInstaller) {
        $iscc = Get-Command iscc -ErrorAction SilentlyContinue
        $candidates = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe")
        if (-not $iscc) { $iscc = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1 } else { $iscc = $iscc.Source }
        if (-not $iscc) { throw 'Inno Setup 6 (ISCC.exe) not found. Install it or pass -SkipInstaller.' }
        Invoke-Step 'Installer' { & $iscc /Qp "/DAppVersion=$version" installer\ios-update-helper.iss }
        $artifacts += Join-Path $dist "ios-update-helper-$version-setup-x64.exe"
    }

    # Portable build: same files plus the marker that keeps data next to iuh.exe.
    $portableDir = Join-Path $root 'build\portable\ios-update-helper'
    if (Test-Path $portableDir) { Remove-Item $portableDir -Recurse -Force }
    New-Item -ItemType Directory -Force (Split-Path $portableDir) | Out-Null
    Copy-Item $app $portableDir -Recurse
    Set-Content -Path (Join-Path $portableDir 'portable.marker') -Encoding ascii -Value @(
        'This file makes iOS Update Helper keep its data in the "data" folder next to iuh.exe.',
        'Delete it to use %LOCALAPPDATA%\ios-update-helper instead.')
    Copy-Item LICENSE (Join-Path $portableDir 'LICENSE.txt')
    Copy-Item THIRD_PARTY_NOTICES.md $portableDir
    Copy-Item README.md $portableDir
    $zip = Join-Path $dist "ios-update-helper-$version-portable-x64.zip"
    if (Test-Path $zip) { Remove-Item $zip }
    Compress-Archive -Path $portableDir -DestinationPath $zip -CompressionLevel Optimal
    $artifacts += $zip

    $sums = foreach ($f in $artifacts) {
        '{0} *{1}' -f (Get-FileHash $f -Algorithm SHA256).Hash.ToLowerInvariant(), (Split-Path $f -Leaf)
    }
    Set-Content -Path (Join-Path $dist 'SHA256SUMS.txt') -Value $sums -Encoding ascii
    Write-Host "`nArtifacts:" -ForegroundColor Green
    $sums | ForEach-Object { Write-Host "  $_" }
} finally {
    Pop-Location
}
