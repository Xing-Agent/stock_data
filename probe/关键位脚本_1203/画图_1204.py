"""给 Lin 看的图：脚本挑的那一段、回撤各档、等待区、止损、目标。只读到 2021-12-31。"""
import csv, sys, copy, importlib.util
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
for f in font_manager.findSystemFonts():
    if "NotoSansCJK" in f or "NotoSerifCJK" in f:
        font_manager.fontManager.addfont(f)
plt.rcParams["font.family"] = ["Noto Sans CJK SC", "Noto Sans CJK JP", "sans-serif"]
plt.rcParams["axes.unicode_minus"] = False
spec = importlib.util.spec_from_file_location("kl", "key_levels.py"); kl = importlib.util.module_from_spec(spec); spec.loader.exec_module(kl)
rows = [r for r in csv.DictReader(open(sys.argv[1], encoding="utf-8-sig")) if "2018-01-01" <= r["date"] <= "2021-12-31"]
bars = [{"date": r["date"], **{k: float(r[k]) for k in ("open", "high", "low", "close", "volume")}} for r in rows]
dates = [b["date"] for b in bars]
for d in sys.argv[2:]:
    o = kl.main({"market": {"bars": copy.deepcopy(bars), "actions": []}}, {"as_of": d, "side": "long"})
    p = o["计划"]["long"]
    t = max(i for i, x in enumerate(dates) if x <= d)
    si, ei = dates.index(p["用的这一段"]["起点"]["日期"]), dates.index(p["用的这一段"]["终点"]["日期"])
    lo, hi = max(0, si - 45), min(len(bars), t + 46)
    fig, ax = plt.subplots(figsize=(10.8, 9), dpi=200)
    for i in range(lo, hi):
        b = bars[i]; up = b["close"] >= b["open"]; a = 1.0 if i <= t else 0.28
        c = "#1a9a7f" if up else "#d0503f"
        ax.plot([i, i], [b["low"], b["high"]], color=c, lw=0.9, alpha=a)
        ax.add_patch(plt.Rectangle((i - 0.32, min(b["open"], b["close"])), 0.64, max(abs(b["close"] - b["open"]), 0.05), color=c, alpha=a, lw=0))
    sv, ev = p["用的这一段"]["起点"]["价位"], p["用的这一段"]["终点"]["价位"]
    ax.plot([si, ei], [sv, ev], color="#2456a6", lw=2.6, zorder=5)
    ax.scatter([si, ei], [sv, ev], color="#2456a6", s=70, zorder=6)
    ax.annotate(f"起点 {dates[si][5:]}\n{sv}", (si, sv), xytext=(0, -34), textcoords="offset points", ha="center", fontsize=12, color="#2456a6", fontweight="bold")
    ax.annotate(f"终点 {dates[ei][5:]}\n{ev}", (ei, ev), xytext=(0, 12), textcoords="offset points", ha="center", fontsize=12, color="#2456a6", fontweight="bold")
    z = p["等待区"]; near, far = z["近的一头"], z["远的一头（0.618，底线）"]
    ax.add_patch(plt.Rectangle((lo - 1, far), hi - lo + 1, near - far, color="#f2b233", alpha=0.22, lw=0))
    right = hi + 1
    for k, v in p["回撤档位"].items():
        ax.hlines(v, lo - 1, hi, color="#8a8f98", lw=0.8, ls=(0, (4, 4)))
        ax.text(right, v, f"回撤 {k}  {v}", va="center", fontsize=11, color="#555b66")
    ax.hlines(p["暂定止损"], lo - 1, hi, color="#c0392b", lw=1.8); ax.text(right, p["暂定止损"], f"暂定止损 {p['暂定止损']}", va="center", fontsize=12, color="#c0392b", fontweight="bold")
    ax.hlines(ev, lo - 1, hi, color="#1a7f5a", lw=1.8); ax.text(right, ev, f"第一目标 {ev}", va="center", fontsize=12, color="#1a7f5a", fontweight="bold")
    ax.text(lo + 1, (near + far) / 2, f"等待区 {near} ~ {far}", va="center", fontsize=13, color="#8a5a00", fontweight="bold")
    ax.axvline(t + 0.5, color="#333", lw=1.2, ls=":")
    ax.text(t + 0.5, ax.get_ylim()[0], f" 今天 {d}，收盘 {o['最新收盘']}\n 右边颜色淡的是之后真实走出来的", fontsize=11, va="bottom", ha="left", color="#333")
    ticks = [i for i in range(lo, hi) if i == lo or dates[i][5:7] != dates[i - 1][5:7]]
    ax.set_xticks(ticks); ax.set_xticklabels([dates[i][:7] for i in ticks], fontsize=10)
    ax.set_xlim(lo - 1, hi + 22); ax.grid(axis="y", color="#e6e8eb", lw=0.6); ax.set_axisbelow(True)
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    ax.set_title(f"QQQ 日线 · 假设今天是 {d}\n蓝线 = 脚本挑的「最近一段上涨」 · 这一段走得「{p["这一段走得强不强"]}」，从回撤 {p['从哪一档起等']} 起等 · 日线行情：{o['日线行情']}", fontsize=14, loc="left", fontweight="bold")
    fig.tight_layout(); fig.savefig(f"QQQ_{d}.png"); plt.close(fig)
    print("ok", d, p["这一段的状态"][:10])
