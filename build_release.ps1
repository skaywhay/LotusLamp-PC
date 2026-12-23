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

# 2. Collect VC++ runtime DLLs so clean Windows PCs without VC++ Redistributable launch cleanly
$vcArgs = @()
foreach ($dll in @("msvcp140.dll", "msvcp140_1.dll", "concrt140.dll")) {
    $src = "C:\Windows\System32\$dll"
    if (Test-Path $src) {
        $vcArgs += "--add-binary"
        $vcArgs += "$src;."
    }
}

$stageDir = Join-Path $PSScriptRoot ("build\stage_" + (Get-Date -Format "yyyyMMdd_HHmmss"))
New-Item -ItemType Directory -Path $stageDir -Force | Out-Null

Write-Host "Building LotusLampX.exe into $stageDir..."
& $pyi --noconfirm --onedir --windowed `
    --distpath $stageDir `
    --name LotusLampX `
    --icon assets\lotuslamp.ico `
    --collect-submodules bleak.backends.winrt `
    --collect-submodules pynput.keyboard `
    --collect-all proctap `
    @vcArgs `
    --exclude-module PySide6.QtWebEngineCore `
    --exclude-module PySide6.QtWebEngineWidgets `
    --exclude-module PySide6.QtWebEngineQuick `
    --exclude-module PySide6.QtPdf `
    --exclude-module PySide6.QtPdfWidgets `
    --exclude-module PySide6.Qt3DCore `
    --exclude-module PySide6.Qt3DRender `
    --exclude-module PySide6.QtMultimedia `
    --exclude-module PySide6.QtCharts `
    --exclude-module PySide6.QtQml `
    --exclude-module PySide6.QtQuick `
    --exclude-module PySide6.QtSql `
    --exclude-module PySide6.QtSvg `
    --exclude-module PySide6.QtTest `
    main.py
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

# 3b. Create Portable ZIP (no installer / no %TEMP% extraction issues)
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

$out = Get-ChildItem ".\release\LotusLampX-Setup-$Version.exe" | Select-Object -First 1
$mb = [math]::Round($out.Length / 1MB, 2)
Write-Host "Release installer ready: $($out.FullName) ($mb MB)"
