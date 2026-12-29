---
name: aegean-transform
description: Transform Chinese logical drafts, outlines, or technical notes into concise English LaTeX prose for systems papers using simple sentences, established paper terminology without inventing unnecessary terms, strict punctuation bans (no colons, semicolons, dashes, or parentheses), at most two conjunctions per sentence, and verified citations downloaded from DBLP with zero fabricated references. Use when converting Chinese logic or writing into English LaTeX for the paper.
disable-model-invocation: true
---

# Aegean 中文逻辑转英文 LaTeX 写作规范

将中文逻辑草稿、提纲或技术论述转换为可直接编译的英文 LaTeX 论文正文，适用于系统论文写作。

## 硬性写作红线（必须全部满足）

1. **只用简单句**：
   - 优先使用简短的主谓宾（SVO）陈述句，一句只表达一个核心观点。
   - 拆分长难句、多层嵌套从句与插入语；长因果链拆成多句短句推进。
   - **禁止在动词后堆砌并列宾语**：单个动词后的并列宾语最多 3 个（≤ 3），优先使用概括性表述，避免清单式罗列。

2. **沿用已有论文术语，非必要不自造词**：
   - 转换前先读取目标论文目录已有 `.tex`、`.bib` 与相关系统文档，对齐已有术语、宏定义与引用键。
   - 优先采用领域已有顶会论文（如 Linux 内核、eBPF、XDP、kernel offloading 等）中的标准术语，全文同一概念固定使用单一术语，不做同义替换。
   - **非必要不要自己创造新术语、新缩写或生造词**；确无现成术语时，只使用字面清晰、朴素的常规英文表述。

3. **绝对禁止五类正文标点与符号**：
   - **禁止冒号** `:`（LaTeX 内部标识符如 `\label{sec:design}`、`\ref{tab:eval}` 除外，英文句子中严禁使用冒号）。
   - **禁止分号** `;`（拆为两个独立句子）。
   - **禁止破折号** `---`、`--`、`—`、`–` 以及作破折号用的 ` - `（数字范围写为 `from X to Y`）。**如非固定术语，禁止使用 `-` 连接多个词作为形容词**（连字符 `-` 仅允许用于领域内已固化的复合术语，如 `in-kernel`、`zero-copy`、`user-space`；临时拼接的复合形容词如 `domain-neutral`、`crash-triggered`、`reference-counted` 须改写为朴素的普通短语）。
   - **禁止括号** `(` `)`、`[` `]`（正文中严禁圆括号或方括号夹注，包括首次解释缩写或举例；LaTeX 命令语法必需的 `{...}` 及浮动体定位参数如 `\begin{table}[t]` 除外）。
   - **禁止在正文与标题中使用 `xxx & xxx`（即 `\&`）**：一律使用 `and` 连接（LaTeX 表格环境中的列分隔符 `&` 除外）。

4. **单句连词不能超过两个（≤ 2）**：
   - 每个英文句子内所有连词总数严格 **≤ 2**，默认尽量控制在 **0 到 1 个**。
   - 计数覆盖并列连词（`and`, `or`, `but`, `nor`, `yet`, `so`, 逗号后的 `for`）与从属/关系连词（`because`, `since`, `while`, `although`, `though`, `whereas`, `unless`, `until`, `if`, `when`, `whenever`, `wherever`, `whether`, `before`, `after`, `that`, `which`, `where`, `as`）。
   - 超过 2 个连词时必须拆句，可用独立短句或句首过渡词（如 `First,`, `Second,`, `However,`, `Therefore,`）衔接。

5. **论文引用必须从 DBLP 下载，禁止虚假引用**：
   - 正文中涉及任何论文引用（`\cite{...}`）时，先检查目标 `.bib` 文件是否已有该条文献。
   - 若目标 `.bib` 中不存在，**必须从 DBLP 下载真实 BibTeX 条目**（使用 `scripts/fetch_dblp.py` 从 DBLP 官方接口/SPARQL 端点检索并下载），核对标题、作者、会议/期刊与年份无误后写入 `.bib`，再在正文中引用对应键名。
   - **严禁凭记忆手写、补全、猜测或编造任何 BibTeX 条目、作者、年份、会议名或 `\cite{...}` 引用键**；若在 DBLP 上查不到对应论文或网络受限无法从 DBLP 下载，必须停下并告知用户，绝不插入虚假引用。

---

## 转换工作流

```text
Task Checklist:
- [ ] Step 1: 读取目标 .tex / .bib 与上下文，对齐已有术语与引用键
- [ ] Step 2: 若需新增论文引用，从 DBLP 检索下载真实 BibTeX 并核对元数据
- [ ] Step 3: 拆解中文逻辑并输出符合全部红线的英文 LaTeX
- [ ] Step 4: 运行 scripts/check_latex_style.py（含 --bib）校验直至输出 OK
```

### Step 1：对齐术语与上下文

- 若用户指定了目标 `.tex` 文件或论文目录，先查阅现有章节与 `.bib`，复用其中的术语、宏与已有 `\cite{...}` 键名。
- 若文中未给出某项实验数据，保留明确占位说明或询问用户，禁止编造数字。

### Step 2：DBLP 引用下载（仅在需要引用论文时执行）

当中文逻辑涉及需要引用的外部论文且目标 `.bib` 尚未收录时，运行脚本从 DBLP 检索并下载：

```bash
# 1. 在 DBLP 检索候选论文并核对 key、年份、会议与作者
python3 .cursor/skills/aegean-transform/scripts/fetch_dblp.py search "eXpress Data Path 2018"

# 2. 按确认后的 DBLP key 下载官方 BibTeX 并追加到目标 .bib（可指定 --key）
python3 .cursor/skills/aegean-transform/scripts/fetch_dblp.py bib conf/conext/Hoiland-Jorgensen18 --append path/to/paper.bib
```

- 必须人工核对检索到的论文标题、作者与年份是否与中文逻辑所指论文一致；若 DBLP 无匹配记录或下载失败，立即告知用户，禁止自行编造条目。

### Step 3：拆解中文逻辑并编写英文 LaTeX

- 按“前提/背景 → 根因/瓶颈 → 机制/做法 → 结果/影响”把中文长段拆成线性短句列表，去掉冗余铺垫，保留完整因果链。
- 遵守学术 LaTeX 排版习惯：交叉引用与文献引用使用不换行空格（`Section~\ref{sec:design}`、`Table~\ref{tab:eval}`、`~\cite{hoiland2018xdp}`），代码标识符使用 `\texttt{...}`（不在其中夹带 `()`，例如写 `the \texttt{bpf} system call` 而非 `\texttt{bpf()}`）。
- 遇到需要首次引入缩写时，不用括号，改为平铺直叙的句子（例如：`We target the extended Berkeley Packet Filter, known as eBPF.`）。
- 遇到需要列举原因或要点时，不用冒号和分号，改为独立句引导（例如：`This overhead comes from two sources. First, ... Second, ...`）。

### Step 4：强制自动校验（必须执行）

完成草稿或写入 `.tex` 文件后，立即运行校验脚本（如有 `.bib` 文件须传入 `--bib` 校验引用键真实存在）：

```bash
# 校验整个 .tex 文件并核验所有 \cite{...} 均存在于 .bib
python3 .cursor/skills/aegean-transform/scripts/check_latex_style.py --bib path/to/paper.bib path/to/paper.tex

# 或通过标准输入校验一段 LaTeX 正文
python3 .cursor/skills/aegean-transform/scripts/check_latex_style.py <<'EOF'
...
EOF
```

- 脚本返回非零退出码时，逐条修改报错句子并重新运行，直到输出 `OK` 才算完成。

---

## 改写示例

**示例 1：消除冒号、括号与长从句**

- 中文逻辑：eBPF 卸载主要受两个限制：第一是验证器（verifier）会拒绝复杂循环；第二是栈空间只有 512 字节，导致复杂协议解析必须拆分。
- 错误写法（违反冒号、括号、分号与长句）：
  `eBPF offloading faces two limits: first, the verifier (which checks safety) rejects complex loops; second, the stack is limited to 512 bytes, so complex parsers must be split.`
- 正确 LaTeX：
  ```latex
  Kernel offloading with eBPF faces two main limits. First, the BPF verifier rejects complex loops. Second, each program has a 512-byte stack limit. Complex protocol parsers must therefore split across multiple programs.
  ```

**示例 2：消除破折号与多连词（> 2）**

- 中文逻辑：因为数据包要在用户态和内核态之间拷贝，而且每次系统调用都会触发上下文切换，所以即使业务逻辑很简单，延迟也会很高——这在高频短请求场景下尤其明显。
- 错误写法（违反连词超 2 个与破折号）：
  `Because packets are copied between user space and kernel space, and each system call triggers a context switch, latency stays high even when the logic is simple---this hurts short requests.`
- 正确 LaTeX：
  ```latex
  Packets cross between user space and kernel space on each request. Each system call also triggers a context switch. Latency remains high even for simple request logic. This overhead is most visible under frequent short requests.
  ```
