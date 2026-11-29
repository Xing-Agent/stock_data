# -*- coding: utf-8 -*-
"""《855》看图盲测 · 出题。用法：python3 出题_1129.py <题数> <种子> <输出目录>
大白话：随机抽票、抽日子，把那天之前 250 根日线处理成认不出来的样子（去代码、去日期、价格从 100 起步、量换成相对平时的倍数、一半上下颠倒），
题面给模型；答案钥匙（真实代码、日期、后面 20 根）单独存，答题的看不到。
抽样规则：2005-01-03 ~ 2021-11-30（保证后面 20 根都在 2021 年内）；当天收盘 ≥ 5 美元、20 日平均成交额 ≥ 1,000 万美元；
当天 60 日平均成交额在全面板排前 50 的不抽（★ 面板里没有市值，用成交额排名代替，见报告）；一只票只出一题。"""
import json, os, sys
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
N, SEED, OUTD = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
CACHE = os.environ.get("XING_CACHE", "/tmp/w")
W = pd.read_parquet(os.path.join(CACHE, "盲测_日线.parquet"))
O, H, L, C, V = (W[f] for f in ("open", "high", "low", "close", "volume"))
assert C.index.max() <= pd.Timestamp("2021-12-31")
DV = C * V
dv20 = DV.rolling(20, min_periods=20).mean(); dv60 = DV.rolling(60, min_periods=60).mean()
rk60 = dv60.rank(axis=1, ascending=False)
rng = np.random.default_rng(SEED)
idx = C.index; lo_i = idx.searchsorted(pd.Timestamp("2005-01-03")); hi_i = idx.searchsorted(pd.Timestamp("2021-11-30"), side="right") - 1
syms = list(C.columns); used = set(); 题 = []
tries = 0
while len(题) < N and tries < 200000:
    tries += 1
    s = syms[rng.integers(len(syms))]; i = int(rng.integers(lo_i, hi_i + 1))
    if s in used or i < 249 or i + 20 >= len(idx): continue
    win = slice(i - 249, i + 1); fwd = slice(i + 1, i + 21)
    blk = np.column_stack([O[s].values[win], H[s].values[win], L[s].values[win], C[s].values[win], V[s].values[win]])
    fb = np.column_stack([O[s].values[fwd], H[s].values[fwd], L[s].values[fwd], C[s].values[fwd]])
    if np.isnan(blk).any() or np.isnan(fb).any() or (blk[:, :4] <= 0).any() or (fb <= 0).any(): continue
    if C[s].iloc[i] < 5 or not (dv20[s].iloc[i] >= 1e7) or not (rk60[s].iloc[i] > 50): continue
    if (blk[:, 4] <= 0).sum() > 5: continue
    used.add(s); 题.append((s, i, blk, fb))
assert len(题) == N, (len(题), tries)
flips = np.array([True] * (N // 2) + [False] * (N - N // 2)); rng.shuffle(flips)

def 变(blk4, flip, base=None):
    o, h, l, c = (blk4[:, k].astype(float) for k in range(4))
    if flip: o, h, l, c = 1 / o, 1 / l, 1 / h, 1 / c
    return np.column_stack([o, h, l, c])

def atr14(x):
    h, l, c = x[:, 1], x[:, 2], x[:, 3]; pc = np.r_[c[0], c[:-1]]
    tr = np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))
    return float(pd.Series(tr).rolling(14).mean().iloc[-1])

os.makedirs(os.path.join(OUTD, "题"), exist_ok=True); 钥匙 = []
for k, (s, i, blk, fb) in enumerate(题, 1):
    q = f"Q{k:03d}"; fl = bool(flips[k - 1])
    x = 变(blk[:, :4], fl); f = 变(fb, fl); sc = 100.0 / x[0, 3]; x *= sc; f *= sc
    vmed = float(np.median(blk[:, 4][blk[:, 4] > 0])); vr = blk[:, 4] / vmed
    df = pd.DataFrame({"天": np.arange(1, 251), "开": x[:, 0], "高": x[:, 1], "低": x[:, 2], "收": x[:, 3], "量倍": vr})
    with open(os.path.join(OUTD, "题", f"{q}.md"), "w", encoding="utf-8") as fh:
        fh.write(f"# 题 {q}\n\n某只美股个股最近 250 根日线（第 250 天是今天，今天刚收盘）。\n"
                 "价格已换算成第 1 天收盘 = 100；「量倍」= 当天成交量 ÷ 这 250 天成交量的中位数。没有代码、没有日期。\n\n")
        fh.write("天,开,高,低,收,量倍\n")
        for r in df.itertuples(index=False):
            fh.write(f"{r[0]},{r[1]:.2f},{r[2]:.2f},{r[3]:.2f},{r[4]:.2f},{r[5]:.2f}\n")
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(14, 7), sharex=True, gridspec_kw={"height_ratios": [3, 1]})
    for t in range(250):
        o_, h_, l_, c_ = x[t]; col = "#2a9d4b" if c_ >= o_ else "#d1453b"
        a1.vlines(t + 1, l_, h_, color=col, lw=0.7); a1.add_patch(plt.Rectangle((t + 0.65, min(o_, c_)), 0.7, max(abs(c_ - o_), 1e-6), color=col))
        a2.bar(t + 1, vr[t], color=col, width=0.7)
    for n, cc in ((20, "#1f77b4"), (50, "#ff7f0e"), (200, "#7f7f7f")):
        a1.plot(np.arange(1, 251), pd.Series(x[:, 3]).rolling(n).mean(), lw=0.9, color=cc, label=f"{n} 日均线")
    a1.legend(loc="upper left", fontsize=8, prop={"family": "Noto Sans CJK SC"} if False else None); a1.grid(alpha=0.2); a2.grid(alpha=0.2)
    a2.set_xlabel("day"); a1.set_ylabel("price (day1 close=100)"); a2.set_ylabel("vol x median")
    fig.tight_layout(); fig.savefig(os.path.join(OUTD, "题", f"{q}.png"), dpi=80); plt.close(fig)
    钥匙.append({"题": q, "代码": s, "日期": str(C.index[i].date()), "颠倒": fl, "atr14": atr14(x), "今收": float(x[-1, 3]),
                 "后20根": [[round(float(v), 4) for v in r] for r in f]})
os.makedirs(os.path.join(OUTD, "钥匙"), exist_ok=True)
json.dump(钥匙, open(os.path.join(OUTD, "钥匙", "钥匙.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("出题", N, "颠倒", int(flips.sum()), "抽样尝试", tries, "年份分布", pd.Series([C.index[i].year for _, i, _, _ in 题]).value_counts().sort_index().to_dict())
