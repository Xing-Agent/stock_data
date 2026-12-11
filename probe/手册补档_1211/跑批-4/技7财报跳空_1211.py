# -*- coding: utf-8 -*-
"""《1036》第 3 件 · 技-7 库拉麦吉跳空（EP），只测「财报跳空」这一半（跑批-4 · 2026-12-11）。引擎外，engine/ 不动，只读到 2021-12-31。

七步（《786》技-7 原著 + 我们填的数，★ = 我们填的，跑相邻三档）：
 ① 选股：有财报公告（SEC 8-K 勾 2.02，按受理时间算第一个能反应的交易日 k），票在流动性中档池子里。只测了财报这一类消息。
 ② 环境：大盘不弱 = 标普收盘在 ★50 日线上方（20 / 200 日线；另跑「不过滤」当参照）。
 ③ 进场：k 日开盘比前一天收盘高 ≥ 10%（任务单定：8% / 10% / 12% 三档），k 日成交量 ≥ 前 50 天均量 2 倍（1.5 / 2 / 3 倍）。
    原著是「开盘区间突破时进」，日线做不出来；k 日的量要收盘才知道，所以一律 k+1 日开盘买（不偷看）。
 ④ 初始止损：k 日最低价。k+1 开盘已经在它下面就不买。
 ⑤ 移动止损：进场满 ★5 天（3 / 10）把止损挪到成本。
 ⑥ 离场：分批——收盘第一次跌破 10 日线，第二天开盘卖一半；收盘跌破 20 日线，第二天开盘清。没有时间上限。
 ⑦ 仓位：原著没给，用《786》口径：每笔亏 1%，单只最多 10%，最多 10 只。
用法：python3 技7财报跳空_1211.py
"""
import os, sys, json
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import 共用_1211 as U
OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
中 = dict(跳=0.10, 量=2.0, 挪=5, 线=50)
档 = [("原样（中间档）", {})] + [(f"跳空≥{int(v*100)}%", {"跳": v}) for v in (0.08, 0.12)] + [(f"量≥{v}倍", {"量": v}) for v in (1.5, 3.0)] + \
     [(f"满{v}天挪成本", {"挪": v}) for v in (3, 10)] + [(f"标普在{v}日线上", {"线": v}) for v in (20, 200)] + [("不看大盘（参照）", {"线": 0})]


def 信号(d, ev, p):
    O, L, C, V, M = d["O"], d["L"], d["C"], d["V"], d["M"]; out = []
    for j, ks in ev.items():
        for k in ks:
            if k < 1 or k >= len(C): continue
            if not (M[k, j] and np.isfinite(O[k, j]) and np.isfinite(C[k - 1, j]) and np.isfinite(V[k, j])): continue
            if O[k, j] < (1 + p["跳"]) * C[k - 1, j]: continue
            if not (d["V50"][k, j] > 0 and V[k, j] >= p["量"] * d["V50"][k, j]): continue
            if p["线"] and not (d["spy"][k] > d[f"spy{p['线']}"][k]): continue
            out.append((j, int(k)))
    return sorted(set(out), key=lambda x: (x[1], x[0]))


def 出场(d, j, k, p, 止损比=None):
    O, H, L, C = d["O"], d["H"], d["L"], d["C"]; e = k + 1
    if e > d["d1"] or not np.isfinite(O[e, j]): return None
    px = O[e, j]; stop = L[k, j] if 止损比 is None else px * (1 - 止损比)
    if not (px > stop): return None
    legs = []; 剩 = 1.0; 半 = False; 待 = None; last = px
    for day in range(e, d["d1"] + 1):
        if not np.isfinite(C[day, j]):                          # 没数了（退市）：按最后收盘走
            legs.append((day, last, 1.0)); return dict(j=j, sd=k, ed=e, px=px, rps=px - (L[k, j] if 止损比 is None else px * (1 - 止损比)), legs=legs)
        s = max(stop, px) if day >= e + p["挪"] else stop
        if 待 is not None:                                     # 昨天收盘定下的卖单，今天开盘卖
            f_, 待 = 待, None
            if f_ >= 0.999 or 剩 <= 0.5 + 1e-9: legs.append((day, O[day, j], 1.0)); return dict(j=j, sd=k, ed=e, px=px, rps=px - stop, legs=legs)
            legs.append((day, O[day, j], 0.5)); 剩 -= 0.5; 半 = True
        if day > e and O[day, j] <= s: legs.append((day, O[day, j], 1.0)); return dict(j=j, sd=k, ed=e, px=px, rps=px - stop, legs=legs)
        if L[day, j] <= s: legs.append((day, s, 1.0)); return dict(j=j, sd=k, ed=e, px=px, rps=px - stop, legs=legs)
        last = C[day, j]
        if np.isfinite(d["ma20"][day, j]) and C[day, j] < d["ma20"][day, j]: 待 = 1.0
        elif not 半 and np.isfinite(d["ma10"][day, j]) and C[day, j] < d["ma10"][day, j]: 待 = 0.5
    legs.append((d["d1"], last, 1.0)); return dict(j=j, sd=k, ed=e, px=px, rps=px - stop, legs=legs)


def 随机(d, sig, 单, p, rng, n=20):
    """同一天、同样多笔，换成池子里随机一只票；止损离进场价的距离（%）照原单，其余规则一样。"""
    M = d["M"]; O = d["O"]; res = []
    by = {}
    for t in 单: by.setdefault(t["sd"], []).append((t["px"] - (t["px"] - t["rps"])) / t["px"])
    for _ in range(n):
        R = []
        for k, dists in by.items():
            if k + 1 > d["d1"]: continue
            pool = np.flatnonzero(M[k] & np.isfinite(O[k + 1]))
            if len(pool) == 0: continue
            for dist, j in zip(dists, rng.choice(pool, len(dists), replace=len(pool) < len(dists))):
                t = 出场(d, int(j), k, p, 止损比=dist)
                if t: R.append(t)
        eq, 成, inv = U.账户(d, R); res.append(U.成绩(d, eq, 成, inv)["每年赚pct"])
    return round(float(np.median(res)), 1), [round(float(np.percentile(res, q)), 1) for q in (10, 90)]


if __name__ == "__main__":
    rng = np.random.default_rng(1211); 表 = []; 查 = {}; 覆盖 = {}; 逐笔 = []
    S = U.提交记录()
    for 段 in ("一", "二"):
        d = U.载入(段); 名 = U.段表[段][1]
        ciks, _ = U.票cik(d["syms"]); ev, n = U.财报事件(d, ciks, S)
        在段 = sum(int(((ks >= d["d0"]) & (ks <= d["d1"])).sum()) for ks in ev.values())
        覆盖[名] = dict(池子里的票=len(d["syms"]), 有财报公告的票=len(ev), 段内财报公告次数=在段)
        for 档名, ch in 档:
            p = dict(中, **ch); sig = 信号(d, ev, p); sig = [s for s in sig if d["d0"] <= s[1] <= d["d1"]]
            单 = [t for t in (出场(d, j, k, p) for j, k in sig) if t]
            eq, 成, inv = U.账户(d, 单); g = U.成绩(d, eq, 成, inv)
            r50, r_band = 随机(d, sig, 单, p, rng, 20 if 档名.startswith("原样") else 10)
            表.append(dict(段=名, 档=档名, 信号数=len(sig), **g, 随机挑票每年赚pct=r50, 随机十到九十分位=r_band, 分大盘=U.分大盘(d, 成)))
            if 档名.startswith("原样"):
                for t in 成: 逐笔.append(dict(段=名, 票=d["syms"][t["j"]], 信号日=str(d["idx"][t["sd"]].date()), pct=round(t["pct"], 2)))
            print(名, 档名, len(sig), g, r50, flush=True)
        # 查偷看：砍在三天，砍点以前的信号一个不变
        p = dict(中); full = set(信号(d, ev, p)); 查[名] = []
        for cut_s in (("2008-09-15", "2010-05-06", "2013-06-20") if 段 == "一" else ("2016-08-31", "2018-12-24", "2020-03-20")):
            cut = int(np.searchsorted(d["idx"], pd.Timestamp(cut_s), side="right")) - 1
            e = U.截断(d, cut); ev2 = {j: ks[ks <= cut] for j, ks in ev.items()}
            a = {s for s in full if s[1] <= cut}; b = set(信号(e, ev2, p))
            查[名].append(dict(砍点=cut_s, 砍点以前信号=len(a), 截断后重算=len(b), 一样=(a == b)))
        print(查[名], flush=True)
    json.dump(dict(表=表, 查偷看=查, 覆盖=覆盖), open(os.path.join(OUT, "技7_结果.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    pd.DataFrame(逐笔).to_csv(os.path.join(OUT, "技7_原样逐笔.csv"), index=False, encoding="utf-8-sig"); print("DONE")
