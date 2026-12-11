# -*- coding: utf-8 -*-
"""《1036》第 3 件 · 技-9 次新股首发底（大卫·瑞安）（跑批-4 · 2026-12-11）。引擎外，engine/ 不动，只读到 2021-12-31。

上市日 = 这只票在行情面板里的第一根 K 线。只收 2005 年以后才出现的票（2005–2014 段：面板从 2004-01-02 起，第一根在 2005-01-03 以后；
2015–2021 段：面板从 2014-01-02 起，第一根在 2014-02-01 以后）。这个办法会把换代码、分拆出来、从场外转上来的票也算进去——单独数。

七步（《786》技-9；原著没讲的照欧奈尔；★ = 我们填的，跑相邻三档，一次只动一样）：
 ① 选股：上市 ★3 年以内（1 / 2 年），票在流动性中档池子里。
 ② 环境：大盘不弱 = 标普收盘在 ★50 日线上方（20 / 200；另跑「不看大盘」当参照）。
 ③ 进场：上市后的第一个底——从最高点（收盘创新高那天的最高价）往下回撤 ★≥20%（15% / 25%），最多 50%，底长 ★≥15 天（10 / 20），
    上市满 20 天；收盘站上那个最高价，当天量 ≥ 前 50 天均量 ★1.5 倍（1.2 / 2）。第二天开盘买。
    第一个底一突破（不管量够不够、大盘好不好）这只票就算用过了，后面的底不再做。
 ④ 初始止损：买入价下方 8%（欧奈尔 7%~8%；另跑 7%、10%）。
 ⑤ 移动止损：原著没讲，不设。
 ⑥ 离场：原著没单独讲，照欧奈尔赚到 ★20%~25% 卖（20% / 25% / 30%，中间档 25%）；最多拿 120 个交易日（我们的默认）。
 ⑦ 仓位：每笔亏 1%，单只最多 10%，最多 10 只。
用法：python3 技9次新股_1211.py
"""
import os, sys, json
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import 共用_1211 as U
OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
中 = dict(年=3, 深=0.20, 长=15, 量=1.5, 损=0.08, 盈=0.25, 线=50)
档 = [("原样（中间档）", {})] + [(f"上市{v}年内", {"年": v}) for v in (1, 2)] + [(f"回撤≥{int(v*100)}%", {"深": v}) for v in (0.15, 0.25)] + \
     [(f"底长≥{v}天", {"长": v}) for v in (10, 20)] + [(f"量≥{v}倍", {"量": v}) for v in (1.2, 2.0)] + [(f"止损{int(v*100)}%", {"损": v}) for v in (0.07, 0.10)] + \
     [(f"赚{int(v*100)}%卖", {"盈": v}) for v in (0.20, 0.30)] + [(f"标普在{v}日线上", {"线": v}) for v in (20, 200)] + [("不看大盘（参照）", {"线": 0})]


def 新票(d, 段):
    C = d["C"]; has = np.isfinite(C); f0 = np.where(has.any(0), has.argmax(0), -1)
    起 = pd.Timestamp("2005-01-03" if 段 == "一" else "2014-02-01")
    return {j: int(f) for j, f in enumerate(f0) if f >= 0 and d["idx"][f] >= 起}


def 信号(d, 新, p, 记=None):
    O, H, L, C, V, M = d["O"], d["H"], d["L"], d["C"], d["V"], d["M"]; out = []
    for j, f0 in 新.items():
        pk_i = f0; pkH = H[f0, j]; lo = np.inf
        for t in range(f0 + 1, min(f0 + 252 * p["年"], len(C))):
            if not np.isfinite(C[t, j]): break
            if C[t, j] > pkH:
                深 = 1 - lo / pkH if np.isfinite(lo) else 0.0; 长 = t - pk_i
                if 长 >= p["长"] and p["深"] <= 深 <= 0.50 and t - f0 >= 20:     # 第一个底在这一天突破
                    ok = M[t, j] and d["V50"][t, j] > 0 and V[t, j] >= p["量"] * d["V50"][t, j] and (not p["线"] or d["spy"][t] > d[f"spy{p['线']}"][t])
                    if 记 is not None: 记[j] = (t, bool(ok))
                    if ok: out.append((j, t))
                    break
                pk_i = t; pkH = H[t, j]; lo = np.inf; continue
            lo = min(lo, L[t, j])
    return sorted(out, key=lambda x: (x[1], x[0]))


def 出场(d, j, k, p):
    O, H, L, C = d["O"], d["H"], d["L"], d["C"]; e = k + 1
    if e > d["d1"] or not np.isfinite(O[e, j]): return None
    px = O[e, j]; stop = px * (1 - p["损"]); tp = px * (1 + p["盈"]); last = px
    for day in range(e, min(e + 120, d["d1"] + 1)):
        if not np.isfinite(C[day, j]): return dict(j=j, sd=k, ed=e, px=px, rps=px - stop, legs=[(day, last, 1.0)])
        if day > e and O[day, j] <= stop: return dict(j=j, sd=k, ed=e, px=px, rps=px - stop, legs=[(day, O[day, j], 1.0)])
        if L[day, j] <= stop: return dict(j=j, sd=k, ed=e, px=px, rps=px - stop, legs=[(day, stop, 1.0)])
        if day > e and O[day, j] >= tp: return dict(j=j, sd=k, ed=e, px=px, rps=px - stop, legs=[(day, O[day, j], 1.0)])
        if H[day, j] >= tp: return dict(j=j, sd=k, ed=e, px=px, rps=px - stop, legs=[(day, tp, 1.0)])
        last = C[day, j]
    return dict(j=j, sd=k, ed=e, px=px, rps=px - stop, legs=[(min(e + 119, d["d1"]), last, 1.0)])


def 随机(d, 单, p, rng, n=20):
    M, O = d["M"], d["O"]; by = {}; res = []
    for t in 单: by[t["sd"]] = by.get(t["sd"], 0) + 1
    for _ in range(n):
        R = []
        for k, m in by.items():
            pool = np.flatnonzero(M[k] & np.isfinite(O[min(k + 1, d["d1"])]))
            for j in rng.choice(pool, m, replace=len(pool) < m):
                t = 出场(d, int(j), k, p)
                if t: R.append(t)
        eq, 成, inv = U.账户(d, R); res.append(U.成绩(d, eq, 成, inv)["每年赚pct"])
    return round(float(np.median(res)), 1), [round(float(np.percentile(res, q)), 1) for q in (10, 90)]


def 分类(d, 新, ciks, uu, S):
    """新出现的票是不是真新上市：① 在 universe 里、出现那年以前就有这家公司（同一个 cik）→ 老公司（换代码 / 场外转上来 / 数据缺口）；
    ② 否则看 SEC 记录：出现前 400 天内交过 S-1 / F-1 / 424B → 新上市（含借壳上市的空壳公司）；交过 10-12B / 10-12G → 分拆；都没有 → 说不清。"""
    yr = {}
    for c, g in uu.dropna(subset=["cik"]).groupby("cik"): yr[int(c)] = int(g.year.min())
    out = {}
    for j, f0 in 新.items():
        c = ciks[j]; y = d["idx"][f0].year; dt = d["idx"][f0]
        if c is None: out[j] = "查不到公司"; continue
        if yr.get(c, 9999) < y: out[j] = "老公司（换代码、场外转上来或数据缺口）"; continue
        fs = S.get(c, {}).get("f", []); 前 = [r[1] for r in fs if r[2] and pd.Timestamp(dt) - pd.Timedelta(days=400) <= pd.Timestamp(r[2]) <= pd.Timestamp(dt) + pd.Timedelta(days=10)]
        if any(x.startswith(("S-1", "F-1", "424B")) for x in 前): out[j] = "新上市（招股书）"
        elif any(x.startswith(("10-12B", "10-12G")) for x in 前): out[j] = "分拆出来"
        else: out[j] = "说不清"
    return out


if __name__ == "__main__":
    rng = np.random.default_rng(1211); 表 = []; 查 = {}; 数 = {}; 逐笔 = []; S = U.提交记录()
    for 段 in ("一", "二"):
        d = U.载入(段); 名 = U.段表[段][1]; 新 = 新票(d, 段); ciks, uu = U.票cik(d["syms"]); 类 = 分类(d, 新, ciks, uu, S)
        记 = {}; 信号(d, 新, 中, 记)
        数[名] = dict(新出现的票=len(新), 分类=pd.Series(类).value_counts().to_dict(),
                     第一个底突破了的票=len(记), 其中量和大盘都够=sum(v[1] for v in 记.values()),
                     能买的票分类=pd.Series([类[j] for j, v in 记.items() if v[1]]).value_counts().to_dict())
        print(名, 数[名], flush=True)
        for 档名, ch in 档:
            p = dict(中, **ch); sig = [s for s in 信号(d, 新, p) if d["d0"] <= s[1] <= d["d1"]]
            单 = [t for t in (出场(d, j, k, p) for j, k in sig) if t]
            eq, 成, inv = U.账户(d, 单); g = U.成绩(d, eq, 成, inv)
            r50, rb = 随机(d, 单, p, rng, 20 if 档名.startswith("原样") else 10)
            表.append(dict(段=名, 档=档名, 信号数=len(sig), **g, 随机挑票每年赚pct=r50, 随机十到九十分位=rb, 分大盘=U.分大盘(d, 成)))
            if 档名.startswith("原样"):
                for t in 成: 逐笔.append(dict(段=名, 票=d["syms"][t["j"]], 类=类.get(t["j"]), 上市日=str(d["idx"][新[t["j"]]].date()), 信号日=str(d["idx"][t["sd"]].date()), pct=round(t["pct"], 2)))
            print(名, 档名, len(sig), g, r50, flush=True)
        # 只留确认新上市的（参照）
        p = dict(中); 新2 = {j: f for j, f in 新.items() if 类[j] == "新上市（招股书）"}
        sig = [s for s in 信号(d, 新2, p) if d["d0"] <= s[1] <= d["d1"]]; 单 = [t for t in (出场(d, j, k, p) for j, k in sig) if t]
        eq, 成, inv = U.账户(d, 单); g = U.成绩(d, eq, 成, inv); r50, rb = 随机(d, 单, p, rng, 10)
        表.append(dict(段=名, 档="只留确认新上市的（参照）", 信号数=len(sig), **g, 随机挑票每年赚pct=r50, 随机十到九十分位=rb, 分大盘=U.分大盘(d, 成))); print(名, "只留新上市", g, flush=True)
        # 查偷看
        full = set(信号(d, 新, 中)); 查[名] = []
        for cut_s in (("2008-09-15", "2010-05-06", "2013-06-20") if 段 == "一" else ("2016-08-31", "2018-12-24", "2020-03-20")):
            cut = int(np.searchsorted(d["idx"], pd.Timestamp(cut_s), side="right")) - 1
            e = U.截断(d, cut); 新e = {j: f for j, f in 新.items() if f <= cut}
            a = {s for s in full if s[1] <= cut}; b = set(信号(e, 新e, 中))
            查[名].append(dict(砍点=cut_s, 砍点以前信号=len(a), 截断后重算=len(b), 一样=(a == b)))
        print(查[名], flush=True)
    json.dump(dict(表=表, 查偷看=查, 票数=数), open(os.path.join(OUT, "技9_结果.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    pd.DataFrame(逐笔).to_csv(os.path.join(OUT, "技9_原样逐笔.csv"), index=False, encoding="utf-8-sig"); print("DONE")
