# 项目规则

每个 `project/<name>/` 是一个独立对比项目，固定包含四类实现：

- `vanilla`：未做 kernel offload 的 baseline
- `ebpf`：完全使用 eBPF 做 kernel offload，对应论文实现
- `kfunc`：使用 eBPF + kfunc 做 kernel offload；论文实现若已包含 kfunc，归入此类
- `aegean`：使用 `aegean/` 提供的 hook 机制做 offload，是本仓库要验证的实现

当前项目是 `project/bmc-cache`。BMC 的 aegean 实现拆成两个插件目录：

- `aegean-udp`：BMC UDP，覆盖单包读写，以及跨 MTU 的 1-to-N Multi-GET
- `aegean-tcp`：BMC TCP，覆盖 Pipelined TCP 批处理与保序

## 机制层与插件

`aegean/` 只提供业务中立的机制层：`aegean.ko`、`include/aegean.h` 和自测。它只暴露：

- `AEGEAN_HOOK_SOCK_DGRAM`：`on_rx` / `on_tx`，以及 `aegean_dgram_emit()` / `aegean_dgram_emit_parts()`
- `AEGEAN_HOOK_SOCK_STREAM`：无损 Peek，以及拆包等待、Pipelining 保序、不断流卸载
- `aegean_hook_register()` / `aegean_hook_unregister()`
- `aegean_mem_acquire()` / `aegean_mem_put()` / `aegean_mem_destroy()`

BMC / Memcached 协议代码只放在对应项目的 aegean 插件里，不写进 `aegean.ko`。插件编译依赖：

- 头文件：`aegean/include/aegean.h`
- 符号：`aegean/build/core/Module.symvers`

机制层面向当前 VM 的 stock 内核，不改内核源码。构建产物放在 `aegean/build/`。

## 编译与压测

每个项目目录提供统一入口：

- `compile.sh`：编译该项目的 vanilla、ebpf、kfunc、aegean 实现
- `bench.py`：压测上述实现并产出对比数据

在项目目录执行：

```bash
./compile.sh
python3 bench.py
```

`bench.py` 以普通用户运行。Server / client 地址和 SSH 端口读取仓库根目录的 `config.yaml`。

## 目录约定

- `project/`：对比项目及其规则
- `aegean/`：机制层 submodule
- `kernel/`：当前 stock 内核的编译与安装说明
- `website/`：结果展示
- `scripts/`：环境安装、client 准备、submodule 合并、提交推送
