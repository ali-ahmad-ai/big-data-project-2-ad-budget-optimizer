"""Draw the charts from the CSV files in results/."""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

from generate_data import HERE

BLUE, ORANGE, AQUA, INK, GREY = "#257de0", "#f47230", "#00b894", "#191919", "#666666"
plt.rcParams.update({"font.size": 11, "text.color": INK, "axes.edgecolor": "#cccccc",
                     "xtick.color": GREY, "ytick.color": INK, "axes.labelcolor": GREY,
                     "axes.spines.top": False, "axes.spines.right": False})


def res(name, **kw):
    return pd.read_csv(os.path.join(HERE, "results", name), **kw)


def save(fig, name):
    fig.savefig(os.path.join(HERE, "charts", name), dpi=170, bbox_inches="tight")
    plt.close(fig)


def bars(ax, s, fmt, title):
    s = s.sort_values()
    b = ax.barh(s.index, s.values, color=BLUE, height=0.55)
    ax.bar_label(b, [fmt.format(v) for v in s.values], padding=4, color=INK)
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold")
    ax.set_xticks([])
    ax.spines[["bottom"]].set_visible(False)
    ax.tick_params(length=0)
    ax.margins(x=0.18)


p = res("kpi_platform.csv", index_col=0)
fig, axs = plt.subplots(2, 2, figsize=(9, 5.6))
bars(axs[0, 0], p.ROAS, "{:.2f}", "ROAS (revenue per rupee spent)")
bars(axs[0, 1], p.CPA, "Rs. {:,.0f}", "CPA (lower is better)")
bars(axs[1, 0], p["CVR_%"], "{:.2f}%", "Conversion rate")
bars(axs[1, 1], p["CTR_%"], "{:.2f}%", "CTR")
fig.tight_layout(h_pad=2, w_pad=2)
save(fig, "platform_kpis.png")

fig, ax = plt.subplots(figsize=(8, 3.6))
bars(ax, res("kpi_campaign.csv", index_col=0).ROAS, "{:.2f}", "ROAS by campaign")
save(fig, "campaign_roas.png")

r = res("recommendation.csv", index_col=0)
fig, ax = plt.subplots(figsize=(8, 3.8))
o = r.iloc[::-1]
y = np.arange(len(o))
for shift, col, color, label in [(0.2, "share_%", BLUE, "Recommended"),
                                 (-0.2, "old_share_%", "#b5b5b5", "Old spending")]:
    h = ax.barh(y + shift, o[col], height=0.36, color=color, label=label)
    ax.bar_label(h, [f"{v:.0f}%" for v in o[col]], padding=4)
ax.set_yticks(y, o.index)
ax.set_xticks([])
ax.spines["bottom"].set_visible(False)
ax.tick_params(length=0)
ax.legend(frameon=False, loc="lower right")
ax.set_title("Share of budget by platform", loc="left", fontsize=12, fontweight="bold")
save(fig, "recommendation.png")

# response curves, one small panel per platform
w = res("weekly.csv")
fig, axs = plt.subplots(1, 5, figsize=(11, 2.9))
for ax, n in zip(axs, r.index):
    d = w[w.platform == n]
    ax.scatter(d.spend / 1e3, d.revenue / 1e3, s=12, color="#9dc8f7")
    x = np.linspace(d.spend.min(), d.spend.max(), 100)
    ax.plot(x / 1e3, r.a[n] * x ** r.b[n] / 1e3, color=BLUE, lw=2)
    ax.set_title(n, fontsize=11, fontweight="bold", loc="left")
    ax.set_xlim(left=0)
    ax.set_ylim(bottom=0)
    ax.tick_params(labelsize=8)
    ax.locator_params(nbins=4)
axs[0].set_ylabel("Weekly revenue, Rs. thousand", fontsize=9)
axs[2].set_xlabel("Weekly spend, Rs. thousand", fontsize=9)
fig.tight_layout()
save(fig, "response_curves.png")

# platform x campaign
h = res("kpi_platform_campaign.csv").pivot(index="campaign", columns="platform", values="ROAS")
h = h.loc[res("kpi_campaign.csv").campaign, res("kpi_platform.csv").platform]
fig, ax = plt.subplots(figsize=(8, 4.2))
cmap = LinearSegmentedColormap.from_list("b", ["#eaf3fe", "#84b9f3", "#1757ac"])
ax.imshow(h, cmap=cmap, aspect="auto")
mid = (h.min().min() + h.max().max()) / 2
for i in range(h.shape[0]):
    for j in range(h.shape[1]):
        v = h.iat[i, j]
        ax.text(j, i, f"{v:.2f}", ha="center", va="center", color="white" if v > mid * 1.1 else INK)
ax.set_xticks(range(h.shape[1]), h.columns)
ax.set_yticks(range(h.shape[0]), h.index)
ax.set_xticks(np.arange(.5, h.shape[1] - 1), minor=True)
ax.set_yticks(np.arange(.5, h.shape[0] - 1), minor=True)
ax.grid(which="minor", color="white", lw=2)
ax.tick_params(which="both", length=0)
ax.spines[:].set_visible(False)
ax.set_title("ROAS by campaign and platform", loc="left", fontsize=12, fontweight="bold")
save(fig, "campaign_platform.png")

m = res("kpi_month.csv", index_col=0)
fig, ax = plt.subplots(figsize=(8, 3))
names = pd.to_datetime(m.index + "-01").strftime("%b")
ax.plot(names, m.ROAS, color=BLUE, lw=2, marker="o", ms=7)
for x in (m.ROAS.argmax(), m.ROAS.argmin()):
    ax.annotate(f"{m.ROAS.iloc[x]:.2f}", (x, m.ROAS.iloc[x]), xytext=(0, 9),
                textcoords="offset points", ha="center")
ax.set_ylim(0, m.ROAS.max() * 1.25)
ax.grid(axis="y", color="#eeeeee")
ax.set_title("ROAS by month, 2025", loc="left", fontsize=12, fontweight="bold")
save(fig, "month_roas.png")

b = res("benchmark.csv")
fig, ax = plt.subplots(figsize=(8, 4))
for name, color, mark in [("Pandas", BLUE, "o"), ("MapReduce", ORANGE, "s"),
                          ("Spark", AQUA, "^")]:
    d = b[b.engine == name]
    if len(d):
        ax.plot(d.rows, d.seconds, color=color, marker=mark, ms=8, lw=2, label=name)
        ax.annotate(f"{d.seconds.iloc[-1]:.1f} s", (d.rows.iloc[-1], d.seconds.iloc[-1]),
                    xytext=(9, -4), textcoords="offset points")
ax.set(xscale="log", yscale="log", xlabel="Rows (log scale)", ylabel="Seconds (log scale)")
sizes = sorted(b.rows.unique())
ax.set_xticks(sizes, [f"{x:,}" for x in sizes])
ax.minorticks_off()
ax.set_xlim(right=sizes[-1] * 1.9)
ax.grid(axis="y", color="#eeeeee")
ax.set_axisbelow(True)
ax.set_title("Time to read and total the data", loc="left", fontsize=12, fontweight="bold")
ax.legend(frameon=False)
save(fig, "benchmark.png")
print("Charts saved.")
