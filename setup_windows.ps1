# Spasht - one-command setup for Windows.  Right-click -> Run with PowerShell, or:
#   powershell -ExecutionPolicy Bypass -File setup_windows.ps1 [-Models]
param([switch]$Models)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
Write-Host "== Spasht setup ==" -ForegroundColor Cyan

# 1. Python virtual environment
if (Get-Command py -ErrorAction SilentlyContinue) { $py = "py -3" } else { $py = "python" }
if (-not (Test-Path ".venv")) { Invoke-Expression "$py -m venv .venv" }
& .\.venv\Scripts\python.exe -m pip install --upgrade pip -q
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt -q
Write-Host "[ok] Python packages" -ForegroundColor Green

# 2. Tesseract OCR (for photos). PDFs and pasted text work without it.
$tess = @("C:\Program Files\Tesseract-OCR\tesseract.exe", "$env:LOCALAPPDATA\Programs\Tesseract-OCR\tesseract.exe") |
        Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $tess) {
  Write-Host "Installing Tesseract OCR with winget..." -ForegroundColor Yellow
  try { winget install -e --id UB-Mannheim.TesseractOCR --accept-source-agreements --accept-package-agreements --silent }
  catch { Write-Host "winget failed - install Tesseract from https://github.com/UB-Mannheim/tesseract/wiki" -ForegroundColor Red }
}
# 3. Language data (English, Hindi, Kannada) into the project, no admin rights needed
New-Item -ItemType Directory -Force -Path "assets\tessdata" | Out-Null
foreach ($l in @("eng", "hin", "kan", "osd")) {
  $f = "assets\tessdata\$l.traineddata"
  if (-not (Test-Path $f)) {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -UseBasicParsing "https://github.com/tesseract-ocr/tessdata_fast/raw/main/$l.traineddata" -OutFile $f
  }
}
Write-Host "[ok] OCR language data: eng hin kan" -ForegroundColor Green
$tess = @("C:\Program Files\Tesseract-OCR\tesseract.exe", "$env:LOCALAPPDATA\Programs\Tesseract-OCR\tesseract.exe") |
        Where-Object { Test-Path $_ } | Select-Object -First 1
if ($tess) { Write-Host "[ok] Tesseract found: photos read in English, Hindi and Kannada" -ForegroundColor Green }
else { Write-Host "[info] Tesseract not installed: photos will use the built-in RapidOCR fallback (English text only)." -ForegroundColor Yellow
       Write-Host "       For Kannada/Hindi labels, install from https://github.com/UB-Mannheim/tesseract/wiki" -ForegroundColor Yellow }

# 4. Optional model plug-ins
if ($Models) {
  & .\.venv\Scripts\python.exe -m pip install -r requirements-models.txt -q
  & .\.venv\Scripts\python.exe scripts\download_models.py
  Write-Host "[ok] Optional models downloaded (enable in run_windows.bat)" -ForegroundColor Green
}

# 5. Prove it works
& .\.venv\Scripts\python.exe -m pytest -q tests
Write-Host "`nDone. Start the app with: run_windows.bat" -ForegroundColor Cyan
