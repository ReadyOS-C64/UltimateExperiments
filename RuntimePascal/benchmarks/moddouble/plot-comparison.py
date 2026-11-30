from pathlib import Path
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from matplotlib.ticker import FixedLocator, NullLocator

folder = Path(__file__).resolve().parent
data = json.loads((folder / "results.json").read_text())
rows = {row["variant"]: row for row in data["results"]}

background = "#F8F7F4"
row_fill = "#EFEEEA"
ink = "#191F2E"
muted = "#505967"
grid = "#D9D8D5"
categories = [
    ("oscar", "Oscar64"),
    ("asm", "Runtime Pascal\nAssembly"),
    ("trse", "TRSE"),
    ("cc65", "cc65"),
    ("pas", "Runtime Pascal"),
    ("basic", "BASIC V2"),
]
series = [
    ("Inline", "inline", "#3558CA", "o", 0.27),
    ("Local call", "local", "#B75226", "D", 0),
    ("Separate source or DLL", "cross", "#087A6B", "s", -0.27),
]

plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": ink})
fig = plt.figure(figsize=(14, 8.6), facecolor=background)
time_box = (0.233, 0.220, 0.37, 0.525)
size_box = (0.667, 0.220, 0.280, 0.525)
ax_time = fig.add_axes(time_box, facecolor="none")
ax_size = fig.add_axes(size_box, facecolor="none", sharey=ax_time)
row_height = time_box[3] / len(categories)

fig.text(0.042, 0.929, "C64 benchmark", size=35, weight="bold", va="top")
fig.text(0.044, 0.851, f"{data['iterations']:,} modular-doubling updates  ·  VICE PAL at 100%  ·  Warp off",
         size=14.2, color=muted, va="top")

legend = [
    Line2D([], [], marker=marker, linestyle="none", color=color, markersize=8, label=label)
    for label, _, color, marker, _ in series
]
fig.legend(handles=legend, loc="upper left", bbox_to_anchor=(0.039, 0.818), ncol=3, frameon=False,
           fontsize=12.2, borderaxespad=0.2, handletextpad=0.32, columnspacing=1.5)

fig.text(time_box[0], 0.750, "Processing time", size=16, weight="bold", va="bottom")
fig.text(time_box[0] + 0.158, 0.752, "seconds · log scale", size=10.3, color=muted, va="bottom")
fig.text(size_box[0], 0.750, "File size", size=16, weight="bold", va="bottom")
fig.text(size_box[0] + 0.088, 0.752, "bytes", size=10.3, color=muted, va="bottom")

for i, (tool, label) in enumerate(categories):
    y = len(categories) - 1 - i
    band = time_box[1] + y * row_height
    if i % 2 == 0:
        fig.add_artist(Rectangle((0.034, band), 0.928, row_height,
                                 transform=fig.transFigure, facecolor=row_fill,
                                 edgecolor="none", zorder=-1))
    fig.text(0.048, band + row_height * 0.5, label, size=13, weight="bold",
             linespacing=1.15, va="center")
    for _, mode, color, marker, offset in series:
        basic_alias = {"inline": "inline", "local": "gosub", "cross": "goto"}
        key = basic_alias[mode] if tool == "basic" else mode
        result = rows[f"{tool}-{key}"]
        seconds = result["pal_seconds"]
        size = result.get("prg_bytes", result.get("rpd_bytes"))
        ax_time.scatter(seconds, y + offset, c=color, marker=marker, s=48, zorder=4, linewidths=0)
        note = f"  {key.upper()}" if tool == "basic" and key != "inline" else ""
        ax_time.annotate(f"{seconds:.3f}{note}", (seconds, y + offset),
                         xytext=(7, 0), textcoords="offset points", va="center",
                         fontsize=10.8, fontweight="normal", zorder=5, clip_on=False)
        ax_size.barh(y + offset, size, height=0.145, color=color, zorder=3)
        ax_size.annotate(f"{size:,}", (size, y + offset), xytext=(6, 0),
                         textcoords="offset points", va="center", fontsize=10.8)

time_ticks = [0.2, 0.5, 1, 2, 5, 10, 20, 50]
ax_time.set_xscale("log")
ax_time.set_xlim(0.17, 90)
ax_time.xaxis.set_major_locator(FixedLocator(time_ticks))
ax_time.xaxis.set_minor_locator(NullLocator())
ax_time.set_xticklabels([f"{tick:g}" for tick in time_ticks])
ax_size.set_xlim(0, 975)
ax_size.set_xticks([0, 200, 400, 600, 800])

for axis in (ax_time, ax_size):
    axis.set_ylim(-0.5, len(categories) - 0.5)
    axis.set_yticks([])
    axis.tick_params(axis="x", length=0, pad=7, colors=muted, labelsize=10.8)
    axis.set_axisbelow(True)
    axis.grid(axis="x", color=grid, linewidth=0.75)
    for spine in axis.spines.values():
        spine.set_visible(False)
    axis.axhline(-0.5, color=grid, linewidth=0.85, clip_on=False)

fig.add_artist(Line2D([0.044, 0.954], [0.156, 0.156], color=grid, linewidth=0.9,
                      transform=fig.transFigure))
fig.text(0.045, 0.127, "Timing excludes screen output. All runs returned $2931.",
         size=11, color=muted, va="center", parse_math=False)
fig.text(0.045, 0.096, "Runtime Pascal sizes count saved DLLs, including both files for cross-DLL calls. The shared host is 50,669 B.",
         size=10.5, color=muted, va="center")
fig.text(0.045, 0.066, "cc65 uses static locals. BASIC GOSUB and GOTO stay in one program.",
         size=10.5, color=muted, va="center")

fig.savefig(folder / "c64-benchmark-comparison.png", dpi=180, facecolor=background)
