$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (Get-Command py -ErrorAction SilentlyContinue) {
    $Python = "py"
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    $Python = "python"
} else {
    throw "Python 3.10 veya üzeri bulunamadı."
}

& $Python -c "import sys; raise SystemExit(sys.version_info < (3, 10))"
if ($LASTEXITCODE -ne 0) {
    throw "Python 3.10 veya üzeri gereklidir."
}

if (-not (Test-Path ".venv")) {
    & $Python -m venv .venv
}

$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    throw "Sanal ortam Python'u oluşturulamadı."
}

Write-Host "SYL CMS örneği hazırlanıyor..."
& $VenvPython "syl_motor.py" "ornek_cms\anasayfa.syl" `
    --host 127.0.0.1 --port 8090
