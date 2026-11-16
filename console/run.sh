#!/usr/bin/env bash
# 웹 통제 콘솔 실행. 출력되는 주소(토큰 포함)를 Windows 브라우저에서 연다.
set -euo pipefail
cd "$(dirname -- "${BASH_SOURCE[0]}")/.."
exec python3 console/server.py "$@"
