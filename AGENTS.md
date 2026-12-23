# Workspace Agent Guidelines

本仓库用于在 stock Linux 内核上验证 `aegean` 机制层及其上层的 kernel offloading 应用实现。

## 通用原则

1. **机制与业务解耦**：`aegean/` 只提供业务中立机制层，应用协议与具体 offload 策略只写在 `project/` 内；扩展 `aegean/` 本身须遵守 `aegean/AGENTS.md`。
2. **Stock 内核红线**：所有实现面向当前宿主机未修改的内核，**严禁改动 `kernel/` 下的内核源码**。
3. **契约优先**：使用 `aegean/` 时先查阅 `aegean/docs/INDEX.md` 与公开头文件契约，而非直接翻阅底层实现源码。
4. **安全与可逆**：涉及内核模块的改动须保证可干净卸载、不留泄漏，且 `dmesg` 无 `BUG`/`WARNING`/`Call Trace`/`KASAN`。
5. **统一提交**：跨 submodule 提交与推送统一使用 `scripts/commit_push.sh`（机器与身份配置见根目录 `config.yaml`）。

