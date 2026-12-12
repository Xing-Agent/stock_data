#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《1045》借数（预备-组合要）：神奇公式、价值 + 动量、特里·史密斯三条，同一个排名拿前 30 / 10 / 5 / 3 只（等权），
再加「拿 10 只，第一名 25%、往后递减」一版。只要每年赚、最深亏、最差一年。engine/ 一个字节不改。

大白话：
- 「能不能选」和「谁排前面」直接用《788》那一轮引擎算出来的两张表（同一份配置、同一个池子、财报公布后第二个交易日才能用）。
- 换仓：神奇公式、特里·史密斯每年第一个交易日换一次（原著拿一年 / 每年查），价值 + 动量每季第一个交易日换一次（原著按季重排）。
  换仓那天收盘排名，第二天开盘按目标比例买齐；两次换仓之间不动（让它自己涨跌，不再平衡）。
- 收益含分红；成本按单边 0.15% 算在换手的那部分上；中途退市的按最后一个收盘价变现金，等下次换仓。
- 这是为了比较「拿几只」单独写的一个简单组合算法，和引擎逐笔进出不完全一样，所以另报一行「同一算法拿 30 只」当对照，
  也列出《788》引擎那一版的数。
- 递减权重：25%, 17%, 13%, 11%, 9%, 8%, 6%, 5%, 4%, 2%（加起来 100%，第一名 25%，往后一档比一档少；具体怎么递减是我们定的）。
输出：out/集中度_{段}.json（成绩）、out/排名_{策略}_{段}.parquet（每个换仓日前 50 名和分数，给预备-组合做动态调仓用）。
用法：cd 仓库根 && XING_ROOT=$PWD python3 probe/手册补档_1211/手册-1/集中度/跑集中度_1212.py 2015|2009 [策略名]
"""
import copy, io, json, os, sys, importlib.util
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
sp = importlib.util.spec_from_file_location("R", os.path.join(ROOT, "probe/手册重写_1206/跑基本面融合_两段_1206.py"))
R = importlib.util.module_from_spec(sp); sp.loader.exec_module(R)
策略 = {"神奇公式": ("probe/基本面跑批_1106/configs/基-4_神奇公式.yaml", "A", "基-4_神奇公式·30只"),
        "价值动量": ("probe/基本面跑批_1106/configs/基-20_价值动量双因子.yaml", "Q", "基-20_价值动量双因子·价值权重0.5"),
        "特里史密斯": ("probe/基本面跑批_1106/configs/基-16_特里史密斯.yaml", "A", "基-16_特里史密斯·ROCE前20%")}
递减 = np.array([25, 17, 13, 11, 9, 8, 6, 5, 4, 2], float) / 100
版本 = [("前30只等权", 30, None), ("前10只等权", 10, None), ("前5只等权", 5, None), ("前3只等权", 3, None), ("前10只递减（第一名25%）", 10, 递减)]
COST = 0.0015

def 成绩(eq):
    eq = eq.dropna(); 年 = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (1 / 年) - 1; dd = (eq / eq.cummax() - 1).min()
    yr = eq.resample("YE").last(); yr = pd.concat([pd.Series([eq.iloc[0]], index=[eq.index[0]]), yr]).pct_change().dropna()
    return {"时间段": f"{eq.index[0].date()} → {eq.index[-1].date()}", "年数": round(年, 1), "每年赚pct": round(cagr * 100, 2),
            "最深亏损pct": round(dd * 100, 1), "最差一年pct": round(float(yr.min()) * 100, 1),
            "每一年pct": {str(k.year): round(float(v) * 100, 1) for k, v in yr.items()}}

def 跑(段, 名):
    cfg, 频, 原臂 = 策略[名]
    RC, SCOPE, 修, s, e = R.装(段, False)
    import yaml
    from engine import cache, matrices, data
    from engine_v2 import chain
    hold = json.load(io.open(os.path.join(ROOT, "probe/新策略_1106/holdout_newpool_1106.json"), encoding="utf-8")); hs = set(hold["留出池名单"])
    if 段 == "2015": dev = list(hold["研发池名单"])
    else:
        has = cache._PANEL["close"].loc[:e].notna().any(); dev = [x for x in cache._PANEL["close"].columns if bool(has.get(x, False)) and x not in hs]
    raw = yaml.safe_load(io.open(os.path.join(ROOT, cfg), encoding="utf-8"))
    m = matrices.build(chain.ChainConfig.from_dict(copy.deepcopy(raw)).raw, dev); RC.apply_scope(m, SCOPE)
    if 修[1] is not None: 修[1](m)
    syms = list(m.symbols); idx = m.index
    U = pd.DataFrame(np.asarray(m.universe), index=idx, columns=syms)
    S = pd.DataFrame(np.asarray(m.rank_score, dtype=float), index=idx, columns=syms)
    C = cache._PANEL["close"].reindex(index=idx, columns=syms).astype(float)
    O = cache._PANEL["open"].reindex(index=idx, columns=syms).astype(float)
    D = pd.DataFrame(0.0, index=idx, columns=syms)
    for x in syms:
        try:
            dv = data.dividends(x)
        except Exception:
            dv = None
        if dv is None or len(dv) == 0: continue
        dv = pd.Series(dv) if not isinstance(dv, pd.Series) else dv
        dv.index = pd.to_datetime(dv.index); dv = dv.groupby(dv.index).sum().reindex(idx).fillna(0.0)
        D[x] = dv.values
    perf = idx[(idx >= pd.Timestamp(s)) & (idx <= pd.Timestamp(e))]
    key = perf.to_period("Y" if 频 == "A" else "Q"); 换 = perf[np.r_[True, key[1:] != key[:-1]]]
    # 排名表存下来
    rows = []
    for t in 换:
        sc = S.loc[t].where(U.loc[t]).dropna().sort_values(ascending=False).head(50)
        for k, (x, v) in enumerate(sc.items(), 1): rows.append({"换仓日": t, "名次": k, "票": x, "分数": float(v)})
    pd.DataFrame(rows).to_parquet(os.path.join(OUT, f"排名_{名}_{段}.parquet"))
    res = {}
    for vn, N, w in 版本:
        cash = 1.0; sh = pd.Series(0.0, index=syms); eq = pd.Series(np.nan, index=perf); turnover = 0.0
        换set = set(换); 待 = None
        for i, t in enumerate(perf):
            if 待 is not None:                                   # 前一天收盘定的名单，今天开盘换
                px = O.loc[t].fillna(C.loc[t])
                val = cash + float((sh * px).fillna(0).sum())
                tgt = pd.Series(0.0, index=syms)
                if len(待):
                    ww = (np.ones(len(待)) / len(待)) if w is None else (w[:len(待)] / w[:len(待)].sum())
                    for x, wi in zip(待, ww):
                        if pd.notna(px.get(x)) and px[x] > 0: tgt[x] = val * wi / px[x]
                trade = float(((tgt - sh).abs() * px).fillna(0).sum())
                turnover += trade / max(val, 1e-9)
                cash = val - float((tgt * px).fillna(0).sum()) - trade * COST; sh = tgt; 待 = None
            # 当天：分红进现金；停牌 / 退市（收盘价没了）按上一个收盘价变现金
            cash += float((sh * D.loc[t]).sum())
            gone = sh[(sh > 0) & C.loc[t].isna()].index
            if len(gone):
                last = C.loc[:t, gone].ffill().iloc[-1]
                cash += float((sh[gone] * last).fillna(0).sum()) * (1 - COST); sh[gone] = 0.0
            eq[t] = cash + float((sh * C.loc[t]).fillna(0).sum())
            if t in 换set:
                sc = S.loc[t].where(U.loc[t] & C.loc[t].notna()).dropna().sort_values(ascending=False)
                待 = list(sc.index[:N])
        r = 成绩(eq); r["年均换手"] = round(turnover / r["年数"], 2); res[vn] = r
    eng = {}
    rj = os.path.join(ROOT, f"probe/手册重写_1206/out_基本面融合_{段}/成绩单_{原臂}.json")
    if os.path.exists(rj):
        J = json.load(io.open(rj, encoding="utf-8"))
        if "结果" in J: eng = {k: J["结果"]["策略"].get(k) for k in ("每年赚pct", "最深亏损pct", "最差一年pct", "笔数")}
    return {"策略": 名, "段": 段, "换仓": "每年" if 频 == "A" else "每季", "换仓次数": len(换), "版本": res, "《788》引擎那一版": eng}

if __name__ == "__main__":
    段 = sys.argv[1]; names = sys.argv[2:] or list(策略)
    f = os.path.join(OUT, f"集中度_{段}.json")
    allr = json.load(io.open(f, encoding="utf-8")) if os.path.exists(f) else {}
    for n in names:
        r = 跑(段, n); allr[n] = r
        json.dump(allr, io.open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
        print(n, {k: (v["每年赚pct"], v["最深亏损pct"], v["最差一年pct"]) for k, v in r["版本"].items()}, r["《788》引擎那一版"], flush=True)
