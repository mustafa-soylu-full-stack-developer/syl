#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if command -v python3 >/dev/null 2>&1; then
    PYTHON=python3
elif command -v py >/dev/null 2>&1; then
    PYTHON=py
else
    echo "Python 3.10 veya üzeri bulunamadı." >&2
    exit 1
fi

if ! "$PYTHON" -c "import sys; raise SystemExit(sys.version_info < (3, 10))"; then
    echo "Python 3.10 veya üzeri gereklidir." >&2
    exit 1
fi

if [[ ! -d .venv ]]; then
    "$PYTHON" -m venv .venv
fi

if [[ -f .venv/bin/python ]]; then
    PYTHON=.venv/bin/python
elif [[ -f .venv/Scripts/python.exe ]]; then
    PYTHON=.venv/Scripts/python.exe
else
    echo "Sanal ortam Python'u oluşturulamadı." >&2
    exit 1
fi

echo "SYL CMS örneği hazırlanıyor..."
exec "$PYTHON" syl_motor.py ornek_cms/anasayfa.syl \
    --host 127.0.0.1 --port 8090
