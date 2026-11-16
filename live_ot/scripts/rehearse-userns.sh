#!/usr/bin/env bash
# sudo 없는 리허설: 사용자·네트워크 네임스페이스에서 OT 구조(실제 단말 24개, 방화벽 7대, 우주 구간) 경로를 돌린다.
# 컨테이너 대신 네임스페이스 프로세스, 업무 서비스 대신 파이썬 HTTP/TCP 수신기, OT 장비는 같은 ot_sim.py를 쓴다.
# NOS3는 띄우지 않는다(NOS3 경계 노드 3개는 자리만 두고, NOS3 흐름은 건너뛴다).
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/env.sh"
exec unshare --user --map-root-user --net bash "$LIVE_ROOT/scripts/rehearse-inner.sh"
