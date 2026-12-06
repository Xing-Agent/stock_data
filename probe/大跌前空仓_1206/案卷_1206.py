# -*- coding: utf-8 -*-
"""《965》第一步：案卷。标普（SPY）、纳指（QQQ）2004–2021 每一次从高点回撤超过 10%，一次一行、一次一张日线图（跑批-3 · 2026-12-06）

回撤怎么切（写死，不回头改）：
  · 用复权收盘价。从 2004 年第一天起记「高点」= 上一次低点确认以后的最高收盘。
  · 从高点跌了 10% 以上 → 一次回撤开始；之后的最低收盘 = 低点。
  · 低点什么时候确认：价格收回到高点（收复）、或者从低点反弹 20% 以上，二者先到的那天。确认以后重新记高点。
    （所以 2008 年那一轮如果中间有反弹 20% 以上，会拆成几次，照实列。）
  · 2021 年底还没收复的，写「到 2021 年底没收复」。
v1 顶部认法（只用当天收盘以前的数，每天往回看，不事后画）：
  · 箱子 = 前一天为止最近 W 个交易日（W = 60；相邻 40 / 120）；箱子高低差 ÷ 箱底 ≤ 15%（12 / 20）；
  · 箱子开始那天之前 12 个月涨了 ≥ 20%（15 / 30）；箱子里最高价在一年最高价的 3% 以内（是个「顶」，不是半山腰）；
  · 箱子里至少两次打到下沿附近（最低价在箱底往上 15% 箱高以内，两次之间隔 ≥ 10 天）；
  · 认定 = 当天收盘跌破箱底 − 0.5 倍 ATR14。目标位 = 箱底 − 箱高。
  · 假突破：箱子里有一天收盘创了一年新高，之后又收回到那个旧高点下面。
用法：python3 案卷_1206.py
"""
import os, json
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib import font_manager
for f in ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"):
    if os.path.exists(f): font_manager.fontManager.addfont(f); plt.rcParams["font.family"] = font_manager.FontProperties(fname=f).get_name(); break
plt.rcParams["axes.unicode_minus"] = False
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out_案卷"); os.makedirs(os.path.join(OUT, "图"), exist_ok=True)


def 读(t):
    d = pd.read_csv(os.path.join(ROOT, f"market_ext_1105/指数ETF长历史_1120/{t}_日线.csv"), parse_dates=["date"]).set_index("date").sort_index()
    d = d[d.index <= "2021-12-31"].copy(); k = d.adjusted_close / d.close
    # 坏价清洗：最低价低于开盘、收盘里较小那个的七成（SPY 有 5 天、QQQ 有 1 天是这样），改成那个较小值；最高价同理
    lo = np.minimum(d.open, d.close); hi = np.maximum(d.open, d.close)
    d.loc[d.low < 0.7 * lo, "low"] = lo; d.loc[d.high > 1.3 * hi, "high"] = hi
    return pd.DataFrame({"O": d.open * k, "H": d.high * k, "L": d.low * k, "C": d.adjusted_close, "V": d.volume})


def 回撤们(C, 起="2004-01-01"):
    c = C[C.index >= 起]; out = []; pk_i = 0; i = 0; n = len(c); v = c.values; idx = c.index
    while i < n:
        if v[i] > v[pk_i]: pk_i = i
        if v[i] <= v[pk_i] * 0.9:
            tr_i = i; j = i
            while j < n:
                if v[j] < v[tr_i]: tr_i = j
                if v[j] >= v[pk_i] or v[j] >= v[tr_i] * 1.2: break
                j += 1
            rec = next((q for q in range(tr_i, n) if v[q] >= v[pk_i]), None)
            out.append(dict(高点日=idx[pk_i], 高点=v[pk_i], 低点日=idx[tr_i], 低点=v[tr_i], 跌幅pct=round((v[tr_i] / v[pk_i] - 1) * 100, 1),
                            跌了几天=tr_i - pk_i, 收复日=idx[rec] if rec is not None else None, 收复用了几天=(rec - tr_i) if rec is not None else None,
                            怎么结束=("收复" if j < n and v[j] >= v[pk_i] else ("反弹20%" if j < n else "到2021年底没结束"))))
            if j >= n: break
            i = j; pk_i = j; continue
        i += 1
    return out


def v1信号(D, W=60, 高差=0.15, 涨=0.20):
    H, L, C = D.H.values, D.L.values, D.C.values; n = len(C)
    pc = np.r_[np.nan, C[:-1]]; TR = np.fmax(H - L, np.fmax(np.abs(H - pc), np.abs(L - pc))); ATR = pd.Series(TR).rolling(14).mean().values
    H252 = pd.Series(H).rolling(252, min_periods=200).max().values; C252 = pd.Series(C).rolling(252, min_periods=200).max().values
    sig = []
    for d in range(W + 260, n):
        s = d - W; hi = H[s:d].max(); lo = L[s:d].min()
        if (hi - lo) / lo > 高差: continue
        if C[s] / C[s - 252] - 1 < 涨: continue
        if hi < 0.97 * H252[d - 1]: continue
        near = np.flatnonzero(L[s:d] <= lo + 0.15 * (hi - lo))
        if len(near) < 2 or near[-1] - near[0] < 10: continue
        if C[d] < lo - 0.5 * ATR[d]:
            假 = False
            for i in range(s, d):
                if C[i] > C252[i - 1] and C[d - 1] < C252[i - 1]: 假 = True; break
            sig.append(dict(日=D.index[d], 箱底=lo, 箱顶=hi, 目标=lo - (hi - lo), 收盘=C[d], 箱子开始=D.index[s], 假突破=假))
    # 连着几天都破的只留第一天（箱子还是同一个：箱子开始日相差不到 W/2）
    keep = []
    for x in sig:
        if keep and (x["日"] - keep[-1]["日"]).days < 90: continue
        keep.append(x)
    return keep


if __name__ == "__main__":
    行 = []; 全信号 = {}
    for t in ("SPY", "QQQ"):
        D = 读(t); eps = 回撤们(D.C); sigs = v1信号(D); 全信号[t] = sigs
        档信号 = {(W, h, g): v1信号(D, W, h, g) for W in (40, 60, 120) for h in (0.12, 0.15, 0.20) for g in (0.15, 0.20, 0.30)}
        for k, e in enumerate(eps, 1):
            pk, tr = e["高点日"], e["低点日"]
            win = [s for s in sigs if pk <= s["日"] <= tr]
            s = win[0] if win else None
            认的档 = [k_ for k_, v in 档信号.items() if any(pk <= x["日"] <= tr for x in v)]; n档 = len(认的档)
            r = dict(指数=t, 第几次=k, **{kk: (vv.strftime("%Y-%m-%d") if isinstance(vv, pd.Timestamp) else vv) for kk, vv in e.items() if kk not in ("高点", "低点")})
            r["v1认出来了吗"] = "认出" if s else "没认出"
            r["27档里有几档认出"] = n档; r["哪几档认出（箱长/高差/前涨）"] = "；".join(f"{a}/{int(b*100)}%/{int(c*100)}%" for a, b, c in 认的档[:6]) + ("…" if n档 > 6 else "")
            if s:
                r["跌破颈线那天"] = s["日"].strftime("%Y-%m-%d"); r["那天已经从高点跌了pct"] = round((s["收盘"] / e["高点"] - 1) * 100, 1)
                r["之后又跌了pct"] = round((e["低点"] / s["收盘"] - 1) * 100, 1); r["目标位到没到"] = "到了" if e["低点"] <= s["目标"] else "没到"
                r["箱子从哪天起"] = s["箱子开始"].strftime("%Y-%m-%d"); r["假突破"] = "有" if s["假突破"] else "没有"
            行.append(r)
            # 图：高点前 9 个月到低点后 6 个月
            a = pk - pd.DateOffset(months=9); b = tr + pd.DateOffset(months=6); x = D[(D.index >= a) & (D.index <= b)]
            fig, ax = plt.subplots(figsize=(11, 5.2))
            ax.plot(x.index, x.C, color="#1f3b73", lw=1.3); ax.plot(x.index, x.C.rolling(200, min_periods=1).mean().reindex(x.index) if False else D.C.rolling(200).mean().reindex(x.index), color="#999", lw=0.9, ls="--", label="200 日线")
            ax.scatter([pk], [e["高点"]], color="#c0392b", zorder=5); ax.scatter([tr], [e["低点"]], color="#27ae60", zorder=5)
            ax.annotate(f"高点 {pk:%Y-%m-%d}", (pk, e["高点"]), textcoords="offset points", xytext=(5, 8), fontsize=9, color="#c0392b")
            ax.annotate(f"低点 {tr:%Y-%m-%d}  {e['跌幅pct']}%", (tr, e["低点"]), textcoords="offset points", xytext=(5, -14), fontsize=9, color="#27ae60")
            if s:
                ax.axhspan(s["箱底"], s["箱顶"], xmin=0, xmax=1, color="#f5b041", alpha=0.12)
                ax.hlines(s["箱底"], s["箱子开始"], s["日"], color="#d35400", lw=1.2); ax.hlines(s["目标"], s["日"], b, color="#8e44ad", lw=1, ls=":")
                ax.axvline(s["日"], color="#d35400", lw=0.8, ls=":"); ax.annotate(f"跌破颈线 {s['日']:%Y-%m-%d}", (s["日"], s["箱底"]), textcoords="offset points", xytext=(5, -24), fontsize=9, color="#d35400")
            ax.set_title(f"{t} 第 {k} 次：{pk:%Y-%m-%d} → {tr:%Y-%m-%d}，跌 {e['跌幅pct']}%，{e['跌了几天']} 个交易日；v1 {'认出' if s else '没认出'}", fontsize=11)
            ax.legend(loc="upper left", fontsize=8); ax.grid(alpha=0.2); fig.tight_layout()
            fig.savefig(os.path.join(OUT, "图", f"{t}_{k:02d}_{pk:%Y%m%d}.png"), dpi=110); plt.close(fig)
        # v1 在这只指数上一共认定了几次（不管有没有大跌）
        print(t, len(eps), "次回撤", len(sigs), "次 v1 认定")
    T = pd.DataFrame(行)
    for t in ("SPY", "QQQ"):
        D = 读(t)
        for i in T.index[T.指数 == t]:
            p = D.index.get_loc(pd.Timestamp(T.at[i, "高点日"]))
            for W in (60, 120):
                T.at[i, f"高点前{W}天高低差pct"] = round((D.H.iloc[p - W + 1:p + 1].max() / D.L.iloc[p - W + 1:p + 1].min() - 1) * 100, 1) if p - W + 1 >= 0 else np.nan
            T.at[i, "高点前12个月涨了pct"] = round((D.C.iloc[p] / D.C.iloc[p - 252] - 1) * 100, 1) if p >= 252 else np.nan
            T.at[i, "高点前120天里离高点5%以内的天数"] = int((D.C.iloc[max(0, p - 120):p + 1] >= D.C.iloc[p] * 0.95).sum())
    T.to_csv(os.path.join(OUT, "案卷.csv"), index=False, encoding="utf-8-sig")
    S = pd.DataFrame([dict(指数=t, **{k: (v.strftime("%Y-%m-%d") if isinstance(v, pd.Timestamp) else v) for k, v in s.items()}) for t, ss in 全信号.items() for s in ss])
    S.to_csv(os.path.join(OUT, "v1所有认定.csv"), index=False, encoding="utf-8-sig"); print(T.to_string()); print(S.to_string())
