# -*- coding: utf-8 -*-
"""《894》第 4 件 · 看图复测出题。用法：python3 出题_复测_1201.py <题数> <种子> <输出目录>
大白话：和 300 题那次比改了四处（照《807》第 6 条）：
 ① 只从「强弱前 20%」的票里抽：强弱 = 过去 12 个月涨幅、剔掉最近 21 天（第 i-21 天收盘 ÷ 第 i-252 天收盘），
    在当天够格的票里排名前 20%；
 ② 给周线（104 周）+ 日线（250 根）+ 强弱线（这只票收盘 ÷ SPY 收盘，日线窗口第 1 天 = 100）；
 ③ 不再上下颠倒（颠倒以后强票变弱票，和①冲突）；
 ④ 往后存 60 根（出场改成止损 / 赚 1 倍风险挪成本 / 跌破 20 日线走 / 最多 60 根）。
其余照旧：2005-01-03 起；收盘 ≥ 5、20 日平均成交额 ≥ 1,000 万、60 日成交额排名前 50 的不抽；一只票一题；2022 年以后不读。"""
import json, os, sys
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
N, SEED, OUTD = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
ROOT = "/home/claude/stock_data"
CACHE = os.environ.get("XING_CACHE", "/tmp/w")
W = pd.read_parquet(os.path.join(CACHE, "盲测_日线.parquet"))
O, H, L, C, V = (W[f] for f in ("open", "high", "low", "close", "volume"))
assert C.index.max() <= pd.Timestamp("2021-12-31")
spy = pd.read_csv(os.path.join(ROOT, "market_ext_1105/指数ETF长历史_1120/SPY_日线.csv"), parse_dates=["date"])
spy = spy[spy.date <= "2021-12-31"].set_index("date")["adjusted_close"].reindex(C.index).ffill()
DV = C * V
dv20 = DV.rolling(20, min_periods=20).mean(); dv60 = DV.rolling(60, min_periods=60).mean()
rk60 = dv60.rank(axis=1, ascending=False)
ok = (C >= 5) & (dv20 >= 1e7) & (rk60 > 50)
mom = C.shift(21) / C.shift(252) - 1
mom = mom.where(ok)
rspct = mom.rank(axis=1, pct=True)          # 1 = 最强
idx = C.index; FWD = 60
lo_i = max(idx.searchsorted(pd.Timestamp("2005-01-03")), 540)
hi_i = len(idx) - 1 - FWD
rng = np.random.default_rng(SEED)
syms = list(C.columns); used = set(); 题 = []; tries = 0
while len(题) < N and tries < 400000:
    tries += 1
    s = syms[rng.integers(len(syms))]; i = int(rng.integers(lo_i, hi_i + 1))
    if s in used or not ok[s].iloc[i] or not (rspct[s].iloc[i] >= 0.8): continue
    win = slice(i - 539, i + 1); fwd = slice(i + 1, i + 1 + FWD)
    blk = np.column_stack([O[s].values[win], H[s].values[win], L[s].values[win], C[s].values[win], V[s].values[win]])
    fb = np.column_stack([O[s].values[fwd], H[s].values[fwd], L[s].values[fwd], C[s].values[fwd]])
    if np.isnan(blk).any() or np.isnan(fb).any() or (blk[:, :4] <= 0).any() or (fb <= 0).any(): continue
    if (blk[-250:, 4] <= 0).sum() > 5: continue
    used.add(s); 题.append((s, i, blk, fb))
assert len(题) == N, (len(题), tries)

def atr14(x):
    h, l, c = x[:, 1], x[:, 2], x[:, 3]; pc = np.r_[c[0], c[:-1]]
    tr = np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))
    return float(pd.Series(tr).rolling(14).mean().iloc[-1])

def 画蜡烛(ax, x, vr=None):
    for t in range(len(x)):
        o_, h_, l_, c_ = x[t]; col = "#2a9d4b" if c_ >= o_ else "#d1453b"
        ax.vlines(t + 1, l_, h_, color=col, lw=0.7)
        ax.add_patch(plt.Rectangle((t + 0.65, min(o_, c_)), 0.7, max(abs(c_ - o_), 1e-6), color=col))

os.makedirs(os.path.join(OUTD, "题"), exist_ok=True); 钥匙 = []
for k, (s, i, blk, fb) in enumerate(题, 1):
    q = f"Q{k:03d}"
    dates = idx[i - 539:i + 1]
    sc = 100.0 / blk[-250, 3]                     # 日线窗口第 1 天收盘 = 100
    allp = blk[:, :4] * sc; f = fb * sc
    d = allp[-250:]; vol = blk[:, 4]
    vmed = float(np.median(vol[-250:][vol[-250:] > 0])); vr = vol[-250:] / vmed
    sp = spy.reindex(dates).values
    rs = (blk[:, 3] / sp); rs = rs / rs[-250] * 100
    # 周线：按真实日历周合，只取最后 104 周（最后一周可能不满）
    df = pd.DataFrame({"o": allp[:, 0], "h": allp[:, 1], "l": allp[:, 2], "c": allp[:, 3], "v": vol, "rs": rs}, index=dates)
    wk = df.resample("W-FRI").agg({"o": "first", "h": "max", "l": "min", "c": "last", "v": "sum", "rs": "last"}).dropna().iloc[-104:]
    wmed = float(np.median(wk.v[wk.v > 0])); wvr = wk.v / wmed
    with open(os.path.join(OUTD, "题", f"{q}.md"), "w", encoding="utf-8") as fh:
        fh.write(f"# 题 {q}\n\n某只美股个股。没有代码、没有日期。价格换算成「日线表第 1 天收盘 = 100」，周线用同一把尺。\n"
                 "「量倍」= 成交量 ÷ 本表成交量中位数。「强弱」= 这只票收盘 ÷ 标普 500（SPY）收盘，日线表第 1 天 = 100，往上走 = 跑赢大盘。\n"
                 "这只票是从「过去 12 个月涨幅排在全市场前 20%」的票里抽的。\n\n")
        fh.write(f"## 周线（最近 {len(wk)} 周，最后一行是本周，可能还不满一周）\n\n周,开,高,低,收,量倍,强弱\n")
        for j, r in enumerate(wk.itertuples(), 1):
            fh.write(f"{j},{r.o:.2f},{r.h:.2f},{r.l:.2f},{r.c:.2f},{wvr.iloc[j-1]:.2f},{r.rs:.2f}\n")
        fh.write("\n## 日线（最近 250 根，第 250 天是今天，今天刚收盘）\n\n天,开,高,低,收,量倍,强弱\n")
        for t in range(250):
            fh.write(f"{t+1},{d[t,0]:.2f},{d[t,1]:.2f},{d[t,2]:.2f},{d[t,3]:.2f},{vr[t]:.2f},{rs[-250+t]:.2f}\n")
    # 图：周线一张，日线一张（下面带量和强弱线）
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(14, 7), sharex=True, gridspec_kw={"height_ratios": [3, 1]})
    画蜡烛(a1, wk[["o", "h", "l", "c"]].values)
    a1.plot(np.arange(1, len(wk) + 1), wk.c.rolling(10).mean(), lw=0.9, color="#ff7f0e", label="10w MA")
    a1.plot(np.arange(1, len(wk) + 1), wk.c.rolling(40).mean(), lw=0.9, color="#7f7f7f", label="40w MA")
    a1.legend(loc="upper left", fontsize=8); a1.grid(alpha=0.2); a1.set_ylabel("weekly price")
    a2.plot(np.arange(1, len(wk) + 1), wk.rs.values, color="#6a3d9a", lw=1); a2.set_ylabel("RS vs SPY"); a2.grid(alpha=0.2); a2.set_xlabel("week")
    fig.tight_layout(); fig.savefig(os.path.join(OUTD, "题", f"{q}_周.png"), dpi=80); plt.close(fig)
    fig, (a1, a2, a3) = plt.subplots(3, 1, figsize=(14, 9), sharex=True, gridspec_kw={"height_ratios": [3, 1, 1]})
    画蜡烛(a1, d)
    for n, cc in ((20, "#1f77b4"), (50, "#ff7f0e"), (200, "#7f7f7f")):
        a1.plot(np.arange(1, 251), pd.Series(allp[:, 3]).rolling(n).mean().values[-250:], lw=0.9, color=cc, label=f"{n}d MA")
    a1.legend(loc="upper left", fontsize=8); a1.grid(alpha=0.2); a1.set_ylabel("daily price (day1=100)")
    a2.bar(np.arange(1, 251), vr, color="#888", width=0.7); a2.set_ylabel("vol x median"); a2.grid(alpha=0.2)
    a3.plot(np.arange(1, 251), rs[-250:], color="#6a3d9a", lw=1); a3.set_ylabel("RS vs SPY"); a3.grid(alpha=0.2); a3.set_xlabel("day")
    fig.tight_layout(); fig.savefig(os.path.join(OUTD, "题", f"{q}_日.png"), dpi=80); plt.close(fig)
    钥匙.append({"题": q, "代码": s, "日期": str(idx[i].date()), "强弱分位": round(float(rspct[s].iloc[i]), 3),
                 "atr14": atr14(d), "今收": float(d[-1, 3]), "前19收": [round(float(v), 4) for v in d[-19:, 3]],
                 "后60根": [[round(float(v), 4) for v in r] for r in f]})
os.makedirs(os.path.join(OUTD, "钥匙"), exist_ok=True)
json.dump(钥匙, open(os.path.join(OUTD, "钥匙", "钥匙.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("出题", N, "抽样尝试", tries, "年份分布", pd.Series([idx[i].year for _, i, _, _ in 题]).value_counts().sort_index().to_dict())
