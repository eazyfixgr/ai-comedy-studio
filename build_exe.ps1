$ErrorActionPreference = 'Stop'

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Name = 'AIComedyStudio'
$Version = (Get-Content -LiteralPath (Join-Path $Root 'build_version.json') -Raw | ConvertFrom-Json).version
$Python = Join-Path $Root '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $Python)) { $Python = 'python' }

Write-Host "Installing/updating PyInstaller with $Python..." -ForegroundColor Cyan
& $Python -m pip install --upgrade pyinstaller

$pyArgs = @(
    '-m', 'PyInstaller', '--noconfirm', '--clean', '--onefile', '--windowed',
    '--name', $Name,
    '--exclude-module', 'PySide6.QtWebEngineCore',
    '--exclude-module', 'PySide6.QtWebEngineWidgets',
    '--exclude-module', 'PySide6.QtWebEngineQuick',
    '--exclude-module', 'PySide6.QtWebChannel',
    '--exclude-module', 'PySide6.QtQml',
    '--exclude-module', 'PySide6.QtQuick',
    '--exclude-module', 'PySide6.QtQuick3D',
    '--exclude-module', 'PySide6.Qt3DCore',
    '--exclude-module', 'PySide6.Qt3DRender',
    '--exclude-module', 'PySide6.Qt3DAnimation',
    '--exclude-module', 'PySide6.Qt3DInput',
    '--exclude-module', 'PySide6.Qt3DLogic',
    '--exclude-module', 'PySide6.Qt3DExtras',
    '--exclude-module', 'PySide6.QtCharts',
    '--exclude-module', 'PySide6.QtDataVisualization',
    '--exclude-module', 'PySide6.QtMultimedia',
    '--exclude-module', 'PySide6.QtMultimediaWidgets',
    '--exclude-module', 'PySide6.QtPdf',
    '--exclude-module', 'PySide6.QtPdfWidgets',
    '--exclude-module', 'PySide6.QtSql',
    '--exclude-module', 'PySide6.QtTest',
    (Join-Path $Root 'exe_entry.py')
)

Write-Host 'Building single EXE...' -ForegroundColor Cyan
& $Python @pyArgs

$Exe = Join-Path $Root "dist\$Name.exe"
if (-not (Test-Path -LiteralPath $Exe)) { throw "Build finished but dist\$Name.exe was not found." }

$Release = Join-Path $Root 'release'
New-Item -ItemType Directory -Force -Path $Release | Out-Null
$Target = Join-Path $Release "$Name-$Version-windows.exe"
Copy-Item -LiteralPath $Exe -Destination $Target -Force
Write-Host "Built $Target" -ForegroundColor Green
