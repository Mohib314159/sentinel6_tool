"""Two static charts for the bundle folder. The website draws its own from the same numbers."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
SIDE = {"a": "#2a78d6", "b": "#eb6834"}


def draw(bundle: Mapping, folder: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    folder.mkdir(parents=True, exist_ok=True)
    style = {
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": MUTED,
        "axes.labelcolor": INK,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "axes.grid": True,
        "grid.color": GRID,
        "font.size": 10,
        "svg.hashsalt": "s6",
    }
    save = {"dpi": 160, "metadata": {"Software": None}}
    with plt.rc_context(style):
        _shift(bundle, plt, folder / "shift_by_sea_state.png", save)
        _averaging(bundle, plt, folder / "averaging.png", save)


def _shift(bundle, plt, path, save) -> None:
    bands = [b for b in bundle["observed"]["bands"] if b["shift_cm"]["mean"] is not None]
    fig, ax = plt.subplots(figsize=(6.4, 3.8), layout="constrained")
    for i, b in enumerate(bands):
        s = b["shift_cm"]
        ax.plot([i] * len(s["per_pass"]), list(s["per_pass"].values()), "o", ms=4, color=GRID)
        if s["low"] is not None:
            ax.plot([i, i], [s["low"], s["high"]], color=INK, lw=2)
        ax.plot(i, s["mean"], "o", ms=8, color=MUTED if b["weak"] else INK)
    names = [f"{b['label']}\n{b['n_passes']} passes" for b in bands]
    ax.set_xticks(range(len(bands)), names)
    ax.axhline(0, color=MUTED, lw=1)
    ax.set(xlabel="Significant wave height", ylabel="Range of B minus range of A (cm)")
    ax.set_title("Observed: processing difference by sea state", loc="left", color=INK)
    fig.savefig(path, **save)
    plt.close(fig)


def _averaging(bundle, plt, path, save) -> None:
    bands = [b for b in bundle["observed"]["bands"] if b["primary"] and "curves" in b]
    km = [r["km"] for r in bundle["observed"]["decision"]["by_length"]]
    fig, axes = plt.subplots(
        1, max(len(bands), 1), figsize=(11, 3.8), sharey=True, layout="constrained", squeeze=False
    )
    for ax, b in zip(axes[0], bands, strict=False):
        for side in ("a", "b"):
            c = b["curves"][side]
            ax.loglog(km, c["independent"], ":", color=SIDE[side])
            ax.loglog(km, c["correlated"], "-", color=SIDE[side], label=side.upper())
            ax.loglog(km, c["measured"], "o", ms=5, color=SIDE[side])
        ax.set_title(b["label"], loc="left", color=INK)
        ax.set_xlabel("Averaging distance (km)")
    axes[0][0].set_ylabel("Scatter of the average (cm)")
    if bands:
        axes[0][0].legend(frameon=False)
    fig.suptitle("Dots measured, solid with correlation, dotted if neighbours were unrelated")
    fig.savefig(path, **save)
    plt.close(fig)
