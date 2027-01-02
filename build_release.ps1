param(
    [string]$Version = "",
    [switch]$UseSystemPython
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if ($UseSystemPython) {
    $py = (Get-Command python -ErrorAction Stop).Source
    $pyi = (Get-Command pyinstaller -ErrorAction Stop).Source
} else {
    $py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
    $pyi = Join-Path $PSScriptRoot ".venv\Scripts\pyinstaller.exe"
    if (-not (Test-Path $py)) {
        throw "Virtual environment not found at $py"
    }
}

# Resolve version from lotus_pc/version.py when not explicitly passed
if ([string]::IsNullOrWhiteSpace($Version)) {
    $Version = (& $py -c "from lotus_pc.version import __version__; print(__version__)").Trim()
}
$Version = $Version.TrimStart("v", "V")
Write-Host "Building LotusLamp X version $Version..."

# 1. Ensure icon exists
$ico = Join-Path $PSScriptRoot "assets\lotuslamp.ico"
if (-not (Test-Path $ico)) {
    Write-Host "Generating assets\lotuslamp.ico..."
    $env:QT_QPA_PLATFORM = "offscreen"
    & $py -c "from pathlib import Path; from PySide6.QtWidgets import QApplication; from lotus_pc.icons import save_app_ico; app = QApplication([]); save_app_ico(Path('assets/lotuslamp.ico'))"
    if ($LASTEXITCODE -ne 0) { throw "Failed to generate app icon" }
}

$stageDir = Join-Path $PSScriptRoot ("build\stage_" + (Get-Date -Format "yyyyMMdd_HHmmss"))
New-Item -ItemType Directory -Path $stageDir -Force | Out-Null

# 2. Build using LotusLampX.spec as single source of truth
Write-Host "Building LotusLampX.exe into $stageDir via LotusLampX.spec..."
& $pyi --noconfirm --distpath $stageDir LotusLampX.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed" }

$appDir = Join-Path $stageDir "LotusLampX"
$builtExe = Join-Path $appDir "LotusLampX.exe"

# 3. Smoke-test built executable
Write-Host "Smoke-testing $builtExe --check..."
$env:QT_QPA_PLATFORM = "offscreen"
$proc = Start-Process -FilePath $builtExe -ArgumentList "--check" -PassThru -Wait
if ($proc.ExitCode -ne 0) {
    throw "LotusLampX.exe --check failed with exit code $($proc.ExitCode)"
}

# 3b. Create Portable ZIP
New-Item -ItemType Directory -Path ".\release" -Force | Out-Null
$portableZip = Join-Path $PSScriptRoot "release\LotusLampX-Portable-$Version.zip"
if (Test-Path $portableZip) { Remove-Item $portableZip -Force }
Write-Host "Creating Portable ZIP $portableZip..."
Compress-Archive -Path (Join-Path $appDir "*") -DestinationPath $portableZip -CompressionLevel Optimal -Force
$zipMb = [math]::Round((Get-Item $portableZip).Length / 1MB, 2)
Write-Host "Portable ZIP ready: $portableZip ($zipMb MB)"

# 4. Find Inno Setup compiler (ISCC.exe)
$isccCandidates = @(
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    "C:\Program Files\Inno Setup 6\ISCC.exe",
    (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe")
)
$iscc = $null
foreach ($c in $isccCandidates) {
    if (Test-Path $c) { $iscc = $c; break }
}
if (-not $iscc) {
    $cmd = Get-Command iscc -ErrorAction SilentlyContinue
    if ($cmd) { $iscc = $cmd.Source }
}
if (-not $iscc) {
    throw "Inno Setup 6 (ISCC.exe) not found. Install via: winget install JRSoftware.InnoSetup"
}

Write-Host "Compiling installer with $iscc..."
& $iscc "/DMyAppVersion=$Version" "/DAppSourceDir=$appDir" ".\installer\LotusLampX.iss"
if ($LASTEXITCODE -ne 0) { throw "Inno Setup compilation failed" }

$setupExe = Join-Path $PSScriptRoot "release\LotusLampX-Setup-$Version.exe"
$out = Get-Item $setupExe
$mb = [math]::Round($out.Length / 1MB, 2)
Write-Host "Release installer ready: $($out.FullName) ($mb MB)"

# 5. Generate SHA256SUMS.txt for release integrity verification
$sumsPath = Join-Path $PSScriptRoot "release\SHA256SUMS.txt"
$lines = @()
foreach ($artifact in @($setupExe, $portableZip)) {
    $h = (Get-FileHash -Path $artifact -Algorithm SHA256).Hash.ToLower()
    $name = [System.IO.Path]::GetFileName($artifact)
    $lines += "$h  $name"
}
[System.IO.File]::WriteAllText($sumsPath, ($lines -join "`n") + "`n", (New-Object System.Text.UTF8Encoding($false)))
Write-Host "Checksums written to $sumsPath"
