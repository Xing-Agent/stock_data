# -*- coding: utf-8 -*-
"""《784》第三包 · 选股 · 后两样（跑批-4 · 2026-12-06）：⑥强板块里的龙头、⑦盈利在加速。底子、账户、随机对照同 选股工具_1206.py（直接 import）。

⑥ 强板块里的龙头：板块 = SEC 行业码前两位（大类）。每天在池子里算每只票的半年涨幅（126 天、剔掉最近 5 天，和底子的强弱同一口径），
   板块分 = 板块里票的中位数（≥5 只才算）。强板块 = 板块分排在所有板块前 ★20%（30% / 40%）；龙头 = 在自己板块里排前两只。
   小条件「板块行情明显」：板块分化 = 前五分之一板块的中位数 − 后五分之一板块的中位数；适用 = 今天的分化 ≥ 过去 504 天里的 ★60 分位（50 / 70）。
   行业码是 SEC 现在登记的（公司中途改行业的会用最后一个），小偷看，已知。
⑦ 盈利在加速：SEC 季报里的稀释每股收益（没有就用基本每股收益）；只取三个月一期的数，每期用最早报出的那次；报出日（filed）第二个交易日起才算知道。
   最近一季同比 ≥25%，而且比上一季的同比高（一季比一季快）；去年同季 ≤0 的算不出同比，不算加速。另跑「只要 ≥25%」做对照。
   小条件：适合 = 成长股，别用 = 周期股（盈利最好时常是顶）。周期股 = 行业码在：采矿和油气 1000–1499、纸 2600–2699、化工 2800–2829 / 2860–2899、
   炼油 2900–2999、钢铁有色 3300–3399、工程机械 3530–3537、汽车 3710–3716、航运 4400–4499、航空 4510–4522。其余 = 适用。
   季报数从 2009 年前后才有 → 主测 2015–2021；2005–2014 只拿 2011–2014 的单子当参考（底子也只取这几年）。
"""
import os, sys, glob, gzip, json, importlib
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out")
S = importlib.import_module("选股工具_1206"); 行 = importlib.import_module("行业码_1206")
DING = S.DING; G, B, Z, A1 = S.G, S.B, S.Z, S.A1

def 周期(sic):
    r = [(1000, 1499), (2600, 2699), (2800, 2829), (2860, 2899), (2900, 2999), (3300, 3399), (3530, 3537), (3710, 3716), (4400, 4499), (4510, 4522)]
    return np.array([any(a <= x <= b for a, b in r) for x in sic])

def 季报(syms):
    uu = pd.concat([pd.read_csv(f, usecols=["year", "ticker", "cik"]) for f in sorted(glob.glob(os.path.join(ROOT, "universe_1107/universe_20*.csv.gz")))]).dropna()
    g = {k: v.sort_values("year") for k, v in uu[uu.year <= 2021].groupby("ticker")}; FD = os.path.join(ROOT, "fundamentals_ext"); out = {}
    for q, s in enumerate(syms):
        s = str(s); base, yr = (s.split("__")[0], int(s.split("__")[1][:4])) if "__" in s else (s, 9999)
        v = g.get(base); cik = None
        if v is not None:
            v = v[v.year <= yr]
            if len(v): cik = int(v.cik.iloc[-1])
        p = None
        for d in ([f"{base}__{cik}"] if cik else []) + [base]:
            f = os.path.join(FD, d, "fundamentals.json.gz")
            if os.path.exists(f): p = f; break
        if p is None: continue
        j = json.load(gzip.open(p))
        if cik and j.get("cik") and int(j["cik"]) != cik: continue
        rt = j["raw_tags"]; v = rt.get("us-gaap:EarningsPerShareDiluted|USD/shares") or rt.get("us-gaap:EarningsPerShareBasic|USD/shares")
        if not v: continue
        d = pd.DataFrame(v, columns=j["raw_tags_fields"]); d = d[d.start.notna() & d.end.notna() & d.filed.notna()]
        d["start"] = pd.to_datetime(d.start); d["end"] = pd.to_datetime(d.end); d["filed"] = pd.to_datetime(d.filed)
        d = d[((d.end - d.start).dt.days.between(80, 100)) & (d.filed <= "2021-12-31")]
        if not len(d): continue
        d = d.sort_values("filed").groupby("end", as_index=False).first().sort_values("end")
        # 同比：一年前（±20 天）那一季
        e = d.end.to_numpy(); val = d.val.to_numpy(float); fl = d.filed.to_numpy(); gr = np.full(len(d), np.nan)
        for i in range(len(d)):
            k = np.flatnonzero(np.abs((e[i] - e).astype("timedelta64[D]").astype(int) - 365) <= 20)
            if len(k) and val[k[0]] > 0: gr[i] = val[i] / val[k[0]] - 1
        # 这一季同比能算出来的那天 = 这一季和去年同季都报出来以后
        out[q] = pd.DataFrame(dict(end=e, filed=fl, 同比=gr))
    return out

if __name__ == "__main__":
    单 = []; 账 = []; 覆盖 = {}; rng = S.rng
    for 段, a in (("一", "2005-01-03"), ("二", "2015-01-02")):
        z = np.load(os.path.join(DING, f"数_{段}.npz"), allow_pickle=True); 数 = {k: z[k] for k in z.files}
        idx = 数["idx"].astype("datetime64[D]"); ev = pd.read_parquet(os.path.join(DING, f"突破_{段}.parquet")).reset_index(drop=True); nE = len(ev)
        cd = pd.read_parquet(os.path.join(DING, f"条件_{段}.parquet")).reset_index(drop=True)
        d0 = int(np.searchsorted(idx, np.datetime64(a))); d1 = len(idx) - 1; 段名 = "2005-2014" if 段 == "一" else "2015-2021"
        C = 数["C"]; M = 数["M"]; t = ev.t.to_numpy(np.int64); J = ev.j.to_numpy(np.int64); syms = list(数["syms"])
        sic = 行.行业码(syms); 大类 = np.where(sic > 0, sic // 100, -1)
        # ⑥ 板块
        R = np.full_like(C, np.nan); R[131:] = C[126:-5] / C[:-131] - 1; R[~M] = np.nan
        分化 = np.full(len(idx), np.nan); 板块排 = {};
        uniq_t = set(t.tolist())
        for d in range(131, len(idx)):
            r = R[d]; ok = np.isfinite(r) & (大类 > 0)
            if ok.sum() < 50: continue
            s = pd.Series(r[ok]).groupby(大类[ok]); med = s.median()[s.size() >= 5]
            if len(med) < 10: continue
            q = med.sort_values(); n5 = max(1, len(q) // 5); 分化[d] = q.iloc[-n5:].median() - q.iloc[:n5].median()
            if d in uniq_t:
                pr = med.rank(pct=True, ascending=False)  # 越小越强
                df = pd.DataFrame(dict(j=np.flatnonzero(ok), 类=大类[ok], r=r[ok])); df["板内名次"] = df.groupby("类").r.rank(ascending=False, method="first")
                df["板块排"] = df.类.map(pr); 板块排[d] = df.set_index("j")
        分化分位 = pd.Series(分化).rolling(504, min_periods=252).apply(lambda x: (x[:-1] < x[-1]).mean() if np.isfinite(x[-1]) else np.nan, raw=True).to_numpy()
        板排 = np.full(nE, np.nan); 板内 = np.full(nE, np.nan)
        for q_, (tt, jj) in enumerate(zip(t, J)):
            df = 板块排.get(tt)
            if df is not None and jj in df.index: 板排[q_] = df.at[jj, "板块排"]; 板内[q_] = df.at[jj, "板内名次"]
        f = {}; 适用 = {}
        for p in (0.2, 0.3, 0.4):
            k = f"⑥强板块龙头·板块前{int(p*100)}%"; f[k] = (板排 <= p) & (板内 <= 2)
            适用[k] = {f"板块分化≥过去两年{int(c*100)}分位": (分化分位[t] >= c, 分化分位[t] < c) for c in (0.5, 0.6, 0.7)}
        覆盖[段名] = {"事件有行业码pct": round(float((sic[J] > 0).mean() * 100), 1), "事件能排板块pct": round(float(np.isfinite(板排).mean() * 100), 1)}
        # ⑦ 盈利加速
        eps = 季报(syms); 周 = 周期(sic); 有码 = sic > 0
        g0 = np.full(nE, np.nan); g1 = np.full(nE, np.nan)
        for q_, (tt, jj) in enumerate(zip(t, J)):
            df = eps.get(jj)
            if df is None: continue
            known = df[df.filed + np.timedelta64(1, "D") < idx[tt]]  # 报出日第二天起才算知道
            known = known[known.end >= idx[tt] - np.timedelta64(200, "D")]  # 最近一季不能太旧
            if len(known) >= 1: g0[q_] = known.同比.iloc[-1]
            if len(known) >= 2: g1[q_] = known.同比.iloc[-2]
        覆盖[段名].update({"事件有季报同比pct": round(float(np.isfinite(g0).mean() * 100), 1)})
        f["⑦盈利加速·≥25%且比上季快"] = (g0 >= 0.25) & (g0 > g1)
        f["⑦盈利加速·只要≥25%（对照）"] = g0 >= 0.25
        for k in ("⑦盈利加速·≥25%且比上季快", "⑦盈利加速·只要≥25%（对照）"): 适用[k] = {"非周期股": (有码[J] & ~周[J], 周[J])}
        # 底子
        Q, _, ED, EF, EP, RPS, A0, _, _ = G.造单(数, ev, "老规矩", "老", 0); 老 = S.摊开(nE, Q, ED, EF, EP, RPS, A0)
        R_, P, D = B.单笔(老[0], 老[1], 老[2], 老[3], 老[5]); 底全 = 老[5] & (ev.强_老.to_numpy() <= 0.20) & np.isfinite(P)
        年 = idx[t].astype("datetime64[Y]").astype(int) + 1970
        大条件 = {"标普200": cd.标普200.to_numpy(), "带": cd.带.to_numpy(), "类别": cd.类别.to_numpy()}
        for k, fx in f.items():
            nm, 档 = k.split("·", 1)
            底 = 底全 & ((年 >= 2011) if (k.startswith("⑦") and 段 == "一") else True); 段标 = 段名 + ("（只取 2011–2014）" if (k.startswith("⑦") and 段 == "一") else "")
            g = S.格(P, R_, 底)
            单.append(dict(段=段标, 工具=nm, 档=档, 条件="全部", 加了笔数=int((底 & fx).sum()), 加了每笔pct=S.格(P, R_, 底 & fx).get("每笔pct"), 不加笔数=g["笔数"], 不加每笔pct=g["每笔pct"],
                         多多少=round(float(np.nanmean(P[底 & fx]) - np.nanmean(P[底])), 3) if (底 & fx).sum() else np.nan, 随机分位=S.随机分位(P, 底, fx)))
            for 条名, (适, 不适) in 适用[k].items():
                for side, m in (("适用", 适), ("不适用", 不适)):
                    g1_ = S.格(P, R_, 底 & m & fx); g0_ = S.格(P, R_, 底 & m)
                    单.append(dict(段=段标, 工具=nm, 档=档, 条件=f"{side}：{条名}", 加了笔数=g1_.get("笔数", 0), 加了每笔pct=g1_.get("每笔pct"), 加了赚钱占比=g1_.get("赚钱占比pct"), 加了利润因子=g1_.get("利润因子"),
                                 不加笔数=g0_.get("笔数", 0), 不加每笔pct=g0_.get("每笔pct"), 多多少=round(g1_["每笔pct"] - g0_["每笔pct"], 3) if g1_.get("笔数") and g0_.get("笔数") else np.nan,
                                 随机分位=S.随机分位(P, 底 & m, fx), 不到50笔=g1_.get("不到50笔", "")))
                real, pc = S.条件分位(P, 底, fx, 适, 不适)
                单.append(dict(段=段标, 工具=nm, 档=档, 条件=f"条件成立？适用减不适用：{条名}", 多多少=real, 随机分位=pc))
            for 大名, arr in 大条件.items():
                for v in [x for x in pd.unique(arr) if x != "不知道"]:
                    m = arr == v; g1_ = S.格(P, R_, 底 & m & fx); g0_ = S.格(P, R_, 底 & m)
                    单.append(dict(段=段标, 工具=nm, 档=档, 条件=f"大条件·{v}", 加了笔数=g1_.get("笔数", 0), 加了每笔pct=g1_.get("每笔pct"), 不加笔数=g0_.get("笔数", 0), 不加每笔pct=g0_.get("每笔pct"),
                                 多多少=round(g1_["每笔pct"] - g0_["每笔pct"], 3) if g1_.get("笔数") and g0_.get("笔数") else np.nan, 随机分位=S.随机分位(P, 底 & m, fx, 1000), 不到50笔=g1_.get("不到50笔", "")))
        # 账户（⑦ 在 2005–2014 不出账户：前六年没有数）
        a0前 = np.where(老[5], 数["ATR"][np.maximum(老[0][:, 0] - 1, 0), J], np.nan); K950 = -ev.adv60.fillna(0).to_numpy(); 一 = np.ones(nE)
        def 量(用):
            eq, npos, inv, ntr = Z.账户全(C, 老[0], 老[1], 老[2], 老[3], a0前, J, K950, 用, 一, 数["tb3"], d0, d1, 2, 0.0005, 1e9)
            m = A1.量(eq, idx, None, d0, d1); return dict(年化pct=m["年化pct"], 最深回撤pct=m["最深回撤pct"], 年化除以回撤=m["年化除以回撤"], 夏普=m["夏普"], 一年几笔=round(ntr / ((d1 - d0 + 1) / 252), 1))
        账.append(dict(段=段名, 工具="底子（不加）", 档="", 口径="", **量(底全)))
        for k, fx in f.items():
            if k.startswith("⑦") and 段 == "一": continue
            nm, 档 = k.split("·", 1); 账.append(dict(段=段名, 工具=nm, 档=档, 口径="处处都加", **量(底全 & fx)))
            for 条名, (适, 不适) in 适用[k].items(): 账.append(dict(段=段名, 工具=nm, 档=档, 口径=f"只在适用里加：{条名}", **量(底全 & (fx | ~适))))
        np.savez(os.path.join(OUT, f"后两样筛子_{段}.npz"), **{k: v for k, v in f.items()}, 板排=板排, 板内=板内, g0=g0, g1=g1, 分化分位=分化分位[t])
        print(段名, 覆盖[段名], flush=True)
    pd.DataFrame(单).to_csv(os.path.join(OUT, "后两样_单笔.csv"), index=False, encoding="utf-8-sig"); pd.DataFrame(账).to_csv(os.path.join(OUT, "后两样_账户.csv"), index=False, encoding="utf-8-sig")
    json.dump(覆盖, open(os.path.join(OUT, "后两样_覆盖.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1); print("DONE")
