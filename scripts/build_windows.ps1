Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$scriptDir = $PSScriptRoot
$repoRoot = Split-Path -Parent $scriptDir
$entry = Join-Path $repoRoot "dataprep\desktop\main.py"
$helpMd = Join-Path $repoRoot "docs\GUI_HELP.md"
$releaseDir = Join-Path $repoRoot "releases"
$buildDir = Join-Path $repoRoot "build\windows"
$distDir = Join-Path $repoRoot "dist\windows"

if (-not (Test-Path $entry)) { throw "Entrypoint not found: $entry" }
if (-not (Test-Path $helpMd)) { throw "Help markdown not found: $helpMd" }

$venvPython = Join-Path $repoRoot ".venv\Scripts\python.exe"
$pythonExe = if (Test-Path $venvPython) { $venvPython } else { "python" }

New-Item -ItemType Directory -Path $releaseDir -Force | Out-Null
if (Test-Path $buildDir) { Remove-Item $buildDir -Recurse -Force }
if (Test-Path $distDir) { Remove-Item $distDir -Recurse -Force }
New-Item -ItemType Directory -Path $buildDir -Force | Out-Null

& $pythonExe -m pip install -r (Join-Path $repoRoot "requirements.txt") pyinstaller

& $pythonExe -m PyInstaller `
    --noconfirm `
    --clean `
    --onefile `
    --windowed `
    --distpath $distDir `
    --workpath $buildDir `
    --specpath $buildDir `
    --name DataPrep-windows-x86_64 `
    --hidden-import matplotlib.backends.backend_qtagg `
    --hidden-import matplotlib.backends.backend_agg `
    --hidden-import matplotlib.backends.backend_svg `
    --hidden-import matplotlib.backends.backend_pdf `
    --exclude-module PySide6.QtWebEngineCore `
    --exclude-module PySide6.QtWebEngineWidgets `
    --exclude-module PySide6.QtWebEngineQuick `
    --exclude-module PySide6.Qt3DCore `
    --exclude-module PySide6.QtMultimedia `
    --exclude-module PySide6.QtQml `
    --exclude-module PySide6.QtQuick `
    --exclude-module PySide6.QtPdf `
    --exclude-module PySide6.QtSql `
    --exclude-module PySide6.QtNetwork `
    --exclude-module tkinter `
    --add-data "${helpMd};docs" `
    $entry

$builtExe = Join-Path $distDir "DataPrep-windows-x86_64.exe"
$targetExe = Join-Path $releaseDir "DataPrep-windows-x86_64.exe"
if (-not (Test-Path $builtExe)) { throw "Build finished but EXE not found: $builtExe" }

Copy-Item -Path $builtExe -Destination $targetExe -Force
Write-Host ""
Write-Host "Build succeeded: $targetExe"
