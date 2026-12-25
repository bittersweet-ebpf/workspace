# 系统顶会图表样式指南与 `plot/` 调用范例

本指南作为 `aegean-run` 的配套参考，给出常见系统顶会（SOSP / OSDI / NSDI / USENIX ATC / EuroSys）图型的排版细则与 `plot/` 公共库调用范例。

---

## 1. 标准 `results.json` 一键出图

适用于 `project/bmc-cache`、`project/bmc-cache-tcp`、`project/redqueen` 等输出标准 `results.json` 的实验。

### 命令行直接运行

```bash
python3 -m plot experiments/<run_dir>/results.json -o experiments/<run_dir>/figures
```

### 在 `experiments/<run_dir>/plot.py` 中复用（推荐模板）

```python
#!/usr/bin/env python3
"""Reproducible plotting entry point for this experiment run."""
import os
import sys

RUN_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.abspath(os.path.join(RUN_DIR, "..", ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from plot import plot_bench_results

if __name__ == "__main__":
    paths = plot_bench_results(
        os.path.join(RUN_DIR, "results.json"),
        os.path.join(RUN_DIR, "figures"),
    )
    for p in paths:
        print(p)
```

---

## 2. 八类系统顶会常用图型范例

### (1) 单指标吞吐对比柱状图（含加速比标注）

适用：单场景吞吐对比、单核性能基线。主系统 `aegean` 自动使用深绯红实心柱并加粗 `Nx` 标注。

```python
from plot import plot_bar, save_figure

fig, _ = plot_bar(
    systems=["vanilla", "ebpf", "kfunc", "aegean"],
    values=[0.428, 0.422, 0.424, 0.830],
    ylabel="Throughput (MOPS)",
    baseline_system="vanilla",
    value_fmt="{:.2f}",
    layout="quarter",
)
save_figure(fig, "figures/tcp_throughput")
```

### (2) 分组柱状图（多负载 / 读写比 / 跨项目汇总）

适用：GET:SET 比例扫描、不同 benchmark 套件横向对比。

```python
from plot import plot_grouped_bar, save_figure

fig, _ = plot_grouped_bar(
    groups=["100:0", "90:10", "50:50", "10:90"],
    series={
        "vanilla": [0.177, 0.181, 0.182, 0.180],
        "bmc":     [0.631, 0.544, 0.336, 0.189],
        "kfunc":   [0.596, 0.585, 0.591, 0.588],
        "aegean":  [0.398, 0.400, 0.402, 0.405],
    },
    xlabel="GET:SET Ratio",
    ylabel="Throughput (MOPS)",
    speedup_vs=("aegean", "vanilla"),
    layout="quarter",
)
save_figure(fig, "figures/rw_grouped")
```

### (3) 多核/并发扩展性折线图（可选误差棒或误差带）

适用：核数扩展（1/2/4/8/16 cores）、pipeline 深度、消息大小扫描。

```python
from plot import plot_lines, save_figure

fig, _ = plot_lines(
    x_values=[1, 2, 4, 8, 16],
    series={
        "vanilla": [0.43, 0.82, 1.55, 2.90, 5.10],
        "ebpf":    [0.42, 0.81, 1.52, 2.84, 5.02],
        "aegean":  [0.83, 1.62, 3.18, 6.20, 11.9],
    },
    xlabel="Server Cores",
    ylabel="Throughput (MOPS)",
    xticks=[1, 2, 4, 8, 16],
    ylim=(0.0, None),
    layout="quarter",
)
save_figure(fig, "figures/core_scaling")
```

### (4) 吞吐-尾延迟拐点曲线（Throughput-Latency Knee）

适用：不同负载压力下展示饱和点与 SLO 约束下最大有效吞吐（NSDI / OSDI / SOSP 高频图型）。

```python
from plot import plot_throughput_latency, save_figure

fig, _ = plot_throughput_latency(
    curves={
        "vanilla": ([0.10, 0.25, 0.38, 0.43], [120, 190, 420, 756]),
        "ebpf":    ([0.10, 0.25, 0.38, 0.42], [125, 195, 430, 760]),
        "aegean":  ([0.20, 0.45, 0.70, 0.83], [70, 95, 210, 554]),
    },
    xlabel="Throughput (MOPS)",
    ylabel="P99 Latency (us)",
    sla_latency=500,
    sla_label="500 us SLO",
    ylim=(0.0, None),
    layout="quarter",
)
save_figure(fig, "figures/throughput_latency")
```

### (5) 经验 CDF / 长尾 CCDF 分布图

适用：展示完整延迟分布（`mode="cdf"`，带 P50/P99 参考线）或 P99–P99.99 长尾放大（`mode="ccdf"`，纵轴自动对数）。

```python
from plot import plot_cdf, save_figure

fig, _ = plot_cdf(
    samples={"vanilla": lat_vanilla, "ebpf": lat_ebpf, "aegean": lat_aegean},
    xlabel="Request Latency (us)",
    mode="cdf",
    percentile_lines=(50.0, 99.0),
    layout="quarter",
)
save_figure(fig, "figures/latency_cdf")
```

### (6) 耗时 / CPU 周期堆叠分解图

适用：解释“加速来自哪里”（如消除 syscall/拷贝、降低协议解析或推理耗时）。

```python
from plot import plot_stacked_bar, save_figure

fig, _ = plot_stacked_bar(
    categories=["Vanilla", "eBPF", "Aegean"],
    components={
        "NIC/Driver":   [18, 18, 18],
        "TCP/Socket":   [45, 45, 24],
        "Syscall/Copy": [62, 60, 0],
        "App/Lookup":   [35, 34, 14],
    },
    ylabel="Per-Request Time (us)",
    show_totals=True,
    layout="quarter",
)
save_figure(fig, "figures/latency_breakdown")
```

### (7) 延迟分位数汇总图（P50 柱 + P95/P99/P99.9 须线）

适用：当实验仅记录汇总分位数（如 `results.json` 中的 `lat_p50_us`–`lat_p999_us`）时替代 CDF。

```python
from plot import plot_latency_percentiles, save_figure

fig, _ = plot_latency_percentiles(
    systems=["vanilla", "ebpf", "kfunc", "aegean"],
    p50=[285.1, 287.6, 286.2, 140.7],
    p95=[403.4, 391.8, 406.6, 191.9],
    p99=[756.2, 760.1, 758.0, 554.6],
    p999=[1035.1, 1061.0, 1043.2, 783.4],
    ylabel="Latency (us)",
    layout="quarter",
)
save_figure(fig, "figures/latency_percentiles")
```

### (8) 二维参数敏感性热力图

适用：二维配置扫面（如 Value Size × Pipeline Depth）。

```python
from plot import plot_heatmap, save_figure

fig, _ = plot_heatmap(
    matrix=[[1.12, 1.35, 1.62, 1.94], [1.18, 1.48, 1.79, 2.15]],
    xlabels=["1", "4", "8", "16"],
    ylabels=["32B", "256B"],
    xlabel="Pipeline Depth",
    ylabel="Value Size",
    cbar_label="Speedup (x)",
    layout="quarter_tall",
)
save_figure(fig, "figures/sensitivity_heatmap")
```

---

## 3. 论文默认小图与可选通栏大图

默认每张图使用 `layout="quarter"`，原生宽度 `1.75 in`，对应双栏论文一行 4 张。LaTeX 中放入：

```latex
\begin{figure}[t]
  \centering
  \includegraphics[width=0.24\textwidth]{figures/rw_throughput.pdf}
  \caption{...}
  \label{fig:example}
\end{figure}
```

若一行需要并排 4 张，改用 `\begin{figure*}[t]`，每张仍为 `width=0.24\textwidth`。

仅当用户明确要求通栏大图时，才使用下面的 `2col` 组合：

跨双栏（`7.0 in`）并排 `(a)`、`(b)`、`(c)` 子图时：

1. 各子图传 `show_legend=False` 与 `title="(a) ..."`、`title="(b) ..."`；
2. 布局完成后调用 `fig.tight_layout(w_pad=1.6)`，再用 `add_top_legend(fig, ncol=len(systems), y=1.01)` 在整图正上方共享单一无框图例；
3. 保证所有子图对同一系统使用相同的颜色、hatch、marker 与图例名称（统一由 `get_system_style()` 驱动）。
4. 每个子图保留 Times New Roman 文字，并由 `apply_full_frame()` 画出上、下、左、右四条闭合边框；导出后边框不得贴边或被裁切。

```python
from plot import add_top_legend, create_figure, plot_grouped_bar, plot_lines, save_figure

fig, axes = create_figure(layout="2col", ncols=2)
plot_grouped_bar(..., title="(a) Throughput", show_legend=False, ax=axes[0])
plot_lines(..., title="(b) P99 Latency", show_legend=False, ax=axes[1])
fig.tight_layout(w_pad=1.6)
add_top_legend(fig, ncol=4, y=1.01)
save_figure(fig, "figures/combined_overview")
```

---

## 4. `meta.json` 建议字段

```json
{
  "project": "bmc-cache-tcp",
  "case": "tcp_pipeline16",
  "command": "python3 bench.py --exp tcp --pipeline 16 --duration 60",
  "cwd": "/data/home/kwanyuzhang/workspace/project/bmc-cache-tcp",
  "git_head": "<commit_sha>",
  "started_at": "2026-12-24T17:00:00+08:00",
  "finished_at": "2026-12-24T17:05:12+08:00",
  "exit_code": 0,
  "dmesg_clean": true,
  "figures": [
    "figures/tcp_throughput.pdf",
    "figures/tcp_throughput.png",
    "figures/tcp_overview.pdf",
    "figures/tcp_overview.png"
  ]
}
```
