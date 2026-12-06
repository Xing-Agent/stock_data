# -*- coding: utf-8 -*-
"""《790》第 2 样 → 报告《792》：应计项（盈利含金量，Sloan 1996；规则照《824》第一件第 4 类）。engine/ 不动。

下单那一刻知道什么：
  · 调仓日 t = 每季第一个交易日，t 日开盘下单。
  · 池子：t−1 收盘为止 60 日均成交额排前 1000（普通股；退市库里名字带 ETF / 权证 / 票据 / SPAC 单位的不算）。
  · 行业：剔「金融」「公用事业」（market_ext_1105/行业分类_1120.csv 的一级行业）。⚠ 这张表只有现在的分类，不是当时的；
    退市库补进来的票没有行业，也没有财报（下一条），所以本来就进不了。
  · 财报：fundamentals_ext 的 SEC 结构化财报，只用 pit_eligible 的版本，并且「能看到的时间」（10-Q / 10-K 在 SEC 的受理时间）
    早于 t 日 13:30 UTC（美东 9:30 开盘）。同一期有多个版本，取 t 之前最后能看到的那版。
    ⚠ 受理时间一般比财报新闻稿晚几天到几周 —— 只会更晚知道，不会偷看。
  · 应计项 =（过去四个季度净利润 − 过去四个季度经营现金流）÷ 平均总资产。
    过去四个季度（TTM）：有年报那期就用年报；否则 = 上一年报 + 今年累计 − 去年同期累计（现金流量表多是年初累计数）。
    净利润和经营现金流要用同一个报告期末；平均总资产 =（这期末 + 一年前期末）÷ 2，一年前没有就只用这期末（计数报出来）。
    最近的报告期末离 t 超过 270 天的不用（多半已经不交了）。
规则：池子里应计项最低的一成。
  · 甲版（学术原版）：最低一成整篮子等权（相邻档：最低 5% / 10% / 20%）。
  · 乙版（照《824》字面「最低一成里买 20~30 只」）：取应计项最低的 25 只等权（相邻档 20 / 25 / 30 只）。
  两版都每季调；两次调仓之间不动；中途退市按最后收盘价变现金，破产归零。滑点单边 5 / 15 个基点。
疑似坏点：任何一只票某天收盘对前收 ≥ 1.8 倍或 ≤ 1/1.8 → 那天收益当 0（破产归零那根除外），持仓里碰到几次报出来。
随机对照：同样调仓日、同一个「有应计项数据」的池子、同样只数（整篮子版按当季篮子只数），重抽 200 次。
用法：python3 792_应计项_1206.py
"""
import io, json, os, re, sys, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, HERE)
import 公共_1206 as G

t0 = time.time()
days, syms, P = G.读面板()
O, C, D, V = P["open"], P["close"], P["div"], P["volume"]; del P
nd, ns = C.shape
up, spy_tr = G.标普状态(days); up_prev = np.r_[False, up[:-1]]
ADV60 = pd.DataFrame(C * V).rolling(60, min_periods=40).mean().to_numpy(np.float32); del V

# 普通股：退市库按名字剔
总 = pd.read_csv(os.path.join(ROOT, "market_ext_1105/退市股日线_1121/总表.csv"), dtype=str)
非普 = re.compile(r"\bETF\b|\bETN\b|ISHARES|PROSHARES|SPDR|POWERSHARES|DIREXION|\bINDEX\b|WARRANT|\bWTS?\b|\bNOTES?\b|UNIT 1 COM|UNITS? 1 COM|UTS 1 COM|MITTS|\bFUND\b|\bTRUST UNIT", re.I)
坏名 = set(总.loc[总["公司名"].fillna("").str.contains(非普), "代码"])
普通 = np.array([s not in 坏名 for s in syms])
行 = pd.read_csv(os.path.join(ROOT, "market_ext_1105/行业分类_1120.csv"), dtype=str)
行业 = dict(zip(行["代码"], 行["一级行业"]))
剔行业 = np.array([行业.get(s, 行业.get(s.split("__")[0], "")) in ("金融", "公用事业") for s in syms])
有行业 = np.array([(s in 行业) or (s.split("__")[0] in 行业) for s in syms])

# 收益（同 791）
pc = np.vstack([np.full((1, ns), np.nan, np.float32), C[:-1]])
with np.errstate(invalid="ignore", divide="ignore"):
    ratio = C / pc; R = (C + D) / pc - 1
    bad = ((ratio >= 1.8) | (ratio <= 1 / 1.8)) & (C > 0); R[bad] = 0.0
    ON = (O + D) / pc - 1; ON[bad] = 0.0
    ID = C / O - 1; ID[bad] = 0.0
del ratio, pc, D
print("面板好了", round(time.time() - t0), flush=True)

# ---------- 财报 → 每个调仓日的应计项 ----------
F = pd.read_parquet(os.path.join(HERE, "out", "792_财报长表_1206.parquet"))
F["天"] = (F["期末"] - F["期初"]).dt.days
ix = {s: j for j, s in enumerate(syms)}
F = F[F["目录"].isin(ix)]
E = {}
for (d, m), g in F.groupby(["目录", "科目"], sort=False):
    E.setdefault(d, {})[m] = (g["期初"].values.astype("datetime64[D]"), g["期末"].values.astype("datetime64[D]"),
                              g["能看到"].values.astype("datetime64[m]"), g["值"].to_numpy(float), g["主表"].to_numpy(int))
del F
D1 = np.timedelta64(1, "D")


def 最新版(rec, T):
    ps, pe, av, v, pr = rec; m = (av < T) & (pe >= (T.astype("datetime64[D]") - 900 * D1))
    if not m.any(): return None
    ps, pe, av, v, pr = ps[m], pe[m], av[m], v[m], pr[m]
    key = {}; 级 = {}
    for a, b, c, x, z in zip(ps, pe, av, v, pr):     # 主表那版优先；同一来源取最后能看到的
        k = (a, b)
        if k not in key or (z, c) >= 级[k]: key[k] = (c, x); 级[k] = (z, c)
    return key


def ttm(key, P):
    """key: {(期初, 期末): (能看到, 值)}；返回 P 这个期末的过去四季合计，算不出返回 None。"""
    fy = [x for (a, b), (c, x) in key.items() if b == P and not np.isnat(a) and 330 <= (b - a) / D1 <= 380]
    if fy: return fy[0]
    for (a, b), (c, x) in key.items():
        if b != P or np.isnat(a): continue
        d = (b - a) / D1
        if not (70 <= d <= 300): continue
        fye = a - D1
        prevfy = [y for (a2, b2), (c2, y) in key.items() if not np.isnat(a2) and abs((b2 - fye) / D1) <= 10 and 330 <= (b2 - a2) / D1 <= 380]
        prevy = [y for (a2, b2), (c2, y) in key.items() if not np.isnat(a2) and abs((b2 - (b - 365 * D1)) / D1) <= 15 and abs((b2 - a2) / D1 - d) <= 20]
        if prevfy and prevy: return prevfy[0] + x - prevy[0]
    return None


def 资产(key, P):
    cur = [x for (a, b), (c, x) in key.items() if abs((b - P) / D1) <= 5]
    if not cur: return None, False
    pr = [x for (a, b), (c, x) in key.items() if abs((b - (P - 365 * D1)) / D1) <= 20]
    return ((cur[0] + pr[0]) / 2, True) if pr else (cur[0], False)


def 应计项(j, T):
    e = E.get(syms[j])
    if not e or len(e) < 3: return None
    kn, kc, ka = (最新版(e[m], T) for m in ("NetIncome", "OperatingCashFlow", "TotalAssets"))
    if not kn or not kc or not ka: return None
    Ts = T.astype("datetime64[D]")
    Ps = sorted({b for (a, b) in kc if (Ts - b) / D1 <= 270 and b <= Ts}, reverse=True)
    for Pq in Ps:
        n = ttm(kn, Pq); c = ttm(kc, Pq)
        if n is None or c is None: continue
        A, 两端 = 资产(ka, Pq)
        if A is None or A <= 0: continue
        return (n - c) / A, 两端
    return None


调日 = [i for i in range(1, nd) if days[i].quarter != days[i - 1].quarter and days[i] >= pd.Timestamp("2009-07-01")]
池 = {}; 覆盖 = []
for t in 调日:
    T = np.datetime64(days[t].strftime("%Y-%m-%d") + "T13:30")
    ok = 普通 & np.isfinite(ADV60[t - 1]) & np.isfinite(O[t]) & (O[t] > 0)
    el = np.flatnonzero(ok); top = el[np.argsort(-ADV60[t - 1, el], kind="stable")[:1000]]
    非金 = top[~剔行业[top]]
    acc = {}; 一端 = 0
    for j in 非金:
        r = 应计项(j, T)
        if r is not None and np.isfinite(r[0]):
            acc[j] = r[0]; 一端 += (not r[1])
    池[t] = acc
    覆盖.append(dict(调仓日=str(days[t].date()), 前1000=len(top), 剔金融公用后=len(非金), 无行业=int((~有行业[top]).sum()),
                   有应计项=len(acc), 资产只有一端=一端))
    print(days[t].date(), len(非金), len(acc), round(time.time() - t0), flush=True)
覆盖 = pd.DataFrame(覆盖); 覆盖.to_csv(os.path.join(HERE, "out", "792_每季池子和覆盖_1206.csv"), index=False, encoding="utf-8-sig")
够 = 覆盖[覆盖["有应计项"] >= 0.6 * 覆盖["剔金融公用后"]]
起够 = 够["调仓日"].iloc[0] if len(够) else None
print("从这天起够（有应计项 ≥ 剔金融公用后的 60%）：", 起够, flush=True)


def 选(t, 版, 档, rng=None, 只数=None):
    acc = 池.get(t, {})
    if not acc: return np.array([], int)
    js = np.array(list(acc)); v = np.array([acc[j] for j in js])
    if rng is not None:
        k = 只数 if 只数 is not None else 0
        return rng.choice(js, size=min(k, len(js)), replace=False)
    o = js[np.argsort(v, kind="stable")]
    if 版 == "甲": return o[:max(1, int(round(len(o) * 档)))]
    return o[:档]


def 跑(seg, 版, 档, rng=None, 只数表=None):
    a, b = (pd.Timestamp(x) for x in G.段[seg])
    a = max(a, pd.Timestamp(起够))
    ii = [i for i in 调日 if a <= days[i] <= b]
    end = int(days.searchsorted(b, side="right")) - 1
    hold = np.array([], int); w = np.array([], float); cash = 1.0
    r_out = []; d_out = []; to_out = []; 坏点 = 0; 笔 = 0; n持 = []; 篮 = {}
    for k, t in enumerate(ii):
        nxt = ii[k + 1] if k + 1 < len(ii) else end + 1
        new = 选(t, 版, 档, rng, None if 只数表 is None else 只数表.get(t, 0)); 篮[t] = len(new)
        tot = w.sum() + cash
        if len(hold):
            on = ON[t, hold].astype(float); on = np.where(np.isfinite(on), on, 0.0); 坏点 += int(bad[t, hold].sum()); w = w * (1 + on)
        tot1 = w.sum() + cash
        old = dict(zip(hold.tolist(), w.tolist())); ns_ = set(new.tolist())
        nw = np.full(len(new), tot1 / max(len(new), 1))
        换 = sum(abs(nw[m] - old.get(j, 0.0)) for m, j in enumerate(new)) + sum(v for j, v in old.items() if j not in ns_)
        笔 += sum(1 for j in new if j not in old)
        hold, w, cash = new, nw, 0.0 if len(new) else tot1
        if len(hold):
            idr = ID[t, hold].astype(float); idr = np.where(np.isfinite(idr), idr, 0.0); 坏点 += int(bad[t, hold].sum()); w = w * (1 + idr)
        r_out.append((w.sum() + cash) / tot - 1); d_out.append(days[t]); to_out.append(换 / tot1)
        for s in range(t + 1, nxt):
            tot = w.sum() + cash; r = R[s, hold].astype(float); gone = ~np.isfinite(r)
            if gone.any(): cash += w[gone].sum(); hold = hold[~gone]; w = w[~gone]; r = r[~gone]
            坏点 += int(bad[s, hold].sum()); w = w * (1 + r)
            r_out.append((w.sum() + cash) / tot - 1); d_out.append(days[s]); to_out.append(0.0)
        n持.append(len(hold))
    return np.array(r_out), pd.DatetimeIndex(d_out), np.array(to_out), dict(坏点=坏点, 笔=笔, 平均持有只数=float(np.mean(n持)) if n持 else 0), 篮


def 成绩(r, d, to, slip):
    rn = r - to * slip * 1e-4; eq = np.cumprod(1 + rn); yr = G.每年(rn, d); pf, wr, nm = G.月度(rn, d)
    return dict(起=str(d[0].date()), 止=str(d[-1].date()), 年化=G.年化(eq, d), 最深回撤=G.最深回撤(eq), 月利润因子=pf, 月胜率=wr, 月数=nm,
                年换手_买加卖=float(to.sum() / ((d[-1] - d[0]).days / 365.25)), 最差一年=float(yr.min()), 最差一年是=int(yr.idxmin()),
                每年={int(k): float(v) for k, v in yr.items()}, 分状态=G.分状态(rn, up_prev[days.get_indexer(d)]))


结果 = {"口径": __doc__.strip(), "从这天起够": 起够, "覆盖_见csv": "out/792_每季池子和覆盖_1206.csv", "档": {}, "随机": {}, "标普含分红同期": {}}
for seg in ("一", "二"):
    a = max(pd.Timestamp(G.段[seg][0]), pd.Timestamp(起够)); b = pd.Timestamp(G.段[seg][1])
    m = (days >= a) & (days <= b); x = spy_tr[m]; rr = np.r_[0, x[1:] / x[:-1] - 1]; eq = np.cumprod(1 + rr)
    结果["标普含分红同期"][seg] = dict(起=str(days[m][0].date()), 年化=G.年化(eq, days[m]), 最深回撤=G.最深回撤(eq),
                                 每年={int(k): float(v) for k, v in G.每年(rr, days[m]).items()}, 只作参照="不拿它判输赢")
    for 版, 档们 in (("甲", (0.05, 0.10, 0.20)), ("乙", (20, 25, 30))):
        for 档 in 档们:
            r, d, to, ex, 篮 = 跑(seg, 版, 档)
            for slip in (5, 15):
                结果["档"][f"{seg}|{版}|{档}|滑{slip}"] = {**成绩(r, d, to, slip), **ex}
            print(seg, 版, 档, round(结果["档"][f"{seg}|{版}|{档}|滑5"]["年化"], 4), round(time.time() - t0), flush=True)
            if (版, 档) in (("甲", 0.10), ("乙", 25)):
                rng = np.random.default_rng(792); rs = []
                for rep in range(200):
                    r2, d2, to2, _, _ = 跑(seg, 版, 档, rng, 篮)
                    s5 = 成绩(r2, d2, to2, 5); s15 = 成绩(r2, d2, to2, 15)
                    rs.append((s5["年化"], s5["最深回撤"], s15["年化"], s5["分状态"]["标普200上"]["年化"], s5["分状态"]["标普200下"]["年化"]))
                rs = np.array(rs); me = 结果["档"][f"{seg}|{版}|{档}|滑5"]; me15 = 结果["档"][f"{seg}|{版}|{档}|滑15"]
                def 分位(c, v): return float((rs[:, c] < v).mean())
                结果["随机"][f"{seg}|{版}|{档}"] = dict(次数=200, 年化_中位_滑5=float(np.median(rs[:, 0])), 年化_5到95分位=[float(np.percentile(rs[:, 0], 5)), float(np.percentile(rs[:, 0], 95))],
                    最深回撤_中位=float(np.median(rs[:, 1])), 年化_中位_滑15=float(np.median(rs[:, 2])),
                    标普200上年化_中位=float(np.median(rs[:, 3])), 标普200下年化_中位=float(np.median(rs[:, 4])),
                    本档年化排在随机的分位_滑5=分位(0, me["年化"]), 本档年化排在随机的分位_滑15=分位(2, me15["年化"]),
                    本档最深回撤比随机浅的比例=float((rs[:, 1] < me["最深回撤"]).mean()),
                    标普200上_分位=分位(3, me["分状态"]["标普200上"]["年化"]), 标普200下_分位=分位(4, me["分状态"]["标普200下"]["年化"]))
                print(seg, 版, 档, "随机好了", round(time.time() - t0), flush=True)

io.open(os.path.join(HERE, "out", "792_结果_1206.json"), "w", encoding="utf-8").write(json.dumps(结果, ensure_ascii=False, indent=1, default=float))
print("完", round(time.time() - t0))
