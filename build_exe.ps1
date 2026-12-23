param(
    [string]$Python = ""
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

if (-not $Python) {
    $LocalPy = Join-Path $Root ".venv\Scripts\python.exe"
    if (Test-Path $LocalPy) {
        $Python = $LocalPy
    } else {
        $Python = "python"
    }
}

Write-Host "Using Python: $Python" -ForegroundColor Cyan
Write-Host "Checking PyInstaller..." -ForegroundColor Cyan
& $Python -m PyInstaller --version
if ($LASTEXITCODE -ne 0) {
    Write-Host "Installing pyinstaller & pywebview..." -ForegroundColor Yellow
    & $Python -m pip install pyinstaller pywebview
}

Write-Host "Building dist\BurVisionOCRStudio\BurVisionOCRStudio.exe..." -ForegroundColor Cyan
& $Python -m PyInstaller --noconfirm --clean burvision_ocr_studio.spec
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller build failed."
}

Write-Host ""
Write-Host "Build complete!" -ForegroundColor Green
Write-Host "Output: $Root\dist\BurVisionOCRStudio\BurVisionOCRStudio.exe" -ForegroundColor Green
