#!/usr/bin/env bash
# 웹 통제 콘솔 실행. 출력되는 주소(토큰 포함)를 Windows 브라우저에서 연다.
set -euo pipefail
cd "$(dirname -- "${BASH_SOURCE[0]}")/.."
PYTHON_BIN="${SPACE_CONSOLE_PYTHON:-python3}"
"$PYTHON_BIN" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)' || {
    echo "웹 콘솔은 Python 3.8 이상이 필요합니다: $PYTHON_BIN" >&2
    exit 2
}
exec "$PYTHON_BIN" console/server.py "$@"
