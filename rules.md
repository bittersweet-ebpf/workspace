# 项目规则

每个 `project/<name>/` 是一个独立对比项目，固定包含四类实现：

- `vanilla`：未做 kernel offload 的 baseline
- `ebpf`：完全使用 eBPF 做 kernel offload，对应论文实现
- `kfunc`：使用 eBPF + kfunc 做 kernel offload；论文实现若已包含 kfunc，归入此类
- `aegean`：使用 `aegean/` 提供的 hook 机制做 offload，是本仓库要验证的实现

同一项目若同时覆盖多种协议或传输路径，aegean 实现可以拆成多个插件目录，但仍归入 `aegean` 这一类。

## 机制层与插件

`aegean/` 只提供业务中立的机制层：`aegean.ko`、`include/aegean.h` 和自测。它只暴露：

- `AEGEAN_HOOK_SOCK_DGRAM`：`on_rx` / `on_tx`，以及 `aegean_dgram_emit()` / `aegean_dgram_emit_parts()`
- `AEGEAN_HOOK_SOCK_STREAM`：无损 Peek，以及拆包等待、Pipelining 保序、不断流卸载
- `aegean_hook_register()` / `aegean_hook_unregister()`
- `aegean_mem_acquire()` / `aegean_mem_put()` / `aegean_mem_destroy()`

应用协议代码只放在对应项目的 aegean 插件里，不写进 `aegean.ko`。插件编译依赖：

- 头文件：`aegean/include/aegean.h`
- 符号：`aegean/build/core/Module.symvers`

机制层面向当前 VM 的 stock 内核，不改内核源码。构建产物放在 `aegean/build/`。

## 编译与压测

每个项目目录提供统一入口：

- `compile.sh`：编译该项目的 vanilla、ebpf、kfunc、aegean 实现
- `bench.py`：压测上述实现并产出对比数据
- `README.md`：运行方法和压测结果
- `config.yaml`：项目元数据和压测参数

项目 `config.yaml` 至少包含：

- `project`：展示名
- `venue`：会议
- `paper`：论文原实现，取值为 `ebpf` 或 `kfunc`
- `bench`：压测参数，字段名与 `bench.py` 命令行参数一致，例如 `exp`、`duration`、`workers`、`conns`、`pipeline`

在项目目录执行：

```bash
./compile.sh
python3 bench.py
```

`python3 bench.py` 默认读取本项目 `config.yaml`。命令行同名参数可以覆盖配置。`bench.py` 以普通用户运行。Server / client 地址和 SSH 端口读取仓库根目录的 `config.yaml`。最新结果覆盖写入 `results/results.json`。

## 网站

`website/config.yaml` 列出要展示的项目路径。`website/compile.py` 读取各项目的 `config.yaml` 和 `results/results.json`，在全部实验点中选择 Aegean 相对 `paper` 所指论文实现加速比最高的一组，写入 `website/data/benchmarks.json`。

```bash
python3 website/compile.py
```

## 目录约定

- `rules.md`：本仓库通用规则
- `project/`：对比项目
- `aegean/`：机制层 submodule
- `kernel/`：当前 stock 内核的编译与安装说明
- `website/`：结果展示
- `scripts/`：环境安装、client 准备、submodule 合并、提交推送
- 仓库根目录 `config.yaml`：机器地址、SSH 端口和 git 身份
