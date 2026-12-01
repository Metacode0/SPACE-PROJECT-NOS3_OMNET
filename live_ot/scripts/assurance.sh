#!/usr/bin/env bash
# Role-local workers exchange all package, report and receipt bytes through the configured network.
set -euo pipefail
base_dir="$(cd -- "$(dirname -- "$0")/.." && pwd)"
cert_root="${ASSURANCE_PKI:-$base_dir/runtime/assurance-pki}"
roles=(dev-api dev-objects test-gw test-api test-objects rel-gw ops-api ops-objects)
image="${ASSURANCE_IMAGE:-space-assurance:local}"
prefix="${ASSURANCE_CONTAINER_PREFIX:-}"

prepare() {
    docker build --build-arg "BASE=${LIVE_IMAGE:-postgres@sha256:aa6cb33cf4c19c765cefcf48d96176258800870a9a1e930ad126200f9d825139}" \
        -t "$image" "$base_dir/services/assurance" >/dev/null
    if [[ -s "$cert_root/ops-objects/node.key" ]]; then return; fi
    mkdir -p "$(dirname "$cert_root")"
    local tmp role
    tmp="$(mktemp -d "${cert_root}.XXXXXX")"
    (
        umask 077
        openssl req -x509 -newkey rsa:2048 -nodes -days 365 -config <(printf '[req]\ndistinguished_name=dn\n[dn]\n') -addext "subjectKeyIdentifier=hash" -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign" -subj /CN=SPACE-research-CA \
            -keyout "$tmp/ca.key" -out "$tmp/ca.crt" >/dev/null 2>&1
        for role in "${roles[@]}"; do
            mkdir "$tmp/$role"
            openssl req -new -newkey rsa:2048 -nodes -subj "/CN=$role" \
                -keyout "$tmp/$role/node.key" -out "$tmp/$role.csr" >/dev/null 2>&1
            openssl x509 -req -in "$tmp/$role.csr" -CA "$tmp/ca.crt" -CAkey "$tmp/ca.key" \
                -CAcreateserial -days 365 -extfile <(printf 'authorityKeyIdentifier=keyid,issuer\nsubjectKeyIdentifier=hash\nbasicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature,keyEncipherment\nsubjectAltName=DNS:%s\nextendedKeyUsage=serverAuth,clientAuth\n' "$role") \
                -out "$tmp/$role/node.crt" >/dev/null 2>&1
            cp "$tmp/ca.crt" "$tmp/$role/"
        done
    )
    # Atomic publication: concurrent starts can reuse the complete winner's credentials.
    if ! mv -T "$tmp" "$cert_root"; then
        [[ -s "$cert_root/ops-objects/node.key" ]] || return 1
        rm -r -- "$tmp"
    fi
}

worker() {
    local site="$1"; shift
    docker exec -i "${prefix}$site" python3 /assurance/workflow.py "$@"
}

case "${1:-help}" in
star-tracker)
    [[ $# == 2 ]] || { echo 'star-tracker RUN_DIR' >&2; exit 2; }
    exec python3 "$base_dir/scenarios/star_tracker/handoff.py" "$2" ;;
prepare) prepare ;;
init)
    for site in dev test ops; do
        docker exec -i "${prefix}$site-db" psql -Xq -v ON_ERROR_STOP=1 -U postgres \
            < "$base_dir/services/db/$site-db.sql"
    done ;;
id) python3 -c 'import uuid; print("WF-"+uuid.uuid4().hex)' ;;
test)
    [[ $# == 3 || $# == 4 ]] || { echo 'test WORKFLOW profile.json [acceptance-plan.json]' >&2; exit 2; }
    worker dev-api submit "$2" < "$3"
    worker test-gw import "$2"
    worker test-api test "$2" < "${4:-/dev/null}"
    worker test-gw notify "$2"
    worker dev-api result "$2" ;;
release)
    [[ $# == 3 ]] || { echo 'release WORKFLOW reviewer' >&2; exit 2; }
    worker dev-api approve "$2" "$3"
    worker rel-gw relay "$2"
    worker ops-api accept "$2"
    worker rel-gw receipt "$2"
    worker dev-api finish "$2" ;;
observe-cosmos)
    [[ $# == 5 ]] || { echo 'observe-cosmos WORKFLOW RUN_DIR LOG_RELATIVE_PATH marker.json' >&2; exit 2; }
    python3 "$base_dir/tools/cosmos_observation.py" "$3" "$4" "$5" | worker ops-api observe "$2" ;;
observe-run)
    [[ $# == 4 ]] || { echo 'observe-run WORKFLOW RUN_DIR sample-spec.json' >&2; exit 2; }
    python3 "$base_dir/tools/observation_input.py" "$3" "$4" | worker ops-api observe "$2" ;;
observe)
    [[ $# == 3 ]] || { echo 'observe WORKFLOW observation.json' >&2; exit 2; }
    worker ops-api observe "$2" < "$3" ;;
*) echo 'assurance.sh star-tracker RUN_DIR | prepare | init | id | test WORKFLOW profile.json | release WORKFLOW reviewer | observe WORKFLOW observation.json | observe-run WORKFLOW RUN_DIR spec.json | observe-cosmos WORKFLOW RUN_DIR log marker.json'; exit 2 ;;
esac
