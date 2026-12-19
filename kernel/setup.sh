#!/bin/bash
# 在 TencentOS Server 4 (TK4) 上安装编译内核及同版本 bpftool 所需的依赖包。
# 用法: sudo ./setup.sh

set -euo pipefail

if [[ ${EUID:-$(id -u)} -ne 0 ]]; then
	exec sudo "$0" "$@"
fi

if ! command -v dnf >/dev/null 2>&1; then
	echo "setup.sh 仅适用于 TencentOS Server 4 (dnf)" >&2
	exit 1
fi

dnf install -y \
	bc \
	binutils \
	bison \
	bzip2 \
	ca-certificates \
	clang \
	cpio \
	diffutils \
	dwarves \
	elfutils-devel \
	elfutils-libelf-devel \
	flex \
	gawk \
	gcc \
	gcc-c++ \
	gzip \
	kmod \
	libcap-devel \
	llvm \
	make \
	ncurses-devel \
	openssl \
	openssl-devel \
	patch \
	perl \
	pkgconf-pkg-config \
	python3 \
	rsync \
	tar \
	wget \
	xz \
	zlib-devel \
	zstd

echo "TK4 内核编译环境已就绪。"
echo "  ./compile.sh linux-7.3.8"
