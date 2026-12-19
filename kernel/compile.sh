#!/bin/bash
# 在 TencentOS Server 4 (TK4) 上编译内核及匹配的 bpftool。
# 用法:
#   ./compile.sh <内核源码目录>            # 基于本机 /boot/config-$(uname -r) 编译
#   ./compile.sh <内核源码目录> <.config>  # 用指定 .config 编译该源码目录
# 配置调整：
#   1. 清空 pem 路径并关闭模块签名、kexec 签名和 SECURITY_LOCKDOWN_LSM
#   2. 打开 DEBUG_INFO_DWARF_TOOLCHAIN_DEFAULT、DEBUG_INFO_BTF、DEBUG_INFO_BTF_MODULES（需 pahole >= 1.25）

set -euo pipefail

if [[ $# -lt 1 || $# -gt 2 ]]; then
	echo "用法: $0 <内核源码目录> [<.config>]" >&2
	exit 1
fi

check_pahole() {
	local ver major minor
	if ! command -v pahole >/dev/null 2>&1; then
		echo "未找到 pahole，请先运行 sudo ./setup.sh（或 sudo dnf install -y dwarves）" >&2
		exit 1
	fi
	ver=$(pahole --version)
	major=$(echo "$ver" | sed 's/^v//; s/\..*//')
	minor=$(echo "$ver" | sed 's/^v[0-9]*\.//; s/[^0-9].*//')
	if ! [[ $major -gt 1 || ( $major -eq 1 && $minor -ge 25 ) ]]; then
		echo "pahole 版本过旧：$ver（需要 >= v1.25）" >&2
		exit 1
	fi
	echo "pahole $ver ($(command -v pahole))"
}

# 清空 pem 路径，并关掉模块签名和 kexec 内核签名。
# 字符串项必须写成 ""。写成 not set 的话，olddefconfig 会填回默认的 pem 路径。
strip_signing() {
	local opt
	for opt in SYSTEM_TRUSTED_KEYS SYSTEM_REVOCATION_KEYS MODULE_SIG_KEY; do
		./scripts/config --set-str "$opt" ""
	done
	while IFS= read -r opt; do
		./scripts/config --set-str "$opt" ""
	done < <(sed -n 's/^CONFIG_\([A-Za-z0-9_]*\)="[^"]*\.pem".*/\1/p' .config)
	# lockdown 在打开模块时会 select MODULE_SIG，必须先关掉它。
	for opt in \
		SECURITY_LOCKDOWN_LSM \
		SECURITY_LOCKDOWN_LSM_EARLY \
		LOCK_DOWN_IN_SECURE_BOOT \
		MODULE_SIG \
		MODULE_SIG_ALL \
		MODULE_SIG_FORCE \
		IMA_APPRAISE_MODSIG \
		KEXEC_SIG \
		KEXEC_SIG_FORCE
	do
		./scripts/config --disable "$opt"
	done
}

# BTF 从 DWARF 生成。DEBUG_INFO_NONE 和 DEBUG_INFO_BTF 互斥。
enable_btf() {
	./scripts/config --enable DEBUG_KERNEL
	./scripts/config --disable DEBUG_INFO_NONE
	./scripts/config --enable DEBUG_INFO_DWARF_TOOLCHAIN_DEFAULT
	./scripts/config --disable DEBUG_INFO_REDUCED
	./scripts/config --disable DEBUG_INFO_SPLIT
	./scripts/config --enable DEBUG_INFO_BTF
	./scripts/config --enable DEBUG_INFO_BTF_MODULES
}

use_running_config() {
	local cfg="/boot/config-$(uname -r)"
	if [[ -f $cfg ]]; then
		echo "使用本机运行内核配置：$cfg"
		cp -f "$cfg" .config
		config_desc=$(basename "$cfg")
		return 0
	fi
	if [[ -f /proc/config.gz ]]; then
		echo "使用 /proc/config.gz"
		gzip -dc /proc/config.gz > .config
		config_desc=/proc/config.gz
		return 0
	fi
	echo "未找到 $cfg 或 /proc/config.gz，改用 defconfig"
	make defconfig
	config_desc=defconfig
}

src_arg=$1
if [[ ! -d $src_arg ]]; then
	echo "第一个参数必须是内核源码目录：$src_arg" >&2
	exit 1
fi
src=$(cd "$src_arg" && pwd)
if [[ ! -f $src/Makefile || ! -f $src/scripts/config ]]; then
	echo "$src_arg 不是有效的内核源码目录" >&2
	exit 1
fi

config_desc=""
if [[ $# -eq 2 ]]; then
	if [[ ! -f $2 ]]; then
		echo "找不到配置文件：$2" >&2
		exit 1
	fi
	cfg=$(cd "$(dirname "$2")" && pwd)/$(basename "$2")
	cd "$src"
	if [[ $cfg != "$src/.config" ]]; then
		cp -f "$cfg" .config
	fi
	config_desc=$(basename "$cfg")
else
	cd "$src"
	use_running_config
fi

check_pahole

strip_signing
enable_btf
make olddefconfig
strip_signing
enable_btf
make olddefconfig

if grep -E '^CONFIG_[A-Za-z0-9_]*="[^"]*\.pem"' .config; then
	echo "配置里仍有 pem 路径" >&2
	exit 1
fi
if grep -q '^CONFIG_MODULE_SIG=y$' .config; then
	echo "未能关闭 CONFIG_MODULE_SIG" >&2
	exit 1
fi
if ! grep -q '^CONFIG_DEBUG_INFO_BTF=y$' .config; then
	echo "未能打开 CONFIG_DEBUG_INFO_BTF（确认 pahole >= 1.25，且未被 DEBUG_INFO_SPLIT / REDUCED 挡住）" >&2
	exit 1
fi
if ! grep -q '^CONFIG_DEBUG_INFO_BTF_MODULES=y$' .config; then
	echo "未能打开 CONFIG_DEBUG_INFO_BTF_MODULES" >&2
	exit 1
fi

echo "编译 $src（$(uname -m) $config_desc），已关闭 pem 证书和内核签名，已打开 BTF"
make -j"$(nproc)"

# 发行版 bpftool（TK4 BaseOS 为 6.6）可能读不了更新内核的 BTF。
# 用刚编出来的这棵内核源码编一份匹配的 bpftool，给 ext/*/scripts/compile.sh 用。
echo "编译与该内核匹配的 bpftool"
make -C tools/bpf/bpftool -j"$(nproc)"

echo "内核已编译：$src"
echo "bpftool：$src/tools/bpf/bpftool/bpftool"
if [[ -f arch/x86/boot/bzImage ]]; then
	echo "镜像：$src/arch/x86/boot/bzImage"
elif [[ -f arch/arm64/boot/Image ]]; then
	echo "镜像：$src/arch/arm64/boot/Image"
fi
