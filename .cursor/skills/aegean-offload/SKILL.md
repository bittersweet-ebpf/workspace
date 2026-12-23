---
name: aegean-offload
description: Port an existing eBPF kernel offloading project under project/<name>/ to a native Aegean plugin, verify correctness and clean unloading, and run comparative benchmarks against vanilla and ebpf. Use when explicitly migrating or creating a new Aegean offload implementation.
disable-model-invocation: true
---

# Aegean Kernel Offloading 改造工作流

用于将 `project/<name>/` 下既有 eBPF 项目完整改造为 `aegean` 原生插件，并完成功能正确性、安全卸载与性能对比压测。

## 项目三类实现约定

每个 `project/<name>/` 固定只包含三类实现（**不再单独制作 `kfunc` 分类**）：

- **`vanilla`**：未做 kernel offload 的原始实现，作为 benchmark 基线。
- **`ebpf`**：论文原始实现原型。无论原论文代码本身是否用到 kfunc，均归入 `ebpf`；**必须严格按照论文原代码实现，禁止自行额外编写或新增 `kfunc`**。
- **`aegean`**：使用 `aegean/` 机制层实现的原生插件（多协议可拆插件目录，统一归入 `aegean`）。

---

## Step 0：先输出具体方案，确认后再写代码（强制门禁）

**在修改任何代码或配置之前，必须先向用户呈报以下四部分方案，并等待用户明确批准后再动手：**

1. **原实现拆解**：目标项目 `vanilla` / `ebpf` 的挂钩点（`BPF_PROG_TYPE`）、状态表（`BPF_MAP_TYPE`）、跨态通信方式与核心瓶颈。
2. **Aegean 能力映射**：
   - 先读 `aegean/docs/INDEX.md`、`aegean/docs/manifest.yaml` 与对应 `aegean/docs/modules/<module>.md`（**不读 `aegean/core/` 源码**）；
   - 明确选用的 Hook、状态原语、所需加载的域模块（`aegean.ko` + `aegean_{net,trace,sec}.ko`）以及插件内原生并发数据结构；
   - 若 `aegean/` 现有原语不足，说明是否需扩展 `aegean/`（须遵守 `aegean/AGENTS.md` 零改内核、零 eBPF 边界；若属明确需改内核的 Track-2 点，直接说明并给替代路径）。
3. **文件变更清单**：列出将新增/修改的插件源码、`Kbuild`/`Makefile`、`compile.sh`、`bench.py`、`config.yaml`、`README.md`。
4. **验收与压测计划**：明确功能正反测试用例、热卸载/原栈恢复检查项以及 `bench.py` 对比实验点。

---

## Step 1：编写 Aegean 插件（遵循 ABI v1 与内核安全契约）

获得方案确认后开始实现，重点遵守：

1. **编译接入**：
   - 头文件目录：`aegean/include`（按需引入 `aegean/{abi,core,state,net,trace,sec}.h` 或聚合头 `aegean.h`，参考 `aegean/examples/<module>/`）；
   - 导出符号：`KBUILD_EXTRA_SYMBOLS=/path/to/aegean/build/core/Module.symvers`（先确保 `make -C aegean core` 已构建）。
2. **发挥原生优势，不照搬沙箱妥协**：
   - 不必复制 eBPF 的尾调用拆分、512B 栈规避或定死结构的 `BPF_MAP` 查表税；
   - 优先使用 `aegean_mem` 原生无锁/细粒度并发结构、`aegean_slab`、`aegean_ringbuf`、`1-to-N` 扇出、TCP 无损 Peek / 跨连接转发、SIMD 与原生 `-O2`/`-O3` 优化。
3. **严守所选 `docs/modules/<module>.md` 第 3–4 节安全契约**：
   - 核对执行上下文（`softirq`/`rcu_read_lock` 内**严禁睡眠**，仅用 `GFP_ATOMIC`）；
   - 核对缓冲生命周期（`verdict->reply_buf` 可用 `DEFINE_PER_CPU` 静态缓冲，**严禁返回局部栈变量**）；
   - 核对字节序（注册端口为主机序，上下文 IP/端口多为网络序）；
   - 严格按逆序注销：`aegean_hook_unregister()` 排空在途回调 → 销毁异步任务/私有对象 → `aegean_mem_put()`。

---

## Step 2：接入项目统一入口

确保 `project/<name>/` 具备完整且一致的入口文件：

- `compile.sh`：支持单独编译 `aegean` 及全量构建 `vanilla`、`ebpf`、`aegean` 与 `clean`；
- `config.yaml`：至少包含 `project`（展示名）、`venue`（会议）、`paper: ebpf` 与 `bench`（与 `bench.py` 参数同名的默认压测参数）；
- `bench.py`：以普通用户运行，对比 `vanilla`、`ebpf`、`aegean`，默认读取本项目 `config.yaml`（支持命令行参数覆盖）与根目录 `config.yaml` 的机器/SSH 配置，最新结果写入 `results/results.json`；
- `README.md`：记录编译、运行方法与实测对比数据。

---

## Step 3：三步验收闭环

按顺序全部通过才算改造完成：

```text
Task Checklist:
- [ ] 1. 编译验收：./compile.sh aegean（及 ./compile.sh）零新增编译告警
- [ ] 2. 功能与卸载验收：加载 aegean.ko + 所需域模块 + 插件，验证快速路径/透传回退与 vanilla 语义一致，在途流量下 rmmod 恢复原生路径且 dmesg 零 BUG/WARNING/Call Trace/KASAN
- [ ] 3. 性能对比压测：执行 python3 bench.py，确认 results/results.json 生成并同步更新 README.md
```
