# -*- coding: utf-8 -*-
"""《869》第四样（一）：把脾性当加分项，加在《543》《650》的「箱体突破、等回踩接」上，一种一种加，再合成分数。引擎外。
底子：《543》同一批票（632 只 2004 年就有数据的研发池个股 + 19 只 ETF）、同一批突破（之前至少 5 次走完的），等回踩挂在「合在一起的中位深度」，
     止损 = 成交那根针尖下 缓冲 × ATR，1.5R 平一半、剩下挪到成本，最多 120 天；另有「突破就追」（突破当天收盘进，止损 = 突破那根最低价下 缓冲 × ATR）。
脾性都只用突破那天以前的数（脾性_算法_1129.py 的事件，知道日 < 突破日）：
  ① 回踩比例：它自己之前走完的突破里回踩的比例（全部历史，同《543》）vs 同一天之前同类所有票的比例。高 → 等回踩；低 → 突破就追。
  ② 跳空：只管「突破那天是跳空高开 > 0.5 倍 ATR」的突破。它自己最近 24 个月「跳空当天补上」的比例（掺 k=50）≥ 一般的票 → 不追、等回踩；否则追。
  ③ 波动：它自己最近 24 个月每月底 ATR ÷ 收盘的中位数，在同一个月同类所有票里排第几：前三分之一 → 止损缓冲放宽到 0.75；后三分之一 → 收窄到 0.25；中间 0.5。
  ④ 冲过前高站不站得住：它自己最近 24 个月「冲过前高又收回」的比例（掺）比一般的票高 5 个百分点以上 → 追之前多等一天：第二天收盘还在上沿 + 0.3 倍 ATR 上面才进（第二天收盘进，止损 = 两天最低价下 0.5 倍 ATR），否则不追。
  分数（给「等回踩」的单子打分，0~3）：①回踩比例 ≥ 全体 +1；④冲过又收回 ≥ 一般的票 +1；②突破那天跳空高开且回补比例 ≥ 一般的票 +1。
三组对照：照它自己的；照全体的（所有票用同一个数，相当于原样）；换别的票的（同一天、同一类、有数的别的票的脾性，200 次）。
一般的票 = 《655》基准表（2005–2021 合起来；用到了后面几年的平均，算轻微的事后，写明）。"""
import os, sys, importlib.util, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out", "第四样"); os.makedirs(OUT, exist_ok=True)
def _imp(nm, p):
    sp = importlib.util.spec_from_file_location(nm, os.path.join(ROOT, p)); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
算 = _imp("算", "probe/脾性表_1129/脾性_算法_1129.py"); 甲 = 算.甲; F = _imp("F", "probe/每只票的脾气_1129/筛子加在突破上_859_1129.py")
RNG = np.random.default_rng(8690); K = 50; NREP = 200
H_跳 = 算.清单[7][0]; H_收回 = 算.清单[6][0]; H_波 = 算.清单[10][0]


def 结果(o, h, l, c, a14, t, lim, top, A):
    """一次突破的各种进法 → R。"""
    r = {}
    for buf in (0.25, 0.5, 0.75):
        r[f"等_{buf}"] = F.挂单(o, h, l, c, a14, t, lim, buf)[0]; r[f"追_{buf}"] = F.挂单(o, h, l, c, a14, t, -1.0, buf)[0]
    n = len(c)
    if t + 1 < n and np.isfinite(c[t + 1]) and c[t + 1] > top + 0.3 * A:
        S = min(l[t], l[t + 1]) - 0.5 * a14[t + 1]; r["追_等一天"] = F.出场(o, h, l, c, t + 1, c[t + 1], S)[0]
    else: r["追_等一天"] = np.nan                                       # 第二天没站住，不追
    return r


if __name__ == "__main__":
    B = pd.read_csv(os.path.join(ROOT, "probe/脾性表_1129/out/基准表.csv")); B = B[B.段 == "2005-2021"]
    基 = {(r.习惯, r.组): float(r.基准) for r in B.itertuples() if r.习惯 != 算.清单[15][0]}
    T = pd.read_parquet(os.path.join(ROOT, "probe/每只票的脾气_1129/out_甲/逐次.parquet")); T = T[(T.缓冲 == 0.5) & (T.之前次数 >= 5) & (T.类 != "币")]
    E0 = pd.read_parquet(os.path.join(ROOT, "probe/每只票的脾气_1129/out_甲/全部突破.parquet"))[["票", "日", "i", "L", "A"]]; T = T.merge(E0, on=["票", "日"], how="left")
    S = 甲.读数据(); S = {k: v for k, v in S.items() if v[0] != "币"}
    # 每只票的脾性事件（一次算全，后面按知道日截）
    EV = {}; A14 = {}
    for s, (cls, idx, o, h, l, c, v) in S.items():
        e = 算.日线习惯(s, idx, o, h, l, c, v, 0.40, None, None); EV[s] = {k: (g.知道日.to_numpy(), g.值.to_numpy(float)) for k, g in e[e.习惯.isin([H_跳, H_收回, H_波])].groupby("习惯")}
        pc = np.r_[np.nan, c[:-1]]; tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0); A14[s] = pd.Series(tr).rolling(14, min_periods=14).mean().to_numpy()
    def 窗(s, hb, d, 月=24):
        if hb not in EV[s]: return 0, np.nan
        kd, v = EV[s][hb]; d64 = np.datetime64(d); lo = np.datetime64(pd.Timestamp(d) - pd.DateOffset(months=月)); m = (kd < d64) & (kd > lo)
        return int(m.sum()), (float(np.median(v[m])) if hb == H_波 else float(v[m].mean())) if m.any() else np.nan
    rows = []
    for r in T.itertuples():
        cls, idx, o, h, l, c, v = S[r.票]; t = r.i; d = r.日; 组 = "ETF" if cls == "ETF" else "大票"
        rec = dict(票=r.票, 类=cls, 日=d, 段=("ETF" if cls == "ETF" else ("2005-2014" if d.year <= 2014 else "2015-2021")), 自己回踩比例=r.自己占比, 全体回踩比例=r.合占比,
                   跳空高开=bool(np.isfinite(r.A) and (o[t] - c[t - 1]) > 0.5 * r.A))
        for hb, nm in ((H_跳, "跳空补"), (H_收回, "冲过收回")):
            n, x = 窗(r.票, hb, d); b = 基[(hb, 组)]; rec[nm] = (n * x + K * b) / (n + K) if n else b; rec[nm + "_一般"] = b
        rec["波动"] = 窗(r.票, H_波, d)[1]
        rec.update(结果(o, h, l, c, A14[r.票], t, r.照合在一起_挂单, r.L, r.A)); rows.append(rec)
    X = pd.DataFrame(rows)
    X["波动档"] = X.groupby([X.日.dt.to_period("M"), "类"]).波动.transform(lambda z: pd.qcut(z.rank(method="first"), 3, labels=False) if z.notna().sum() >= 3 else np.nan)
    X.to_parquet(os.path.join(OUT, "逐次.parquet")); print("逐次", len(X), flush=True)

    def 成绩(x, 选):                                                      # 选：每次突破用哪一列的 R（NaN = 没成交 / 不做）
        r = np.array([x[c_].iat[i] if c_ else np.nan for i, c_ in enumerate(选)], float); r = r[np.isfinite(r)]
        return (len(r), r.mean() if len(r) else np.nan, r.sum())
    def 政策(x, 回踩比, 跳补, 波档, 收回):
        """按四条脾性分别给出：① 等 / 追；② 跳空高开时 等 / 追；③ 缓冲；④ 追要不要等一天。返回各条单独用时每次突破选哪一列。"""
        n = len(x); 一 = np.where(回踩比 >= x.全体回踩比例.to_numpy(), "等_0.5", "追_0.5")
        二 = np.where(x.跳空高开.to_numpy(), np.where(跳补 >= x.跳空补_一般.to_numpy(), "等_0.5", "追_0.5"), None)
        buf = np.where(波档 == 2, "0.75", np.where(波档 == 0, "0.25", "0.5")); 三等 = np.char.add("等_", buf.astype(str)); 三追 = np.char.add("追_", buf.astype(str))
        四 = np.where(收回 >= x.冲过收回_一般.to_numpy() + 0.05, "追_等一天", "追_0.5")
        return dict(一_回踩比例定等还是追=一, 二_跳空高开时定追不追=二, 三_波动定止损缓冲_等回踩=三等, 三_波动定止损缓冲_追=三追, 四_站不住前高就多等一天_追=四)
    rows = []
    for 段, x in X.groupby("段"):
        x = x.reset_index(drop=True); 自 = 政策(x, x.自己回踩比例.to_numpy(), x.跳空补.to_numpy(), x.波动档.to_numpy(), x.冲过收回.to_numpy())
        全 = 政策(x, x.全体回踩比例.to_numpy(), x.跳空补_一般.to_numpy(), np.full(len(x), 1.0), x.冲过收回_一般.to_numpy())
        # 换票：同一天同类别的别的突破里随机挑一个，借它的脾性（只借脾性，结果还是这一笔自己的）
        月 = x.日.dt.to_period("M").to_numpy(); 组们 = pd.Series(np.arange(len(x))).groupby(月).apply(np.array).to_dict()
        reps = {k: [] for k in 自}
        for q in range(NREP):
            j = np.array([RNG.choice(组们[m]) for m in 月]); 借 = x.iloc[j].reset_index(drop=True)
            p = 政策(x, 借.自己回踩比例.to_numpy(), 借.跳空补.to_numpy(), 借.波动档.to_numpy(), 借.冲过收回.to_numpy())
            for k in p: reps[k].append(成绩(x, p[k])[1] if k != "二_跳空高开时定追不追" else 成绩(x[x.跳空高开], p[k][x.跳空高开.to_numpy()])[1])
        for k in 自:
            m = x.跳空高开.to_numpy() if k.startswith("二") else np.ones(len(x), bool); xx = x[m].reset_index(drop=True)
            a = 成绩(xx, 自[k][m]); b = 成绩(xx, 全[k][m]); R = np.array(reps[k], float)
            rows.append(dict(段=段, 加哪一条=k, 突破次数=int(m.sum()), 照自己_笔数=a[0], 照自己_每笔R=round(a[1], 3), 照自己_总R=round(a[2], 1), 照全体_笔数=b[0], 照全体_每笔R=round(b[1], 3), 照全体_总R=round(b[2], 1),
                             换票_每笔R_中位=round(np.nanmedian(R), 3), 换票_5到95=f"{np.nanpercentile(R, 5):.3f}~{np.nanpercentile(R, 95):.3f}", 照自己排在换票第几分位=round((R < a[1]).mean() * 100, 1),
                             判定=("过（95 分位以上）" if (R < a[1]).mean() >= 0.95 else ("有苗头（75 分位以上）" if (R < a[1]).mean() >= 0.75 else "")), 样本="样本不够" if a[0] < 30 else ""))
        # 分数
        分 = (x.自己回踩比例 >= x.全体回踩比例).astype(int) + (x.冲过收回 >= x.冲过收回_一般).astype(int) + (x.跳空高开 & (x.跳空补 >= x.跳空补_一般)).astype(int)
        for sc in range(4):
            g = x[分 == sc]; r = g["等_0.5"].dropna(); rc = g["追_0.5"].dropna()
            rows.append(dict(段=段, 加哪一条=f"分数 {sc} 分（等回踩 / 追）", 突破次数=len(g), 照自己_笔数=len(r), 照自己_每笔R=round(r.mean(), 3) if len(r) else np.nan, 照自己_总R=round(r.sum(), 1),
                             照全体_笔数=len(rc), 照全体_每笔R=round(rc.mean(), 3) if len(rc) else np.nan, 照全体_总R=round(rc.sum(), 1), 样本="样本不够" if len(r) < 30 else ""))
        # 分数换票：借别人的脾性打分，看「高分的等回踩」每笔
        hi_own = x[分 >= 2]["等_0.5"].dropna().mean(); R = []
        for q in range(NREP):
            j = np.array([RNG.choice(组们[m]) for m in 月]); 借 = x.iloc[j].reset_index(drop=True)
            s2 = (借.自己回踩比例 >= x.全体回踩比例).astype(int) + (借.冲过收回 >= x.冲过收回_一般).astype(int) + (x.跳空高开 & (借.跳空补 >= x.跳空补_一般)).astype(int)
            R.append(x[s2 >= 2]["等_0.5"].dropna().mean())
        R = np.array(R); rows.append(dict(段=段, 加哪一条="分数 ≥2 分的等回踩，和换票打分比", 照自己_每笔R=round(hi_own, 3), 换票_每笔R_中位=round(np.nanmedian(R), 3), 换票_5到95=f"{np.nanpercentile(R, 5):.3f}~{np.nanpercentile(R, 95):.3f}",
                                          照自己排在换票第几分位=round((R < hi_own).mean() * 100, 1)))
        print(段, flush=True)
    A = pd.DataFrame(rows); A.to_csv(os.path.join(OUT, "表_箱体突破加脾性.csv"), index=False); pd.set_option("display.width", 260); pd.set_option("display.max_rows", 200); print(A.to_string(index=False)); print("DONE")
