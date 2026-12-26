"""Reusable top systems-conference chart primitives built on matplotlib.

Every function accepts an optional ``ax`` parameter so it can be used either
as a standalone single-panel figure or composed inside a multi-panel 2-column
figure (e.g., ``(a)``, ``(b)``, ``(c)`` with ``add_top_legend``).
"""

from __future__ import annotations

from typing import Dict, Mapping, Optional, Sequence, Tuple, Union

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np

from .style import (
    INK_COLOR,
    MUTED_TEXT_COLOR,
    PALETTE,
    add_top_legend,
    annotate_speedup,
    create_figure,
    format_axes,
    get_system_style,
)


def _ensure_axes(ax: Optional[mpl.axes.Axes], layout: str = "quarter"):
    if ax is not None:
        return ax.figure, ax, False
    fig, new_ax = create_figure(layout=layout)
    return fig, new_ax, True


def _contrast_text_color(color: str) -> str:
    hex_color = color.lstrip("#")
    if len(hex_color) != 6:
        return INK_COLOR
    r = int(hex_color[0:2], 16) / 255.0
    g = int(hex_color[2:4], 16) / 255.0
    b = int(hex_color[4:6], 16) / 255.0
    luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return INK_COLOR if luminance > 0.62 else "#FFFFFF"


# ---------------------------------------------------------------------------
# 1. Single-Series Bar Chart (e.g., throughput / speedup across systems)
# ---------------------------------------------------------------------------
def plot_bar(
    systems: Sequence[str],
    values: Sequence[float],
    *,
    ylabel: str,
    xlabel: Optional[str] = None,
    title: Optional[str] = None,
    labels: Optional[Sequence[str]] = None,
    yerr: Optional[Sequence[float]] = None,
    value_fmt: Optional[str] = "{:.2f}",
    baseline_system: Optional[str] = None,
    speedup_systems: Optional[Sequence[str]] = None,
    baseline_hline: Optional[float] = None,
    bar_width: float = 0.56,
    ylim: Optional[Tuple[Optional[float], Optional[float]]] = None,
    ylog: bool = False,
    layout: str = "quarter",
    ax: Optional[mpl.axes.Axes] = None,
) -> Tuple[mpl.figure.Figure, mpl.axes.Axes]:
    """Plot a single-metric bar comparison across systems with optional speedup labels."""
    fig, ax, _ = _ensure_axes(ax, layout=layout)
    x = np.arange(len(systems), dtype=float)
    vals = np.asarray(values, dtype=float)

    display_labels = []
    for idx, sys_name in enumerate(systems):
        st = get_system_style(sys_name, index=idx)
        display_labels.append(labels[idx] if labels is not None else str(st["label"]))
        err = yerr[idx] if yerr is not None else None
        ax.bar(
            x[idx],
            vals[idx],
            width=bar_width,
            color=st["color"],
            hatch=st["hatch"],
            edgecolor=INK_COLOR,
            linewidth=0.65,
            yerr=err,
            error_kw={"elinewidth": 0.8, "ecolor": INK_COLOR, "capsize": 2.2},
            zorder=3,
        )

    if baseline_hline is not None:
        ax.axhline(
            baseline_hline,
            color=MUTED_TEXT_COLOR,
            linestyle="--",
            linewidth=0.8,
            zorder=2,
        )

    base_val = None
    if baseline_system is not None:
        for s_name, v in zip(systems, vals):
            if str(s_name).lower() == str(baseline_system).lower() and v > 0:
                base_val = float(v)
                break

    max_top = float(np.max(vals + (np.asarray(yerr, dtype=float) if yerr is not None else 0.0))) if len(vals) else 1.0
    if ylim is None and not ylog:
        ylim = (0.0, max_top * (1.24 if (value_fmt or base_val) else 1.12))

    speedup_set = {s.lower() for s in speedup_systems} if speedup_systems else None
    for idx, (sys_name, v) in enumerate(zip(systems, vals)):
        top = v + (float(yerr[idx]) if yerr is not None else 0.0)
        if base_val is not None and (
            (speedup_set is None and str(sys_name).lower() != str(baseline_system).lower())
            or (speedup_set is not None and str(sys_name).lower() in speedup_set)
        ):
            sp = v / base_val
            text = f"{value_fmt.format(v)}\n({sp:.2f}x)" if value_fmt else f"{sp:.2f}x"
            color = PALETTE["crimson"] if "aegean" in str(sys_name).lower() else INK_COLOR
            ax.annotate(
                text,
                xy=(x[idx], top),
                xytext=(0, 2.5),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=10.0,
                fontweight="bold" if "aegean" in str(sys_name).lower() else "normal",
                color=color,
                linespacing=1.05,
            )
        elif value_fmt:
            ax.annotate(
                value_fmt.format(v),
                xy=(x[idx], top),
                xytext=(0, 2.5),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=10.0,
                color=INK_COLOR,
            )

    ax.set_xticks(x)
    ax.set_xticklabels(display_labels)
    format_axes(ax, xlabel=xlabel, ylabel=ylabel, title=title, grid_axis="y", ylog=ylog, ylim=ylim)
    return fig, ax


# ---------------------------------------------------------------------------
# 2. Grouped Bar Chart (e.g., workloads, read/write ratios, benchmarks)
# ---------------------------------------------------------------------------
def plot_grouped_bar(
    groups: Sequence[str],
    series: Mapping[str, Sequence[float]],
    *,
    ylabel: str,
    xlabel: Optional[str] = None,
    title: Optional[str] = None,
    yerr: Optional[Mapping[str, Sequence[float]]] = None,
    series_labels: Optional[Mapping[str, str]] = None,
    value_fmt: Optional[str] = None,
    value_in_bar: bool = False,
    value_fontsize: Optional[float] = None,
    speedup_vs: Optional[Tuple[str, str]] = None,
    group_width: float = 0.78,
    ylim: Optional[Tuple[Optional[float], Optional[float]]] = None,
    ylog: bool = False,
    show_legend: bool = True,
    legend_ncol: Optional[int] = None,
    layout: str = "quarter",
    ax: Optional[mpl.axes.Axes] = None,
) -> Tuple[mpl.figure.Figure, mpl.axes.Axes]:
    """Plot a grouped bar chart across multiple workloads/ratios and systems.

    ``speedup_vs=(target_sys, base_sys)`` annotates ``target_sys / base_sys`` above
    each target bar.
    """
    fig, ax, _ = _ensure_axes(ax, layout=layout)
    keys = list(series.keys())
    n_groups = len(groups)
    n_series = max(1, len(keys))
    bar_w = group_width / n_series
    x = np.arange(n_groups, dtype=float)

    all_tops = []
    bar_positions: Dict[str, np.ndarray] = {}
    for s_idx, key in enumerate(keys):
        st = get_system_style(key, index=s_idx)
        vals = np.asarray(series[key], dtype=float)
        errs = np.asarray(yerr[key], dtype=float) if (yerr and key in yerr) else None
        offset = (s_idx - (n_series - 1) / 2.0) * bar_w
        pos = x + offset
        bar_positions[key] = pos
        label = (series_labels or {}).get(key, str(st["label"]))
        ax.bar(
            pos,
            vals,
            width=bar_w * 0.92,
            label=label,
            color=st["color"],
            hatch=st["hatch"],
            edgecolor="#3D4650",
            linewidth=0.45,
            yerr=errs,
            error_kw={"elinewidth": 0.75, "ecolor": INK_COLOR, "capsize": 1.8},
            zorder=3,
        )
        tops = vals + (errs if errs is not None else 0.0)
        all_tops.extend(tops.tolist())

        if value_fmt and not value_in_bar:
            for px, pv, pt in zip(pos, vals, tops):
                ax.annotate(
                    value_fmt.format(pv),
                    xy=(px, pt),
                    xytext=(0, 2.0),
                    textcoords="offset points",
                    ha="center",
                    va="bottom",
                    fontsize=9.5,
                    color=INK_COLOR,
                )

    if speedup_vs is not None:
        target_sys, base_sys = speedup_vs
        if target_sys in series and base_sys in series:
            t_vals = np.asarray(series[target_sys], dtype=float)
            b_vals = np.asarray(series[base_sys], dtype=float)
            t_errs = np.asarray(yerr[target_sys], dtype=float) if (yerr and target_sys in yerr) else np.zeros_like(t_vals)
            for px, tv, bv, te in zip(bar_positions[target_sys], t_vals, b_vals, t_errs):
                if bv > 0:
                    annotate_speedup(ax, px, tv + te, tv / bv, offset_pts=2.5)

    if ylim is None and not ylog and all_tops:
        headroom = 1.24 if (value_fmt or speedup_vs) else 1.15
        ylim = (0.0, max(all_tops) * headroom)

    ax.set_xticks(x)
    ax.set_xticklabels(groups)
    format_axes(ax, xlabel=xlabel, ylabel=ylabel, title=title, grid_axis="y", ylog=ylog, ylim=ylim)
    if value_fmt and value_in_bar:
        y0, y1 = ax.get_ylim()
        span = max(y1 - y0, 1e-9)
        in_fs = 7.5 if value_fontsize is None else float(value_fontsize)
        out_fs = 8.0 if value_fontsize is None else float(value_fontsize)
        for key in keys:
            st = get_system_style(key, index=keys.index(key))
            vals = np.asarray(series[key], dtype=float)
            for px, pv in zip(bar_positions[key], vals):
                label = value_fmt.format(pv)
                # Keep the number inside the bar when it is tall enough; otherwise
                # sit it just above the bar so short bars stay readable.
                if pv >= 0.12 * span:
                    ax.text(
                        px,
                        pv * 0.5,
                        label,
                        ha="center",
                        va="center",
                        rotation=90,
                        fontsize=in_fs,
                        color=_contrast_text_color(str(st["color"])),
                        zorder=4,
                    )
                else:
                    ax.text(
                        px,
                        pv + 0.02 * span,
                        label,
                        ha="center",
                        va="bottom",
                        fontsize=out_fs,
                        color=INK_COLOR,
                        zorder=4,
                    )
    if show_legend:
        add_top_legend(ax, ncol=legend_ncol or min(n_series, 4))
    return fig, ax


# ---------------------------------------------------------------------------
# 3. Multi-Series Line / Scaling Plot (cores, pipeline, ratio, payload sweep)
# ---------------------------------------------------------------------------
def plot_lines(
    x_values: Union[Sequence[float], Mapping[str, Sequence[float]]],
    series: Mapping[str, Sequence[float]],
    *,
    xlabel: str,
    ylabel: str,
    title: Optional[str] = None,
    yerr: Optional[Mapping[str, Sequence[float]]] = None,
    band: Optional[Mapping[str, Tuple[Sequence[float], Sequence[float]]]] = None,
    series_labels: Optional[Mapping[str, str]] = None,
    xticks: Optional[Sequence[float]] = None,
    xticklabels: Optional[Sequence[str]] = None,
    xtick_rotation: float = 0.0,
    xlog: bool = False,
    ylog: bool = False,
    xlim: Optional[Tuple[Optional[float], Optional[float]]] = None,
    ylim: Optional[Tuple[Optional[float], Optional[float]]] = None,
    show_legend: bool = True,
    legend_ncol: Optional[int] = None,
    layout: str = "quarter",
    ax: Optional[mpl.axes.Axes] = None,
) -> Tuple[mpl.figure.Figure, mpl.axes.Axes]:
    """Plot multi-series lines with distinct color + marker + linestyle encoding."""
    fig, ax, _ = _ensure_axes(ax, layout=layout)
    keys = list(series.keys())

    for idx, key in enumerate(keys):
        st = get_system_style(key, index=idx)
        xs = np.asarray(x_values[key] if isinstance(x_values, Mapping) else x_values, dtype=float)
        ys = np.asarray(series[key], dtype=float)
        label = (series_labels or {}).get(key, str(st["label"]))
        if yerr and key in yerr:
            ax.errorbar(
                xs,
                ys,
                yerr=np.asarray(yerr[key], dtype=float),
                label=label,
                color=st["color"],
                marker=st["marker"],
                linestyle=st["linestyle"],
                linewidth=st["linewidth"],
                markersize=4.5,
                markeredgecolor="white",
                markeredgewidth=0.5,
                elinewidth=0.8,
                capsize=2.0,
                zorder=st["zorder"],
            )
        else:
            ax.plot(
                xs,
                ys,
                label=label,
                color=st["color"],
                marker=st["marker"],
                linestyle=st["linestyle"],
                linewidth=st["linewidth"],
                markersize=4.5,
                markeredgecolor="white",
                markeredgewidth=0.5,
                zorder=st["zorder"],
            )
        if band and key in band:
            low, high = band[key]
            ax.fill_between(xs, low, high, color=st["color"], alpha=0.14, linewidth=0, zorder=1)

    if xticks is not None:
        ax.set_xticks(xticks)
        if xticklabels is not None:
            ax.set_xticklabels(xticklabels)
        if xtick_rotation:
            ax.tick_params(axis="x", labelrotation=xtick_rotation)
            for lab in ax.get_xticklabels():
                lab.set_ha("right" if xtick_rotation > 0 else "center")

    format_axes(
        ax,
        xlabel=xlabel,
        ylabel=ylabel,
        title=title,
        grid_axis="both",
        xlog=xlog,
        ylog=ylog,
        xlim=xlim,
        ylim=ylim,
    )
    if show_legend:
        add_top_legend(ax, ncol=legend_ncol or min(len(keys), 4))
    return fig, ax


# ---------------------------------------------------------------------------
# 4. Throughput-Latency Knee Curve (Classic Systems Pareto Plot)
# ---------------------------------------------------------------------------
def plot_throughput_latency(
    curves: Mapping[str, Tuple[Sequence[float], Sequence[float]]],
    *,
    xlabel: str = "Throughput (MOPS)",
    ylabel: str = "P99 Latency (us)",
    title: Optional[str] = None,
    sla_latency: Optional[float] = None,
    sla_label: str = "SLO",
    series_labels: Optional[Mapping[str, str]] = None,
    ylog: bool = False,
    xlim: Optional[Tuple[Optional[float], Optional[float]]] = None,
    ylim: Optional[Tuple[Optional[float], Optional[float]]] = None,
    show_legend: bool = True,
    legend_ncol: Optional[int] = None,
    layout: str = "quarter",
    ax: Optional[mpl.axes.Axes] = None,
) -> Tuple[mpl.figure.Figure, mpl.axes.Axes]:
    """Plot throughput vs. tail latency curves with optional SLO dashed threshold."""
    x_map = {k: v[0] for k, v in curves.items()}
    y_map = {k: v[1] for k, v in curves.items()}
    fig, ax = plot_lines(
        x_map,
        y_map,
        xlabel=xlabel,
        ylabel=ylabel,
        title=title,
        series_labels=series_labels,
        ylog=ylog,
        xlim=xlim,
        ylim=ylim,
        show_legend=show_legend,
        legend_ncol=legend_ncol,
        layout=layout,
        ax=ax,
    )
    if sla_latency is not None:
        ax.axhline(sla_latency, color=MUTED_TEXT_COLOR, linestyle="--", linewidth=0.9, zorder=2)
        xmin, xmax = ax.get_xlim()
        ax.text(
            xmin + (xmax - xmin) * 0.02,
            sla_latency,
            f" {sla_label}",
            va="bottom",
            ha="left",
            fontsize=10.0,
            color=MUTED_TEXT_COLOR,
        )
    return fig, ax


# ---------------------------------------------------------------------------
# 5. CDF / Tail-Latency CCDF Plot
# ---------------------------------------------------------------------------
def plot_cdf(
    samples: Mapping[str, Sequence[float]],
    *,
    xlabel: str = "Latency (us)",
    ylabel: Optional[str] = None,
    title: Optional[str] = None,
    mode: str = "cdf",
    series_labels: Optional[Mapping[str, str]] = None,
    xlog: bool = False,
    xlim: Optional[Tuple[Optional[float], Optional[float]]] = None,
    percentile_lines: Sequence[float] = (50.0, 99.0),
    show_legend: bool = True,
    legend_ncol: Optional[int] = None,
    layout: str = "quarter",
    ax: Optional[mpl.axes.Axes] = None,
) -> Tuple[mpl.figure.Figure, mpl.axes.Axes]:
    """Plot empirical CDF (0..100%) or complementary tail CCDF (log Y)."""
    fig, ax, _ = _ensure_axes(ax, layout=layout)
    mode = mode.lower()
    if mode not in ("cdf", "ccdf"):
        raise ValueError("mode must be 'cdf' or 'ccdf'")

    for idx, (key, vals) in enumerate(samples.items()):
        st = get_system_style(key, index=idx)
        arr = np.sort(np.asarray(vals, dtype=float))
        n = len(arr)
        if n == 0:
            continue
        probs = np.arange(1, n + 1, dtype=float) / n
        if mode == "cdf":
            ys = probs * 100.0
        else:
            ys = np.clip(1.0 - probs, 1.0 / (n * 10.0), 1.0)
        label = (series_labels or {}).get(key, str(st["label"]))
        ax.plot(
            arr,
            ys,
            label=label,
            color=st["color"],
            linestyle=st["linestyle"],
            linewidth=st["linewidth"],
            zorder=st["zorder"],
        )

    if mode == "cdf":
        for p in percentile_lines:
            ax.axhline(p, color=MUTED_TEXT_COLOR, linestyle=":", linewidth=0.65, alpha=0.8, zorder=1)
        default_ylabel = "CDF (%)"
        ylim = (0.0, 102.0)
        ylog = False
    else:
        default_ylabel = "CCDF (1 - CDF)"
        ylim = None
        ylog = True

    format_axes(
        ax,
        xlabel=xlabel,
        ylabel=ylabel or default_ylabel,
        title=title,
        grid_axis="both",
        xlog=xlog,
        ylog=ylog,
        xlim=xlim,
        ylim=ylim,
    )
    if show_legend:
        add_top_legend(ax, ncol=legend_ncol or min(len(samples), 4))
    return fig, ax


# ---------------------------------------------------------------------------
# 6. Stacked Breakdown Bar Chart (Latency / CPU Cycle Breakdown)
# ---------------------------------------------------------------------------
def plot_stacked_bar(
    categories: Sequence[str],
    components: Mapping[str, Sequence[float]],
    *,
    ylabel: str,
    xlabel: Optional[str] = None,
    title: Optional[str] = None,
    normalize_pct: bool = False,
    show_totals: bool = False,
    total_fmt: str = "{:.1f}",
    bar_width: float = 0.56,
    show_legend: bool = True,
    legend_ncol: Optional[int] = None,
    layout: str = "quarter",
    ax: Optional[mpl.axes.Axes] = None,
) -> Tuple[mpl.figure.Figure, mpl.axes.Axes]:
    """Plot an absolute or 100%-normalized stacked bar breakdown chart."""
    fig, ax, _ = _ensure_axes(ax, layout=layout)
    x = np.arange(len(categories), dtype=float)
    comp_names = list(components.keys())
    matrix = np.array([np.asarray(components[c], dtype=float) for c in comp_names])
    totals = np.sum(matrix, axis=0)

    if normalize_pct:
        safe_totals = np.where(totals > 0, totals, 1.0)
        matrix = (matrix / safe_totals) * 100.0

    bottom = np.zeros(len(categories), dtype=float)
    for idx, comp_name in enumerate(comp_names):
        st = get_system_style(comp_name, index=idx)
        vals = matrix[idx]
        ax.bar(
            x,
            vals,
            width=bar_width,
            bottom=bottom,
            label=comp_name,
            color=st["color"],
            hatch=st["hatch"],
            edgecolor=INK_COLOR,
            linewidth=0.6,
            zorder=3,
        )
        bottom = bottom + vals

    if show_totals and not normalize_pct:
        for xi, tot in zip(x, totals):
            ax.annotate(
                total_fmt.format(tot),
                xy=(xi, tot),
                xytext=(0, 2.5),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=10.0,
                color=INK_COLOR,
            )

    ylim = (0.0, 105.0) if normalize_pct else (0.0, float(np.max(bottom)) * (1.20 if show_totals else 1.12))
    ax.set_xticks(x)
    ax.set_xticklabels(categories)
    format_axes(ax, xlabel=xlabel, ylabel=ylabel, title=title, grid_axis="y", ylim=ylim)
    if show_legend:
        add_top_legend(ax, ncol=legend_ncol or min(len(comp_names), 4))
    return fig, ax


# ---------------------------------------------------------------------------
# 7. Latency Percentile Summary (P50 bar + P95/P99/P99.9 whiskers/markers)
# ---------------------------------------------------------------------------
def plot_latency_percentiles(
    systems: Sequence[str],
    p50: Sequence[float],
    *,
    p95: Optional[Sequence[float]] = None,
    p99: Optional[Sequence[float]] = None,
    p999: Optional[Sequence[float]] = None,
    ylabel: str = "Latency (us)",
    xlabel: Optional[str] = None,
    title: Optional[str] = None,
    labels: Optional[Sequence[str]] = None,
    ylog: bool = False,
    layout: str = "quarter",
    ax: Optional[mpl.axes.Axes] = None,
) -> Tuple[mpl.figure.Figure, mpl.axes.Axes]:
    """Plot P50 latency bars with P95/P99/P99.9 tail-latency stems and markers."""
    fig, ax, _ = _ensure_axes(ax, layout=layout)
    x = np.arange(len(systems), dtype=float)
    p50_arr = np.asarray(p50, dtype=float)
    display_labels = []
    max_val = float(np.max(p50_arr)) if len(p50_arr) else 1.0

    for idx, sys_name in enumerate(systems):
        st = get_system_style(sys_name, index=idx)
        display_labels.append(labels[idx] if labels is not None else str(st["label"]))
        ax.bar(
            x[idx],
            p50_arr[idx],
            width=0.48,
            color=st["color"],
            hatch=st["hatch"],
            edgecolor=INK_COLOR,
            linewidth=0.65,
            alpha=0.88,
            zorder=3,
        )

        # Draw tail stem from P50 to highest available percentile
        tail_top = p50_arr[idx]
        for arr in (p95, p99, p999):
            if arr is not None and arr[idx] is not None:
                tail_top = max(tail_top, float(arr[idx]))
        max_val = max(max_val, tail_top)
        if tail_top > p50_arr[idx]:
            ax.vlines(x[idx], p50_arr[idx], tail_top, color=INK_COLOR, linewidth=1.0, zorder=4)

    # Legend entries for tail markers (drawn once cleanly)
    if p95 is not None:
        ax.scatter(x, p95, marker="_", s=55, color=INK_COLOR, linewidths=1.3, label="P95", zorder=5)
    if p99 is not None:
        ax.scatter(x, p99, marker="o", s=22, facecolor="white", edgecolor=INK_COLOR, linewidths=1.0, label="P99", zorder=6)
    if p999 is not None:
        ax.scatter(x, p999, marker="^", s=24, facecolor=PALETTE["crimson"], edgecolor=INK_COLOR, linewidths=0.7, label="P99.9", zorder=7)

    # Dummy patch for P50 bar in legend
    p50_handle = mpl.patches.Patch(facecolor="#D0D7DE", edgecolor=INK_COLOR, linewidth=0.65, label="P50 (bar)")
    handles, leg_labels = ax.get_legend_handles_labels()
    handles = [p50_handle] + handles
    leg_labels = ["P50 (bar)"] + leg_labels

    ax.set_xticks(x)
    ax.set_xticklabels(display_labels)
    if title:
        # Place tail-marker legend cleanly inside top headroom so subplot titles stay aligned
        ylim = None if ylog else (0.0, max_val * 1.28)
        format_axes(ax, xlabel=xlabel, ylabel=ylabel, title=title, grid_axis="y", ylog=ylog, ylim=ylim)
        ax.legend(
            handles=handles,
            labels=leg_labels,
            loc="upper center",
            bbox_to_anchor=(0.5, 1.0),
            ncol=len(leg_labels),
            frameon=False,
            fontsize=10.0,
            columnspacing=0.65,
            handlelength=1.1,
            handletextpad=0.3,
        )
    else:
        ylim = None if ylog else (0.0, max_val * 1.16)
        format_axes(ax, xlabel=xlabel, ylabel=ylabel, title=title, grid_axis="y", ylog=ylog, ylim=ylim)
        add_top_legend(ax, handles=handles, labels=leg_labels, ncol=len(leg_labels))
    return fig, ax


# ---------------------------------------------------------------------------
# 8. 2D Sweep Heatmap (Perceptually Uniform, Grayscale Safe)
# ---------------------------------------------------------------------------
def plot_heatmap(
    matrix: Sequence[Sequence[float]],
    xlabels: Sequence[str],
    ylabels: Sequence[str],
    *,
    xlabel: Optional[str] = None,
    ylabel: Optional[str] = None,
    cbar_label: str = "",
    title: Optional[str] = None,
    cmap: str = "YlGnBu",
    annotate: bool = True,
    value_fmt: str = "{:.2f}",
    layout: str = "quarter_tall",
    ax: Optional[mpl.axes.Axes] = None,
) -> Tuple[mpl.figure.Figure, mpl.axes.Axes]:
    """Plot a 2D parameter-sweep heatmap with adaptive contrast cell annotations."""
    fig, ax, _ = _ensure_axes(ax, layout=layout)
    data = np.asarray(matrix, dtype=float)
    im = ax.imshow(data, cmap=cmap, aspect="auto")

    ax.set_xticks(np.arange(len(xlabels)))
    ax.set_yticks(np.arange(len(ylabels)))
    ax.set_xticklabels(xlabels)
    ax.set_yticklabels(ylabels)
    format_axes(ax, xlabel=xlabel, ylabel=ylabel, title=title, grid_axis="none")

    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cbar.ax.tick_params(labelsize=10.5)
    if cbar_label:
        cbar.set_label(cbar_label, fontsize=12.0)

    if annotate:
        vmin, vmax = float(np.nanmin(data)), float(np.nanmax(data))
        threshold = vmin + (vmax - vmin) * 0.55
        for i in range(data.shape[0]):
            for j in range(data.shape[1]):
                val = data[i, j]
                txt_color = "white" if val >= threshold else INK_COLOR
                ax.text(j, i, value_fmt.format(val), ha="center", va="center", fontsize=10.0, color=txt_color)

    return fig, ax
