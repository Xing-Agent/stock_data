# -*- coding: utf-8 -*-
"""1971 年起那份大跌案卷（主-策略《915》，纳指综合 64 次回撤）加一列「前面有没有几个月的派发顶」（跑批-3 · 2026-12-07 · 任务板 12-07 08:10）

每次大跌一行，把高点前 9 个月（189 个交易日）到跌破颈线这段走势用几个数写出来，再给一个按这些数的「有 / 没有 / 说不准」初判。
🔴 初判只是底稿，最后算哪些有派发顶由 Lin 一笔一笔认。数据：FRED NASDAQCOM 每日收盘价（只有收盘价），只读到 2021-12-31。

几个数怎么算（全是收盘价）：
  · 看的那段 = 高点前 189 个交易日 → 第一次收盘跌到高点 −10% 的那天（这次回撤被认出来那天）。
  · 高位天数 = 这段里收盘在高点上下 5% 以内的天数；高位横了多久 = 第一天到最后一天隔几个交易日。
  · 摸高 = 这段里的局部高点（左右各 10 天里最高），收盘在高点 3% 以内；两次隔 ≥10 天才算两次。高点本身算一次。
    只留和高点连成一串的：相邻两次摸高之间回落不超过 15%（中间跌深了的，是上一轮行情，不算同一个顶部区）。
  · 每次回落多深 = 相邻两次摸高之间的最低收盘，离前一次摸高跌了多少。
  · 颈线 = 这些回落低点里最低的那个（只有 1 次摸高就没有颈线，改用「高点前 60 天最低收盘」当参考线，标「参考线」）。
  · 跌破 = 最后一次摸高以后，第一次收盘低于颈线；记那天离高点已经跌了多少、之后又跌了多少。
  · 反抽 = 跌破后 30 个交易日里最高收盘：站回颈线上方 →「收回了」；到了颈线下方 3% 以内没站回 →「反抽不过」；没到 →「没反抽到」。
  · 顶一个比一个弱 = 高点以后还有摸高，且最后一次比高点低。
  · 跌破那天在不在 200 日线下面。
初判（我们定的，只给 Lin 参考；只看跌破以前的样子，跌破后反抽过没过单列一栏，不进初判）：
  有 = 摸高 ≥3 次（Lin：「数顶底吧，三个以后就有概率了」）、高位横了 ≥40 天、颈线离高点 3%~15%；
  没有 = 摸高只有 1 次，或高位天数 <15；
  说不准 = 其余。
用法：python3 派发顶一列_1207.py
"""
import os
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.backends.backend_pdf import PdfPages
for f in ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",):
    if os.path.exists(f): font_manager.fontManager.addfont(f); plt.rcParams["font.family"] = font_manager.FontProperties(fname=f).get_name()
plt.rcParams["axes.unicode_minus"] = False
HERE = os.path.dirname(os.path.abspath(__file__)); FR = os.path.join(os.path.dirname(HERE), "主策略_往前到1971_1206")
OUT = os.path.join(HERE, "out"); os.makedirs(os.path.join(OUT, "图"), exist_ok=True)


def 读():
    d = pd.read_csv(os.path.join(FR, "NASDAQCOM.csv"), parse_dates=["observation_date"]).set_index("observation_date")["NASDAQCOM"]
    return pd.to_numeric(d, errors="coerce").dropna().loc[:"2021-12-31"]


def 一次(c, ma200, hd, ld):
    v = c.values; idx = c.index; h = idx.get_loc(pd.Timestamp(hd)); l = idx.get_loc(pd.Timestamp(ld)); pk = v[h]
    d10 = h + int(np.flatnonzero(v[h:l + 1] <= pk * 0.9)[0]); s = max(0, h - 189)
    seg = v[s:d10 + 1]
    hi5 = np.flatnonzero(np.abs(seg / pk - 1) <= 0.05) + s
    高位天数 = len(hi5); 横 = int(hi5[-1] - hi5[0]) if len(hi5) else 0
    # 摸高
    tops = []
    for i in range(s, d10 + 1):
        a, b = max(0, i - 10), min(len(v), i + 11)
        if v[i] >= pk * 0.97 and v[i] == v[a:b].max():
            if tops and i - tops[-1] < 10:
                if v[i] > v[tops[-1]]: tops[-1] = i
                continue
            tops.append(i)
    if h not in tops:
        tops = sorted(set([t for t in tops if abs(t - h) >= 10] + [h]))
    # 只留连在高点上的那一串：相邻两次摸高之间回落不超过 15%（中间跌深了的，是上一轮行情，不算同一个顶部区）
    k = tops.index(h); a_ = k; b_ = k
    while a_ > 0 and v[tops[a_ - 1]:tops[a_] + 1].min() / v[tops[a_ - 1]] - 1 >= -0.15: a_ -= 1
    while b_ < len(tops) - 1 and v[tops[b_]:tops[b_ + 1] + 1].min() / v[tops[b_]] - 1 >= -0.15: b_ += 1
    tops = tops[a_:b_ + 1]
    回落 = []; lows = []
    for a_, b_ in zip(tops[:-1], tops[1:]):
        j = a_ + int(np.argmin(v[a_:b_ + 1])); lows.append(j); 回落.append(round((v[j] / v[a_] - 1) * 100, 1))
    if lows:
        nk_i = min(lows, key=lambda j: v[j]); nk = v[nk_i]; 线 = "颈线"
    else:
        nk_i = max(0, h - 60) + int(np.argmin(v[max(0, h - 60):h + 1])); nk = v[nk_i]; 线 = "参考线（高点前 60 天最低）"
    last = tops[-1]
    br = np.flatnonzero(v[last:] < nk); br = last + int(br[0]) if len(br) else None
    r = dict(高点前9个月里高位天数=高位天数, 高位横了几天=横, 摸高几次=len(tops), 摸高日期="；".join(str(idx[t].date()) for t in tops),
             每次回落多深pct="/".join(f"{x}" for x in 回落) if 回落 else "—", 最后跌破的线=线, 线在哪天=str(idx[nk_i].date()), 线的位置=round(nk, 2),
             线离高点pct=round((nk / pk - 1) * 100, 1), 高点以后还有摸高=sum(t > h for t in tops),
             顶一个比一个弱="是" if any(t > h for t in tops) and v[tops[-1]] < pk else "否")
    if br is not None and br <= l + 60:
        r.update(跌破那天=str(idx[br].date()), 跌破时离高点已跌pct=round((v[br] / pk - 1) * 100, 1),
                 跌破后到低点又跌pct=round((v[l] / v[br] - 1) * 100, 1) if br <= l else None,
                 跌破那天在200日线下="是" if v[br] < ma200[br] else "否")
        w = v[br + 1:br + 31]; m = w.max() if len(w) else np.nan
        r["跌破后反抽"] = "收回了" if m >= nk else ("反抽不过（到线下 3% 以内）" if m >= nk * 0.97 else "没反抽到")
        r["反抽最高离线pct"] = round((m / nk - 1) * 100, 1)
    else:
        r.update(跌破那天="没跌破（低点在线上面）" if br is None or br > l + 60 else "", 跌破时离高点已跌pct=None, 跌破后到低点又跌pct=None, 跌破那天在200日线下=None, 跌破后反抽="—", 反抽最高离线pct=None)
    有 = len(tops) >= 3 and 横 >= 40 and -15 <= r["线离高点pct"] <= -3
    没 = len(tops) <= 1 or 高位天数 < 15
    r["初判"] = "有" if 有 else ("没有" if 没 else "说不准")
    r["_图"] = (s, l, tops, lows, nk_i, nk, br, d10)
    return r


if __name__ == "__main__":
    c = 读(); ma200 = c.rolling(200).mean().values
    T = pd.read_csv(os.path.join(FR, "逐次_1971起.csv"))
    rows = []; pdf = PdfPages(os.path.join(OUT, "派发顶案卷_64张图.pdf"))
    for k, x in enumerate(T.itertuples(), 1):
        r = 一次(c, ma200, x.高点, x.低点); s, l, tops, lows, nk_i, nk, br, d10 = r.pop("_图")
        row = dict(第几次=k, 高点=x.高点, 低点=x.低点, 跌幅pct=x.跌幅, 跌了几天=x.跌了几天, 主策略分组=x.组, 收回一半几天=x.收回一半几天, 收复几天=x.收复几天, **r, Lin认=" ")
        rows.append(row)
        a = max(0, s - 20); b = min(len(c) - 1, l + 63); xs = c.iloc[a:b + 1]
        fig, ax = plt.subplots(figsize=(10, 5.4))
        ax.plot(xs.index, xs.values, color="#1f3b73", lw=1.2); ax.plot(xs.index, ma200[a:b + 1], color="#aaa", lw=0.9, ls="--", label="200 日线")
        ax.axvspan(c.index[s], c.index[d10], color="#f5b041", alpha=0.08, label="看的那段（高点前 9 个月→跌 10%）")
        ax.scatter(c.index[tops], c.values[tops], color="#c0392b", zorder=5, s=28, label=f"摸高 {len(tops)} 次")
        if lows: ax.scatter(c.index[lows], c.values[lows], color="#7f8c8d", zorder=5, s=18)
        ax.hlines(nk, c.index[max(a, nk_i - 5)], c.index[min(b, (br or l) + 20)], color="#d35400", lw=1.2, label=r["最后跌破的线"])
        if br is not None and br <= b: ax.axvline(c.index[br], color="#d35400", ls=":", lw=0.9)
        ax.scatter([c.index[l]], [c.values[l]], color="#27ae60", zorder=5, s=30)
        ax.set_title(f"#{k}  纳指综合  {x.高点} → {x.低点}  跌 {x.跌幅}% / {x.跌了几天} 天   初判：{r['初判']}\n"
                     f"高位 {r['高点前9个月里高位天数']} 天、横 {r['高位横了几天']} 天、摸高 {len(tops)} 次、回落 {r['每次回落多深pct']}、线离高点 {r['线离高点pct']}%、跌破后：{r['跌破后反抽']}", fontsize=9.5)
        ax.legend(loc="lower left", fontsize=7.5); ax.grid(alpha=0.2); fig.tight_layout()
        fig.savefig(os.path.join(OUT, "图", f"{k:02d}_{x.高点}.png"), dpi=100); pdf.savefig(fig); plt.close(fig)
    pdf.close()
    o = pd.DataFrame(rows); o.to_csv(os.path.join(OUT, "派发顶一列_64次.csv"), index=False, encoding="utf-8-sig")
    pd.set_option("display.width", 320); pd.set_option("display.max_columns", 40); pd.set_option("display.unicode.east_asian_width", True); pd.set_option("display.max_rows", 100)
    print(o[["第几次", "高点", "跌幅pct", "主策略分组", "高点前9个月里高位天数", "高位横了几天", "摸高几次", "每次回落多深pct", "线离高点pct", "跌破时离高点已跌pct", "跌破后反抽", "顶一个比一个弱", "初判"]].to_string(index=False))
    print(o.初判.value_counts(), pd.crosstab(o.主策略分组, o.初判))
