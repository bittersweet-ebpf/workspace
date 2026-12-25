#!/usr/bin/env bash
# Install client benchmark dependencies with dnf over SSH.
# Usage: ./scripts/client.sh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
CONFIG="${ROOT}/config.yaml"

die() {
  printf 'client: %s\n' "$*" >&2
  exit 1
}

[[ -f "${CONFIG}" ]] || die "missing ${CONFIG}"

read_config() {
  python3 - "${CONFIG}" "$1" <<'PY'
import sys, yaml
cfg = yaml.safe_load(open(sys.argv[1])) or {}
val = cfg.get(sys.argv[2])
if val is None or str(val).strip() == "":
    sys.exit(1)
print(val)
PY
}

CLIENT_IP="$(read_config client_ip)" || die "config.yaml missing client_ip"
CLIENT_PORT="$(read_config client_port)" || die "config.yaml missing client_port"
CLIENT_USER="${CLIENT_USER:-$(id -un)}"

echo "[client] Installing client packages on ${CLIENT_USER}@${CLIENT_IP}:${CLIENT_PORT} ..."
ssh -p "${CLIENT_PORT}" \
  -o StrictHostKeyChecking=accept-new \
  -o ConnectTimeout=8 \
  "${CLIENT_USER}@${CLIENT_IP}" \
  "sudo bash -s" <<'EOF'
set -euo pipefail
DNF=(dnf --disablerepo='nvidia*' --disablerepo='libnvidia*')

# Official memtier RPMs do not match TencentOS ABIs:
# el8 wants libevent.so.6, el9 wants OPENSSL_3.2. Build from source after dnf deps.
"${DNF[@]}" install -y \
  gcc gcc-c++ make python3 curl git \
  autoconf automake libtool pkgconf-pkg-config \
  libevent-devel openssl-devel zlib-devel \
  redis

if ! command -v memtier_benchmark >/dev/null 2>&1; then
  src=/tmp/memtier_benchmark
  rm -rf "${src}"
  git clone --depth 1 https://github.com/redis/memtier_benchmark.git "${src}"
  cd "${src}"
  autoreconf -ivf
  ./configure --prefix=/usr/local
  make -j"$(nproc)"
  make install
fi
EOF

echo "[client] Verifying client tools ..."
ssh -p "${CLIENT_PORT}" \
  -o StrictHostKeyChecking=accept-new \
  -o ConnectTimeout=8 \
  "${CLIENT_USER}@${CLIENT_IP}" \
  'for cmd in gcc python3 redis-cli memtier_benchmark; do printf "  %-18s : %s\n" "$cmd" "$(command -v "$cmd" || echo MISSING)"; done'

echo "[client] Done."
