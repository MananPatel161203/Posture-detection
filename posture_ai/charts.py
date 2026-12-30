"""Matplotlib figures independent of Tk for headless validation."""
import math
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator, PercentFormatter
from .theme import PALETTES


def bucket_label(bucket, grouping):
    if grouping == "month":
        return bucket.start.strftime("%b %Y")
    return bucket.start.strftime("%m/%d")


def build_figure(data, theme="Dark"):
    p = PALETTES[theme]
    fig = Figure(figsize=(10, 5.2), dpi=100, layout="constrained", facecolor=p["panel"])
    ax1, ax2 = fig.subplots(2, 1)
    x = list(range(len(data.buckets)))
    labels = [bucket_label(b, data.grouping) for b in data.buckets]
    stride = max(1, math.ceil(len(x) / 9))
    ticks = x[::stride]
    if x and x[-1] not in ticks and len(x) > 1 and x[-1] - ticks[-1] >= stride / 2:
        ticks.append(x[-1])
    for ax in (ax1, ax2):
        ax.set_facecolor(p["panel"])
        ax.tick_params(colors=p["muted"], labelsize=8, length=0)
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.grid(axis="y", color=p["grid"], linewidth=.7, alpha=.8)
        ax.set_axisbelow(True)
        ax.set_xticks(ticks, [labels[i] for i in ticks])
        ax.set_xlim(-.6, max(.6, len(x) - .4))
        ax.margins(y=.1)

    def title(ax, text):
        ax.set_title(text, loc="left", color=p["text"], fontsize=11, fontweight="bold", pad=12)

    def legend(ax, ncol=2):
        leg = ax.legend(loc="upper right", frameon=False, fontsize=8, ncol=ncol,
                        labelcolor=p["text"], handlelength=1.4, columnspacing=1)
        return leg

    title(ax1, "Posture score and classification coverage")
    ax1.set_ylim(0, 118)
    ax1.set_yticks([0, 25, 50, 75, 100])
    ax1.yaxis.set_major_formatter(PercentFormatter(100))
    if data.totals.classified_ms or data.totals.elapsed_ms > data.totals.excluded_ms:
        scores = [b.totals.score_pct if b.totals.score_pct is not None else math.nan for b in data.buckets]
        coverage = [b.totals.coverage_pct if b.totals.coverage_pct is not None else math.nan for b in data.buckets]
        markers = "o" if len(x) <= 90 else None
        ax1.plot(x, scores, color=p["upright"], linewidth=2.1, marker=markers, markersize=3.5, label="Score")
        ax1.plot(x, coverage, color=p["coverage"], linestyle="--", linewidth=1.6,
                 marker=markers, markersize=3, label="Coverage")
        legend(ax1)
    else:
        ax1.text(.5, .47, "No classifiable history in this range", transform=ax1.transAxes,
                 ha="center", va="center", color=p["muted"], fontsize=10)

    title(ax2, "Recorded duration by posture state")
    ax2.set_ylabel("Minutes", color=p["muted"], fontsize=9)
    ax2.yaxis.set_major_locator(MaxNLocator(nbins=4, min_n_ticks=2))
    if data.totals.elapsed_ms:
        base = [0.] * len(x)
        for field, label, key in (("upright_ms","Upright","upright"), ("slouch_ms","Slouch","slouch"),
                                  ("unknown_ms","Unknown","unknown"), ("excluded_ms","Excluded","excluded")):
            values = [getattr(bucket.totals, field) / 60000 for bucket in data.buckets]
            ax2.bar(x, values, bottom=base, label=label, color=p[key], width=.68, linewidth=0)
            base = [a+b for a,b in zip(base, values)]
        ax2.set_ylim(0, max(.05, max(base)*1.35))
        legend(ax2, ncol=4)
    else:
        ax2.set_ylim(0, 1)
        ax2.text(.5, .47, "Complete a camera session to see duration trends", transform=ax2.transAxes,
                 ha="center", va="center", color=p["muted"], fontsize=10)
    return fig
