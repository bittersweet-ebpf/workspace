"""Systems-conference publication plotting style and palette for Aegean experiments.

Targets ACM SIGPLAN / USENIX two-column proceedings (SOSP, OSDI, NSDI, ATC, EuroSys):
- Quarter-width default: 1.75 in, so four panels fit in one two-column row
- Single-column width: 3.33 in (240 pt)
- Double-column width: 7.00 in (504 pt)
- TrueType embedded PDF fonts (pdf.fonttype=42, never Type 3)
- Colorblind-safe and grayscale-distinguishable encoding (color + hatch / marker / linestyle)
"""

from __future__ import annotations

import os
from typing import Dict, Iterable, List, Optional, Sequence, Tuple, Union

import matplotlib as mpl
import matplotlib.font_manager as fm
import matplotlib.pyplot as plt

# ---------------------------------------------------------------------------
# Canonical Canvas Sizes (inches) for ACM SIGPLAN / USENIX 2-column 10pt
# ---------------------------------------------------------------------------
# ACM acmart textwidth is 505.89 pt ~= 7.00 in; one quarter-row panel is 1.75 in.
FIGURE_SIZES: Dict[str, Tuple[float, float]] = {
    "quarter": (1.58, 1.42),
    "quarter_tall": (1.58, 1.70),
    "1col": (3.33, 2.50),
    "1col_short": (3.33, 2.05),
    "1col_tall": (3.33, 3.10),
    "2col": (7.00, 2.60),
    "2col_short": (7.00, 2.20),
    "2col_tall": (7.00, 3.95),
}

LAYOUT_FONT_SCALE: Dict[str, float] = {
    "quarter": 0.68,
    "quarter_tall": 0.68,
    "1col": 1.0,
    "1col_short": 1.0,
    "1col_tall": 1.0,
    "2col": 1.0,
    "2col_short": 1.0,
    "2col_tall": 1.0,
}

DEFAULT_LAYOUT = "quarter"

# ---------------------------------------------------------------------------
# Canonical Systems-Paper Color Palette (Colorblind-Safe, High Print Contrast)
# ---------------------------------------------------------------------------
PALETTE: Dict[str, str] = {
    "crimson": "#C44B4F",  # Focal system (Aegean)
    "blue": "#4C78A8",     # Paper baseline (eBPF / BMC)
    "amber": "#D08A3A",    # Extended baseline (eBPF+kfunc)
    "slate": "#B7BFC7",    # Unmodified baseline (Vanilla)
    "green": "#5B8F71",    # Auxiliary / Hardware bound / Ideal
    "purple": "#7A6AA6",   # Ablation / Variant
    "cyan": "#4F8F9D",     # Extra series 1
    "sienna": "#A56B52",   # Extra series 2
}

INK_COLOR = "#1F2328"
GRID_COLOR = "#D0D7DE"
MUTED_TEXT_COLOR = "#4B5563"
FRAME_LINEWIDTH = 0.8
FRAME_PAD_INCHES = 0.04

SERIES_COLORS: List[str] = [
    PALETTE["crimson"],
    PALETTE["blue"],
    PALETTE["amber"],
    PALETTE["green"],
    PALETTE["purple"],
    PALETTE["slate"],
    PALETTE["cyan"],
    PALETTE["sienna"],
]

# Double-encoding primitives so plots remain legible in grayscale prints
HATCHES: List[str] = ["", "///", "\\\\\\", "xxx", "...", "+++", "---", "ooo"]
MARKERS: List[str] = ["D", "s", "^", "o", "v", "P", "X", "*"]
LINESTYLES: List[str] = ["-", "--", "-.", ":", (0, (5, 1)), (0, (3, 1, 1, 1))]

# Canonical system definitions across Aegean projects
SYSTEM_STYLES: Dict[str, Dict[str, object]] = {
    "vanilla": {
        "label": "Vanilla",
        "color": PALETTE["slate"],
        "hatch": "",
        "marker": "o",
        "linestyle": ":",
        "linewidth": 1.4,
        "zorder": 2,
    },
    "ebpf": {
        "label": "eBPF",
        "color": PALETTE["blue"],
        "hatch": "",
        "marker": "s",
        "linestyle": "--",
        "linewidth": 1.5,
        "zorder": 3,
    },
    "bmc": {
        "label": "BMC",
        "color": PALETTE["blue"],
        "hatch": "",
        "marker": "s",
        "linestyle": "--",
        "linewidth": 1.5,
        "zorder": 3,
    },
    "kfunc": {
        "label": "eBPF+kfunc",
        "color": PALETTE["amber"],
        "hatch": "\\\\\\",
        "marker": "^",
        "linestyle": "-.",
        "linewidth": 1.5,
        "zorder": 4,
    },
    "aegean": {
        "label": "LKM",
        "color": PALETTE["crimson"],
        "hatch": "",
        "marker": "D",
        "linestyle": "-",
        "linewidth": 1.8,
        "zorder": 5,
    },
    "aegean-tcp": {
        "label": "LKM",
        "color": PALETTE["crimson"],
        "hatch": "",
        "marker": "D",
        "linestyle": "-",
        "linewidth": 1.8,
        "zorder": 5,
    },
    "vanilla-ktls": {
        "label": "Vanilla-kTLS",
        "color": PALETTE["slate"],
        "hatch": "",
        "marker": "o",
        "linestyle": ":",
        "linewidth": 1.4,
        "zorder": 2,
    },
    "lkm-ktls": {
        "label": "LKM-kTLS",
        "color": PALETTE["crimson"],
        "hatch": "",
        "marker": "D",
        "linestyle": "-",
        "linewidth": 1.8,
        "zorder": 5,
    },
    "aegean-ktls": {
        "label": "LKM-kTLS",
        "color": PALETTE["crimson"],
        "hatch": "",
        "marker": "D",
        "linestyle": "-",
        "linewidth": 1.8,
        "zorder": 5,
    },
}

SYSTEM_ORDER: List[str] = [
    "vanilla",
    "vanilla-ktls",
    "ebpf",
    "bmc",
    "kfunc",
    "aegean",
    "aegean-tcp",
    "lkm-ktls",
    "aegean-ktls",
]

# Times New Roman first; Liberation Serif / Nimbus Roman are metric-compatible fallbacks.
SERIF_FONTS: List[str] = [
    "Times New Roman",
    "TimesNewRoman",
    "Nimbus Roman",
    "Liberation Serif",
    "TeX Gyre Termes",
    "STIXGeneral",
    "DejaVu Serif",
]

_TNR_FONT_FILES: Tuple[str, ...] = (
    os.path.expanduser("~/.local/share/fonts/times-new-roman/times.ttf"),
    os.path.expanduser("~/.local/share/fonts/times-new-roman/timesbd.ttf"),
    os.path.expanduser("~/.local/share/fonts/times-new-roman/timesi.ttf"),
    os.path.expanduser("~/.local/share/fonts/times-new-roman/timesbi.ttf"),
    "/usr/share/fonts/truetype/msttcorefonts/Times_New_Roman.ttf",
    "/usr/share/fonts/truetype/msttcorefonts/times.ttf",
)


def _register_times_new_roman() -> None:
    """Register Times New Roman TTFs with matplotlib when they are installed locally."""
    known = {os.path.abspath(f.fname) for f in fm.fontManager.ttflist}
    for path in _TNR_FONT_FILES:
        if os.path.isfile(path) and os.path.abspath(path) not in known:
            fm.fontManager.addfont(path)


def normalize_system_key(name: str) -> str:
    """Normalize a system identifier to its canonical lowercase key."""
    return str(name).strip().lower()


def sort_systems(names: Iterable[str]) -> List[str]:
    """Sort system identifiers in canonical baseline -> focal order."""
    order_map = {k: i for i, k in enumerate(SYSTEM_ORDER)}
    return sorted(names, key=lambda n: (order_map.get(normalize_system_key(n), 99), str(n)))


def get_system_style(name: str, index: int = 0) -> Dict[str, object]:
    """Return visual style attributes for a known system or fallback series index."""
    key = normalize_system_key(name)
    if key in SYSTEM_STYLES:
        return dict(SYSTEM_STYLES[key])
    return {
        "label": str(name),
        "color": SERIES_COLORS[index % len(SERIES_COLORS)],
        "hatch": HATCHES[index % len(HATCHES)],
        "marker": MARKERS[index % len(MARKERS)],
        "linestyle": LINESTYLES[index % len(LINESTYLES)],
        "linewidth": 1.5,
        "zorder": 3 + (index % 3),
    }


def apply_systems_style(usetex: bool = False, font_scale: float = 1.0) -> None:
    """Configure matplotlib rcParams for top systems-venue camera-ready plots."""
    s = float(font_scale)
    _register_times_new_roman()
    mpl.rcParams.update(
        {
            # Font embedding: Type 42 (TrueType) required by ACM/USENIX PDF checks
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "text.usetex": usetex,
            "font.family": "serif",
            "font.serif": list(SERIF_FONTS),
            "mathtext.fontset": "stix",
            "font.size": 11.0 * s,
            "axes.titlesize": 12.0 * s,
            "axes.titleweight": "normal",
            "axes.titlepad": 5.0,
            "axes.labelsize": 12.0 * s,
            "axes.labelcolor": INK_COLOR,
            "axes.labelpad": 3.0,
            "axes.edgecolor": INK_COLOR,
            "axes.linewidth": FRAME_LINEWIDTH,
            "axes.spines.top": True,
            "axes.spines.right": True,
            "axes.spines.bottom": True,
            "axes.spines.left": True,
            "axes.axisbelow": True,
            "axes.prop_cycle": mpl.cycler(color=SERIES_COLORS),
            # Grid
            "axes.grid": True,
            "axes.grid.axis": "y",
            "grid.color": GRID_COLOR,
            "grid.linestyle": "--",
            "grid.linewidth": 0.5,
            "grid.alpha": 0.85,
            # Ticks
            "xtick.labelsize": 11.0 * s,
            "ytick.labelsize": 11.0 * s,
            "xtick.color": INK_COLOR,
            "ytick.color": INK_COLOR,
            "xtick.direction": "out",
            "ytick.direction": "out",
            "xtick.major.size": 3.0,
            "ytick.major.size": 3.0,
            "xtick.major.width": 0.7,
            "ytick.major.width": 0.7,
            "xtick.minor.size": 1.8,
            "ytick.minor.size": 1.8,
            "xtick.minor.width": 0.5,
            "ytick.minor.width": 0.5,
            # Legend
            "legend.fontsize": 11.0 * s,
            "legend.frameon": False,
            "legend.handlelength": 1.2,
            "legend.handleheight": 0.70,
            "legend.handletextpad": 0.3,
            "legend.columnspacing": 0.6,
            "legend.borderaxespad": 0.3,
            "legend.borderpad": 0.2,
            # Lines / patches / hatches
            "lines.linewidth": 1.5,
            "lines.markersize": 4.2,
            "patch.linewidth": 0.65,
            "patch.edgecolor": INK_COLOR,
            "hatch.linewidth": 0.55,
            "errorbar.capsize": 2.2,
            # Export
            "figure.dpi": 150,
            "savefig.dpi": 300,
            "savefig.bbox": "tight",
            "savefig.pad_inches": FRAME_PAD_INCHES,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "savefig.facecolor": "white",
        }
    )


def create_figure(
    layout: str = DEFAULT_LAYOUT,
    nrows: int = 1,
    ncols: int = 1,
    figsize: Optional[Tuple[float, float]] = None,
    font_scale: float = 1.0,
    usetex: bool = False,
    **subplot_kw,
):
    """Create a styled matplotlib figure and axes matching conference column widths."""
    if figsize is None:
        if layout not in FIGURE_SIZES:
            raise ValueError(
                f"Unknown layout '{layout}'. Valid options: {sorted(FIGURE_SIZES)}"
            )
        figsize = FIGURE_SIZES[layout]
    scale = float(font_scale) * float(LAYOUT_FONT_SCALE.get(layout, 1.0))
    apply_systems_style(usetex=usetex, font_scale=scale)
    fig, axes = plt.subplots(nrows=nrows, ncols=ncols, figsize=figsize, **subplot_kw)
    return fig, axes


def apply_full_frame(ax: mpl.axes.Axes) -> mpl.axes.Axes:
    """Show thin closed spines on all four sides of an axes."""
    for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_color(INK_COLOR)
        spine.set_linewidth(FRAME_LINEWIDTH)
    return ax


def format_axes(
    ax: mpl.axes.Axes,
    xlabel: Optional[str] = None,
    ylabel: Optional[str] = None,
    title: Optional[str] = None,
    grid_axis: Optional[str] = "y",
    xlog: bool = False,
    ylog: bool = False,
    xlim: Optional[Tuple[Optional[float], Optional[float]]] = None,
    ylim: Optional[Tuple[Optional[float], Optional[float]]] = None,
    hide_top_right: bool = False,
) -> mpl.axes.Axes:
    """Apply consistent axis formatting, labels, scales, and gridlines."""
    if xlabel is not None:
        ax.set_xlabel(xlabel)
    if ylabel is not None:
        ax.set_ylabel(ylabel)
    if title is not None:
        ax.set_title(title)

    apply_full_frame(ax)

    if grid_axis is None or grid_axis == "none":
        ax.grid(False)
    else:
        ax.grid(True, axis=grid_axis, linestyle="--", linewidth=0.5, color=GRID_COLOR, alpha=0.85)
        ax.set_axisbelow(True)

    if xlog:
        ax.set_xscale("log")
    if ylog:
        ax.set_yscale("log")
    if xlim is not None:
        ax.set_xlim(*xlim)
    if ylim is not None:
        ax.set_ylim(*ylim)
    return ax


def add_top_legend(
    target: Union[mpl.figure.Figure, mpl.axes.Axes],
    handles: Optional[Sequence] = None,
    labels: Optional[Sequence[str]] = None,
    ncol: Optional[int] = None,
    y: Optional[float] = None,
    **legend_kw,
):
    """Place a clean frameless horizontal legend centered above an axis or figure."""
    if isinstance(target, mpl.figure.Figure):
        if handles is None or labels is None:
            h_all, l_all = [], []
            seen = set()
            for ax in target.axes:
                hs, ls = ax.get_legend_handles_labels()
                for h, l in zip(hs, ls):
                    if l not in seen:
                        seen.add(l)
                        h_all.append(h)
                        l_all.append(l)
            handles = h_all if handles is None else handles
            labels = l_all if labels is None else labels
        n = ncol if ncol is not None else max(1, len(labels))
        y_pos = 1.02 if y is None else y
        return target.legend(
            handles,
            labels,
            loc="lower center",
            bbox_to_anchor=(0.5, y_pos),
            ncol=n,
            frameon=False,
            **legend_kw,
        )

    if handles is None or labels is None:
        h_ax, l_ax = target.get_legend_handles_labels()
        handles = h_ax if handles is None else handles
        labels = l_ax if labels is None else labels
    n = ncol if ncol is not None else max(1, len(labels))
    # Avoid colliding with an axis title when both title and top legend exist
    if y is None:
        y_pos = 1.14 if target.get_title() else 1.02
    else:
        y_pos = y
    return target.legend(
        handles,
        labels,
        loc="lower center",
        bbox_to_anchor=(0.5, y_pos),
        ncol=n,
        frameon=False,
        **legend_kw,
    )


def annotate_speedup(
    ax: mpl.axes.Axes,
    x: float,
    y: float,
    speedup: float,
    offset_pts: float = 3.0,
    color: Optional[str] = None,
    fmt: str = "{:.2f}x",
    weight: str = "bold",
) -> None:
    """Annotate a bar or point with a compact speedup callout (e.g., 1.94x)."""
    ax.annotate(
        fmt.format(speedup),
        xy=(x, y),
        xytext=(0, offset_pts),
        textcoords="offset points",
        ha="center",
        va="bottom",
        fontsize=10.0,
        fontweight=weight,
        color=color or PALETTE["crimson"],
    )


def save_figure(
    fig: mpl.figure.Figure,
    out_path_stem: str,
    formats: Sequence[str] = ("pdf", "png"),
    dpi: int = 300,
    close: bool = True,
) -> List[str]:
    """Save figure to vector PDF and high-DPI PNG (creates parent directories)."""
    stem = str(out_path_stem)
    for ext in (".pdf", ".png", ".svg", ".eps"):
        if stem.lower().endswith(ext):
            stem = stem[: -len(ext)]
            break
    parent = os.path.dirname(os.path.abspath(stem))
    if parent:
        os.makedirs(parent, exist_ok=True)

    for ax in fig.axes:
        # Skip colorbar axes; they already have their own frame.
        if getattr(ax, "get_label", lambda: "")() == "<colorbar>":
            continue
        apply_full_frame(ax)

    written: List[str] = []
    for fmt in formats:
        path = f"{stem}.{fmt}"
        save_kw = {"bbox_inches": "tight", "pad_inches": FRAME_PAD_INCHES}
        if fmt.lower() in ("png", "jpg", "jpeg", "tiff"):
            save_kw["dpi"] = dpi
        fig.savefig(path, **save_kw)
        written.append(path)

    if close:
        plt.close(fig)
    return written
