---
name: aegean-run
description: Run experiment and benchmark cases under project/<name>/ following each project's README.md commands, archive every execution in an isolated timestamped directory under experiments/, and generate publication-grade matplotlib figures in top systems-conference style (SOSP/OSDI/NSDI/ATC/EuroSys) by invoking and updating shared plotting scripts under plot/. Use when running experiments, benchmarks, parameter sweeps, or plotting experiment results for Aegean projects.
disable-model-invocation: true
---

# Aegean 实验执行与顶会风格出图工作流

按目标项目 `README.md` 中的运行命令执行指定测试 case，将每次执行的日志、元数据、原始结果与图表归档到 `experiments/` 下的独立文件夹，并复用和演进 `plot/` 公共 Python 绘图库输出系统顶会（SOSP / OSDI / NSDI / USENIX ATC / EuroSys）风格的 `matplotlib` 图表。

## 工作流清单

```text
Task Checklist:
- [ ] Step 1: 读取目标项目的 README.md 与 config.yaml，核对前置编译与精确运行命令
- [ ] Step 2: 在 experiments/ 下新建本次执行专属文件夹（永不覆盖历史实验）
- [ ] Step 3: 执行给定测试 case，落盘 stdout.log / meta.json / results.json 并检查 dmesg 与清理状态
- [ ] Step 4: 复用或先更新 plot/ 公共绘图脚本，编写 <run_dir>/plot.py 并生成 figures/*.{pdf,png}
- [ ] Step 5: 视觉核验生成图片无遮挡/截断，汇总核心数据与产物路径
```

---

## Step 1：参考 `README.md` 准备并确认命令

1. 先读取目标项目（如 `project/bmc-cache/`、`project/bmc-cache-tcp/`、`project/redqueen/`）的 `README.md` 和 `config.yaml`，以及根目录 `config.yaml`。
2. 核对前置构建产物是否存在（例如 `aegean/build/core/Module.symvers`、各系统二进制与 `.ko`）；如缺失或源码有变更，按 `README.md` 指引先编译（如 `make -C aegean core`、`./compile.sh`）。
3. 严格按 `README.md` 给出的运行方式与参数语法拼装测试命令：
   - **遵守权限要求**：如 `README.md` 写明 `python3 bench.py` 需普通用户运行，**严禁自行加 `sudo`**（脚本内部会按需提权）。
   - **忠实执行用户指定的 case**：准确映射 `--exp`、`--systems`、`--duration`、`--workers`、`--conns`、`--pipeline`、多参数 sweep 或独立复现命令，不静默省略或擅自改参。

---

## Step 2：每次执行创建独立实验目录

在工作区 `experiments/` 下为**每一次执行**创建独立目录，**严禁覆盖已有运行目录**：

```text
experiments/<YYYYMMDD_HHMMSS>_<project>_<case>/
├── meta.json        # 运行元数据：项目、case、完整命令、git commit、起止时间、退出码、dmesg 摘要
├── stdout.log       # 完整 stdout/stderr 日志（执行时 tee 实时写入）
├── results.json     # 本次实验的原始数据快照（从 project/<name>/results/results.json 复制或汇总写入）
├── plot.py          # 本次实验的可复现绘图脚本（仅组装数据并调用 plot/ 公共库）
└── figures/         # 输出图表（每张图同时保存 .pdf 矢量图与 300 DPI .png 预览图）
    ├── <fig>.pdf
    └── <fig>.png
```

- 目录命名统一使用小写字母、数字、连字符与下划线（例如 `experiments/20261224_170500_bmc-cache-tcp_tcp/`）。
- 若一次任务包含多组 sweep，把全部原始点合并结构化写入该运行目录的 `results.json`（保留每次子命令的原始输出）。

---

## Step 3：执行实验与内核安全核查

1. 实验开始前记录 `dmesg` 基线行数或最后时间戳，便于区分本次新增内核日志。
2. 在目标项目目录下执行按 `README.md` 拼装的命令，同时通过 `tee` 留存完整输出到 `<run_dir>/stdout.log`。
3. 实验结束后立即完成四项检查与归档：
   - 将本次实验结果保存为 `<run_dir>/results.json`；
   - 写入 `<run_dir>/meta.json`（记录 `project`、`case`、`command`、`cwd`、`git_head`、`started_at`、`finished_at`、`exit_code`、`dmesg_clean`）；
   - 检查 `dmesg` 无新增 `BUG`/`WARNING`/`Call Trace`/`KASAN`；
   - 确认测试模块、eBPF 程序与后台服务已干净卸载/停止。若出现异常，必须在报告中明确指出，不得忽略。

---

## Step 4：调用与更新 `plot/` 公共绘图脚本

工作区根目录 `plot/` 是全仓库统一的公共绘图包：

- `plot/style.py`：顶会画布尺寸、`rcParams`、标准色板、系统映射（`SYSTEM_STYLES`）、图例与保存工具。
- `plot/charts.py`：常用顶会图型原语（单柱、分组柱、折线/扩展性、吞吐-延迟拐点、CDF/CCDF、堆叠分解、延迟分位数、热力图）。
- `plot/bench.py`：面向标准 `results.json` 的自动绘图入口（`python3 -m plot <results.json> -o <out_dir>`）。

**公共脚本维护铁律：**

1. **优先复用**：标准 `results.json` 实验直接在 `<run_dir>/plot.py` 中调用 `plot.plot_bench_results(...)` 或 `python3 -m plot <run_dir>/results.json -o <run_dir>/figures`。
2. **先改公共库，再写本次脚本**：若本次实验需要新的通用图型、新的系统别名/样式、或新的通用标注/排版能力，**必须先更新 `plot/` 下的对应模块**，再在 `<run_dir>/plot.py` 中导入调用。
3. **禁止局部硬编码风格**：不得在 `<run_dir>/plot.py` 中私自重写 `rcParams` 或另起一套配色，确保所有实验产出可直接拼入同一篇论文。

---

## Step 5：系统顶会绘图风格规范（强制遵守）

风格对齐 **ACM SIGPLAN / USENIX 双栏 10pt 论文**（SOSP / OSDI / NSDI / USENIX ATC / EuroSys）：

### 1. 标准系统色板与双编码（色盲安全 + 灰度打印可区分）

| 角色 / 系统键 | 默认显示名 | Hex 颜色 | 柱状 Hatch | 折线 Marker | 线型 | 视觉语义 |
| :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| `vanilla` | `Vanilla` | `#6E7781` (Slate Gray) | `""` | `o` | `:` | 未卸载基线，低饱和退后 |
| `ebpf` / `bmc` | `eBPF` / `BMC (eBPF)` | `#2B6CB0` (Steel Blue) | `///` | `s` | `--` | 论文 eBPF 基线 |
| `kfunc` | `eBPF+kfunc` | `#D97706` (Warm Amber) | `\\\` | `^` | `-.` | eBPF+kfunc 扩展基线 |
| `aegean` / `aegean-tcp` | `Aegean` | `#C53030` (Deep Crimson) | `""` (实心) | `D` | `-` (加粗 `1.8pt`) | 本文主角，第一视觉焦点 |
| 辅助 / 理想上界 | 自定义 | `#2F855A` (Forest Green) | `xxx` | `v` | `-` | 硬件/理论边界或辅助组 |
| 消融 / 变体 | 自定义 | `#6B46C1` (Muted Purple) | `...` | `P` | `--` | Ablation / 额外变体 |
| 扩展系列 7–8 | 自定义 | `#0E7490` / `#9C4221` | `+++` / `---` | `X` / `*` | `-.` / `:` | 多曲线/多阶段分解补充 |

- **前景色与网格**：坐标轴/边框/主文字统一 `#1F2328`；背景网格统一浅灰 `#D0D7DE` 虚线（`0.5pt`，置于数据下方 `axisbelow=True`）。
- **热力图色带**：顺序量用感知均匀色带 `YlGnBu` 或 `cividis`（禁止 `jet`/`rainbow`）；发散量用 `RdBu_r`。

### 2. 画布、字体与版式红线

- **默认小图尺寸**：论文默认生成 `quarter = (1.75, 1.48)` in 小图，对应 ACM 双栏 `\textwidth` 一行并排放 4 张（每张约 `0.24\textwidth`）。高图用 `quarter_tall = (1.75, 1.78)`。仅在用户明确要求通栏大图时才用 `1col` / `2col`。
- **字体嵌入**：强制 `pdf.fonttype = 42`、`ps.fonttype = 42`（TrueType 嵌入，**严禁 Type 3 字体**）；全文统一 **Times New Roman**（`font.family=serif`，回退顺序 `Times New Roman` → `Liberation Serif` → `Nimbus Roman` → `TeX Gyre Termes` → `STIXGeneral` → `DejaVu Serif`）。`quarter` 小图轴标题约 `8pt`、刻度/图例约 `7.5pt`、数值标注约 `7pt`；`1col`/`2col` 大图轴标题 `12pt`、刻度 `11pt`、图例 `11pt`、数值标注 `10pt`。
- **LaTeX 放置**：论文插图使用 `\begin{figure}[t]` 或跨双栏的 `\begin{figure*}[t]`；单张小图用 `\includegraphics[width=0.24\textwidth]{...}`，一行 4 张时用 `figure*` 并排。
- **四边框与版式**：每个子图必须画出上、下、左、右四条闭合边框（`apply_full_frame()`，线宽 `0.8pt`，不加粗）；导出时保留足够边距，禁止把右边框或上边框裁到画布边缘；无边框水平图例置顶（多子图共享单一顶部图例）；柱状图与延迟对比图纵轴默认从 `0` 起步，严禁截断纵轴夸大差异。
- **双格式导出**：每张图通过 `save_figure()` 同步输出 `.pdf`（论文 `\includegraphics` 矢量源）与 `300 DPI .png`（快速预览与报告展示）。

### 3. 常用系统顶会图型选型速查

| 实验问题 | 推荐图型 | `plot` 公共函数 |
| :--- | :--- | :--- |
| 单场景多系统吞吐/加速比对比 | 单系列柱状图（含相对基线 `Nx` 标注） | `plot_bar` |
| 多负载/多读写比/多基准横评 | 分组柱状图（color + hatch 双编码） | `plot_grouped_bar` |
| 核数/并发/Pipeline/包长扩展性 | 多系列折线图（color + marker + linestyle） | `plot_lines` |
| 吞吐-尾延迟拐点与 SLO 评估 | 吞吐-延迟 Pareto 曲线（含 SLO 虚线） | `plot_throughput_latency` |
| 完整请求延迟分布 / 长尾对比 | 经验 CDF / 对数纵轴 CCDF | `plot_cdf` |
| 请求耗时 / CPU 周期阶段拆解 | 绝对或 100% 归一化堆叠柱状图 | `plot_stacked_bar` |
| P50 / P95 / P99 / P99.9 汇总 | 分位数柱+须线标记图 | `plot_latency_percentiles` |
| 二维参数扫面（如键数 × 值长） | 感知均匀热力图（自适应深浅字色） | `plot_heatmap` |

- 完整图型样式细则、多子图 `(a)/(b)/(c)` 排版范例与 `<run_dir>/plot.py` 模板见 [STYLE_GUIDE.md](STYLE_GUIDE.md)。

---

## Step 6：视觉验收与结果交付

1. 出图后**必须读取生成的 `.png` 图片检查**：确认默认图是 `quarter` 小图、字体为 Times New Roman、每个子图上/下/左/右四边框完整可见且未被裁切、无标题与图例重叠、无刻度标签碰撞、无加速比文字被上边界截断、系统顺序按 `Vanilla → eBPF → eBPF+kfunc → Aegean` 一致排列。
2. 如有视觉瑕疵，先修复 `plot/` 公共脚本或调整布局参数，重新运行 `<run_dir>/plot.py` 直至达标。
3. 交付时汇报：本次实验目录路径、核心指标对比、加速比、`dmesg` 状态，并直接内嵌关键 `.png` 图表供用户检视。
