"""Standard benchmark results.json plotter for Aegean projects.

Supports the common ``results.json`` format produced by ``project/*/bench.py``:
- Single-point runs (``scale``, ``tcp``, ``udp``): throughput bar chart with speedup
  annotations + latency percentile summary (or average inference latency bar).
- Multi-ratio runs (``rw``): grouped throughput bar chart across GET:SET ratios
  plus P99 tail latency comparison across ratios (2-panel or standalone figures).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Dict, List, Optional, Tuple

from .charts import (
    plot_bar,
    plot_grouped_bar,
    plot_latency_percentiles,
    plot_lines,
)
from .style import add_top_legend, create_figure, normalize_system_key, save_figure, sort_systems


def _infer_unit(run_name: str, records: List[dict]) -> Tuple[str, float]:
    """Return (throughput_unit_label, scale_divisor) for a benchmark run."""
    if any("tx_pps" in r or "avg_ns" in r for r in records) or run_name.lower() == "udp":
        return "Throughput (Mpps)", 1e6
    return "Throughput (MOPS)", 1e6


def _ratio_label(set_ratio: float) -> str:
    get_pct = int(round((1.0 - float(set_ratio)) * 100))
    set_pct = int(round(float(set_ratio) * 100))
    return f"{get_pct}:{set_pct}"


def _pick_baseline(systems: List[str]) -> Optional[str]:
    low = {normalize_system_key(s): s for s in systems}
    for cand in ("vanilla", "ebpf", "bmc"):
        if cand in low:
            return low[cand]
    return systems[0] if systems else None


def _plot_single_point_run(
    project: str,
    run_name: str,
    records: List[dict],
    out_dir: str,
    formats: Tuple[str, ...],
) -> List[str]:
    written: List[str] = []
    by_sys: Dict[str, dict] = {r["system"]: r for r in records if "system" in r}
    systems = sort_systems(by_sys.keys())
    if not systems:
        return written

    unit_label, divisor = _infer_unit(run_name, records)
    throughputs = [float(by_sys[s].get("rps", 0.0)) / divisor for s in systems]
    baseline = _pick_baseline(systems)

    has_lat_pcts = all("lat_p50_us" in by_sys[s] for s in systems)
    has_avg_ns = all("avg_ns" in by_sys[s] for s in systems)

    # 1) Standalone single-column throughput bar
    fig, _ = plot_bar(
        systems,
        throughputs,
        ylabel=unit_label,
        baseline_system=baseline,
        value_fmt="{:.2f}",
        layout="1col",
    )
    written.extend(save_figure(fig, os.path.join(out_dir, f"{run_name}_throughput"), formats=formats))

    # 2) Latency figure (percentiles or avg inference ns)
    if has_lat_pcts:
        p50 = [float(by_sys[s]["lat_p50_us"]) for s in systems]
        p95 = [float(by_sys[s]["lat_p95_us"]) for s in systems] if all("lat_p95_us" in by_sys[s] for s in systems) else None
        p99 = [float(by_sys[s]["lat_p99_us"]) for s in systems] if all("lat_p99_us" in by_sys[s] for s in systems) else None
        p999 = [float(by_sys[s]["lat_p999_us"]) for s in systems] if all("lat_p999_us" in by_sys[s] for s in systems) else None
        fig, _ = plot_latency_percentiles(
            systems,
            p50,
            p95=p95,
            p99=p99,
            p999=p999,
            ylabel="Latency (us)",
            layout="1col",
        )
        written.extend(save_figure(fig, os.path.join(out_dir, f"{run_name}_latency"), formats=formats))

        # 3) Combined 2-panel 2-column overview (Throughput + Latency)
        fig, axes = create_figure(layout="2col", ncols=2)
        plot_bar(
            systems,
            throughputs,
            ylabel=unit_label,
            title="(a) Throughput",
            baseline_system=baseline,
            value_fmt="{:.2f}",
            ax=axes[0],
        )
        plot_latency_percentiles(
            systems,
            p50,
            p95=p95,
            p99=p99,
            p999=p999,
            ylabel="Latency (us)",
            title="(b) Tail Latency",
            ax=axes[1],
        )
        fig.tight_layout(w_pad=1.6)
        written.extend(save_figure(fig, os.path.join(out_dir, f"{run_name}_overview"), formats=formats))
    elif has_avg_ns:
        avg_ns = [float(by_sys[s]["avg_ns"]) for s in systems]
        fig, _ = plot_bar(
            systems,
            avg_ns,
            ylabel="Avg Inference Latency (ns)",
            value_fmt="{:.0f}",
            layout="1col",
        )
        written.extend(save_figure(fig, os.path.join(out_dir, f"{run_name}_latency"), formats=formats))

        fig, axes = create_figure(layout="2col", ncols=2)
        plot_bar(
            systems,
            throughputs,
            ylabel=unit_label,
            title="(a) Throughput",
            baseline_system=baseline,
            value_fmt="{:.2f}",
            ax=axes[0],
        )
        plot_bar(
            systems,
            avg_ns,
            ylabel="Avg Inference Latency (ns)",
            title="(b) Per-Packet Inference Cost",
            value_fmt="{:.0f}",
            ax=axes[1],
        )
        fig.tight_layout(w_pad=1.6)
        written.extend(save_figure(fig, os.path.join(out_dir, f"{run_name}_overview"), formats=formats))

    return written


def _plot_multi_ratio_run(
    project: str,
    run_name: str,
    records: List[dict],
    out_dir: str,
    formats: Tuple[str, ...],
) -> List[str]:
    written: List[str] = []
    ratios = sorted({round(float(r.get("set_ratio", 0.0)), 4) for r in records})
    systems = sort_systems({r["system"] for r in records if "system" in r})
    if not ratios or not systems:
        return written

    unit_label, divisor = _infer_unit(run_name, records)
    lookup = {(r["system"], round(float(r.get("set_ratio", 0.0)), 4)): r for r in records}
    group_labels = [_ratio_label(rt) for rt in ratios]

    tput_series = {
        s: [float(lookup.get((s, rt), {}).get("rps", 0.0)) / divisor for rt in ratios]
        for s in systems
    }
    has_p99 = all((s, rt) in lookup and "lat_p99_us" in lookup[(s, rt)] for s in systems for rt in ratios)

    # 1) Standalone grouped bar for throughput vs GET:SET ratio
    fig, _ = plot_grouped_bar(
        group_labels,
        tput_series,
        xlabel="GET:SET Ratio",
        ylabel=unit_label,
        layout="1col",
    )
    written.extend(save_figure(fig, os.path.join(out_dir, f"{run_name}_throughput"), formats=formats))

    # 2) Standalone line chart for P99 latency vs GET:SET ratio + 2-column overview
    if has_p99:
        p99_series = {
            s: [float(lookup[(s, rt)]["lat_p99_us"]) for rt in ratios]
            for s in systems
        }
        x_idx = list(range(len(ratios)))
        fig, _ = plot_lines(
            x_idx,
            p99_series,
            xlabel="GET:SET Ratio",
            ylabel="P99 Latency (us)",
            xticks=x_idx,
            xticklabels=group_labels,
            ylim=(0.0, None),
            layout="1col",
        )
        written.extend(save_figure(fig, os.path.join(out_dir, f"{run_name}_p99_latency"), formats=formats))

        # 2-column paired figure with one shared top legend
        fig, axes = create_figure(layout="2col", ncols=2)
        plot_grouped_bar(
            group_labels,
            tput_series,
            xlabel="GET:SET Ratio",
            ylabel=unit_label,
            title="(a) Throughput vs. Write Ratio",
            show_legend=False,
            ax=axes[0],
        )
        plot_lines(
            x_idx,
            p99_series,
            xlabel="GET:SET Ratio",
            ylabel="P99 Latency (us)",
            title="(b) P99 Latency vs. Write Ratio",
            xticks=x_idx,
            xticklabels=group_labels,
            ylim=(0.0, None),
            show_legend=False,
            ax=axes[1],
        )
        fig.tight_layout(w_pad=1.6)
        add_top_legend(fig, ncol=len(systems), y=1.01)
        written.extend(save_figure(fig, os.path.join(out_dir, f"{run_name}_overview"), formats=formats))

    return written


def plot_bench_results(
    results_path: str,
    out_dir: str,
    *,
    runs: Optional[List[str]] = None,
    formats: Tuple[str, ...] = ("pdf", "png"),
) -> List[str]:
    """Generate publication-ready figures from a project ``results.json`` file."""
    with open(results_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    project = str(data.get("project") or "experiment")
    runs_map = data.get("runs") or {}
    selected = runs if runs else list(runs_map.keys())
    os.makedirs(out_dir, exist_ok=True)

    written: List[str] = []
    for run_name in selected:
        run_obj = runs_map.get(run_name)
        if not run_obj:
            continue
        records = run_obj.get("records") or []
        if not records:
            continue
        ratios = {round(float(r.get("set_ratio", 0.0)), 4) for r in records}
        if len(ratios) > 1:
            written.extend(_plot_multi_ratio_run(project, run_name, records, out_dir, formats))
        else:
            written.extend(_plot_single_point_run(project, run_name, records, out_dir, formats))
    return written


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Plot Aegean benchmark results.json in top systems-conference style."
    )
    parser.add_argument("results_json", help="Path to results.json")
    parser.add_argument(
        "-o", "--out", required=True, help="Output directory for PDF/PNG figures"
    )
    parser.add_argument(
        "--runs",
        default=None,
        help="Comma-separated run names to plot (default: all runs in results.json)",
    )
    parser.add_argument(
        "--formats",
        default="pdf,png",
        help="Comma-separated output formats (default: pdf,png)",
    )
    args = parser.parse_args(argv)

    run_list = [r.strip() for r in args.runs.split(",") if r.strip()] if args.runs else None
    fmt_tuple = tuple(f.strip() for f in args.formats.split(",") if f.strip())
    paths = plot_bench_results(args.results_json, args.out, runs=run_list, formats=fmt_tuple)
    for p in paths:
        print(f"[plot] wrote {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
