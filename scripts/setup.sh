#!/usr/bin/env bash
# Install server build/runtime dependencies with dnf only.
# Usage: sudo ./scripts/setup.sh
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  exec sudo "$0" "$@"
fi

if ! command -v dnf >/dev/null 2>&1; then
  echo "[setup] dnf is required" >&2
  exit 1
fi

DNF=(dnf --disablerepo='nvidia*' --disablerepo='libnvidia*')

pkgs=(
  gcc
  make
  clang
  llvm
  automake
  autoconf
  perl
  pkgconf-pkg-config
  libevent-devel
  elfutils-libelf-devel
  zlib-devel
  libbpf-devel
  iproute
  iproute-tc
  ethtool
  bpftool
  python3
  python3-pyyaml
  util-linux
  redis
)

echo "[setup] Installing server packages via dnf ..."
"${DNF[@]}" install -y "${pkgs[@]}"

if ! mountpoint -q /sys/fs/bpf 2>/dev/null; then
  mkdir -p /sys/fs/bpf
  mount -t bpf bpffs /sys/fs/bpf || true
fi

echo "[setup] Verifying installed tools:"
for cmd in gcc clang make automake autoconf pkg-config python3 tc ethtool bpftool redis-server redis-cli; do
  printf "  %-12s : %s\n" "${cmd}" "$(command -v "${cmd}" || echo MISSING)"
done
pkg-config --modversion libbpf libevent libelf 2>/dev/null | sed 's/^/  pkg          : /' || true
echo "[setup] Done."
