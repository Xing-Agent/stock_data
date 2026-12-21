# -*- coding: utf-8 -*-
"""《1067》第 2、3、5、6 样。收盘价成交，现金按 3 个月国债利率每天计息，不算手续费和税。美股只到 2021-12-31。"""
import pandas as pd, numpy as np, json
P = pd.read_parquet("out/日线.parquet"); D = P.index
RC = (P["利率"].ffill().fillna(0) / 100 / 252).values
R = {k: P[k].pct_change().values for k in ["SPY", "QQQ", "BTC", "ETH"]}
R["现金"] = RC

def 指标(eq, idx):
    eq = np.asarray(eq); n = len(eq) / 252; ann = eq[-1] ** (1 / n) - 1
    pk = np.maximum.accumulate(eq); dd = eq / pk - 1
    longest = cur = 0
    for x in dd:
        cur = cur + 1 if x < -1e-12 else 0; longest = max(longest, cur)
    s = pd.Series(eq, index=idx); y = s.resample("YE").last(); y = pd.concat([pd.Series([eq[0]], index=[idx[0]]), y]).pct_change().dropna()
    r = np.diff(eq) / eq[:-1]
    return dict(年化=ann * 100, 最深亏损=dd.min() * 100, 最长水下天数=longest, 最差一年=y.min() * 100, 最差年份=int(y.idxmin().year), 年化波动=np.std(r) * np.sqrt(252) * 100)

# ---------------- 2. 再平衡
def 跑组合(w, i0, i1, rule, band=None):
    keys = list(w); tgt = np.array([w[k] for k in keys]); hold = tgt.copy(); eq = [1.0]; n_reb = 0; last = D[i0]
    for t in range(i0 + 1, i1 + 1):
        r = np.array([0.0 if np.isnan(R[k][t]) else R[k][t] for k in keys])
        hold = hold * (1 + r); v = hold.sum(); eq.append(eq[0] * v / 1.0 if False else v); cur = hold / v
        d = D[t]; do = False
        if rule == "从不调": do = False
        elif rule == "每季": do = d.quarter != last.quarter
        elif rule == "每年": do = d.year != last.year
        elif rule == "半年看一次偏5点": do = (d.month - 1) // 6 != (last.month - 1) // 6 or d.year != last.year
        elif rule.startswith("只看偏离"): do = np.max(np.abs(cur - tgt)) >= band / 100
        if rule == "半年看一次偏5点" and do: do = np.max(np.abs(cur - tgt)) >= 0.05
        if do: hold = tgt * v; n_reb += 1
        last = d
    return np.array(eq), n_reb, dict(zip(keys, (hold / hold.sum()).round(3)))

def idx(a, b): return int(np.searchsorted(D, pd.Timestamp(a))), int(np.searchsorted(D, pd.Timestamp(b), side="right") - 1)
RULES = [("半年看一次偏5点", None), ("每季", None), ("每年", None), ("只看偏离3点", 3), ("只看偏离5点", 5), ("只看偏离10点", 10), ("从不调", None)]
rows = []
for nm, w, periods in [("SPY75+现金20+比特币5", {"SPY": .75, "现金": .20, "BTC": .05}, [("2015-07–2021", "2015-07-21", "2021-12-31")]),
                       ("SPY75+现金25（没有币的年份）", {"SPY": .75, "现金": .25}, [("2000–2010", "2000-01-03", "2010-12-31"), ("2011–2021", "2011-01-03", "2021-12-31")]),
                       ("SPY60+QQQ20+现金20", {"SPY": .6, "QQQ": .2, "现金": .2}, [("2000–2010", "2000-01-03", "2010-12-31"), ("2011–2021", "2011-01-03", "2021-12-31")])]:
    for pn, a, b in periods:
        i0, i1 = idx(a, b)
        for rule, band in RULES:
            eq, n, fw = 跑组合(w, i0, i1, rule, band)
            rows.append(dict(组合=nm, 时间段=pn, 做法=rule, 调了几次=n, 期末占比=json.dumps(fw, ensure_ascii=False), **指标(eq, D[i0:i1 + 1])))
pd.DataFrame(rows).round(2).to_csv("out/2_再平衡.csv", index=False, encoding="utf-8-sig")

# ---------------- 3. 一笔大钱：一次买 vs 分几个月买（每个月初滚动；未投的钱拿国债利息）
rows = []
for asset in ["SPY", "QQQ"]:
    px = P[asset]; starts = px.dropna().resample("MS").first().index
    for sched_nm, sched in [("分3个月 40/30/30", [.4, .3, .3]), ("分6个月 等分", [1 / 6] * 6), ("分12个月 等分", [1 / 12] * 12)]:
        for H in [12, 24]:
            for st in starts:
                t0 = int(np.searchsorted(D, st)); 
                if t0 >= len(D) or np.isnan(px.iloc[t0]): continue
                tend_d = D[t0] + pd.DateOffset(months=H); tend = int(np.searchsorted(D, tend_d))
                if tend >= len(D): continue
                lump = px.iloc[tend] / px.iloc[t0]
                cash = 1.0; units = 0.0; tt = t0
                buy_days = [int(np.searchsorted(D, D[t0] + pd.DateOffset(months=k))) for k in range(len(sched))]
                for t in range(t0, tend + 1):
                    if t > t0: cash *= 1 + RC[t]
                    for k, bd in enumerate(buy_days):
                        if bd == t: amt = sched[k] * 1.0; amt = min(amt, cash) if k < len(sched) - 1 else cash; units += amt / px.iloc[t]; cash -= amt
                dca = units * px.iloc[tend] + cash
                rows.append(dict(资产=asset, 分批=sched_nm, 看几个月后=H, 起点=str(D[t0].date()), 一次买=lump, 分批买=dca, 差=(lump - dca) * 100))
d3 = pd.DataFrame(rows); d3.to_csv("out/3_一次买vs分批_逐月.csv", index=False, encoding="utf-8-sig")
s3 = d3.groupby(["资产", "分批", "看几个月后"]).agg(起点数=("差", "size"), 一次买赢的比例=("差", lambda x: (x > 0).mean() * 100), 平均差=("差", "mean"), 中位差=("差", "median"),
                                             一次买最差那一成=("差", lambda x: x.quantile(.1)), 一次买最好那一成=("差", lambda x: x.quantile(.9)), 最差一次=("差", "min")).reset_index()
s3.round(2).to_csv("out/3_一次买vs分批_汇总.csv", index=False, encoding="utf-8-sig")

# ---------------- 5. 账户里放币（每季调回；另跑从不调）
rows = []
for coin_nm, coins, start in [("比特币", {"BTC": 1}, "2015-07-21"), ("比特币+以太坊各半", {"BTC": .5, "ETH": .5}, "2016-05-18")]:
    i0, i1 = idx(start, "2021-12-31")
    for x in [0, .05, .10, .15]:
        for rule in ["每季", "从不调"]:
            w = {"SPY": 1 - x}; w.update({k: x * v for k, v in coins.items()})
            eq, n, fw = 跑组合(w, i0, i1, rule)
            # 风险贡献：用每季调回后的固定权重近似，日收益协方差
            keys = list(w); Rm = np.column_stack([np.nan_to_num(R[k][i0 + 1:i1 + 1]) for k in keys]); wv = np.array([w[k] for k in keys])
            C = np.cov(Rm.T) if len(keys) > 1 else np.array([[np.var(Rm)]]); pv = wv @ C @ wv
            contrib = {k: (wv[j] * (C @ wv)[j] / pv * 100) for j, k in enumerate(keys)} if pv > 0 else {}
            coin_share = sum(v for k, v in contrib.items() if k in coins)
            rows.append(dict(币=coin_nm, 起点=start, 币占几成=int(x * 100), 做法=rule, 币贡献的波动占比=round(coin_share, 1), **指标(eq, D[i0:i1 + 1])))
pd.DataFrame(rows).round(2).to_csv("out/5_放币.csv", index=False, encoding="utf-8-sig")

# ---------------- 6. 大跌后减 20%：之后 3/6/12 个月比不减好还是坏
px = P["SPY"]; v = px.values; hi = np.maximum.accumulate(v); dd = v / hi - 1
eps = []; t = 0; n = len(v)
while t < n:
    if dd[t] < 0:
        s = t
        while t < n and dd[t] < 0: t += 1
        e = t  # 收复（或到期末）的下标
        eps.append((s, min(e, n) - 1, e < n))
    t += 1
rows = []
for s, e, rec in eps:
    seg = dd[s:e + 1]; deep = seg.min(); peak_i = s - 1
    for th in [.10, .12, .15]:
        hit = np.where(seg <= -th)[0]
        if len(hit) == 0: continue
        t0 = s + hit[0]
        r = dict(门槛=int(th * 100), 前高日=str(D[peak_i].date()), 触发日=str(D[t0].date()), 这一轮最深=round(deep * 100, 1), 收复了=rec)
        for m in [3, 6, 12]:
            t1 = int(np.searchsorted(D, D[t0] + pd.DateOffset(months=m)))
            if t1 >= n: r["%d个月后_减了比不减多（点）" % m] = None; continue
            eq_r = v[t1] / v[t0] - 1; cash_r = np.prod(1 + RC[t0 + 1:t1 + 1]) - 1
            r["%d个月后_减了比不减多（点）" % m] = round(0.2 * (cash_r - eq_r) * 100, 2)
            r["%d个月后_SPY涨跌" % m] = round(eq_r * 100, 1)
        rows.append(r)
d6 = pd.DataFrame(rows); d6["这一轮是"] = pd.cut(-d6.这一轮最深, [0, 20, 35, 100], labels=["回调（最深不到 20%）", "熊市（20%~35%）", "大熊市（35% 以上）"])
d6.to_csv("out/6_大跌后减仓_逐次.csv", index=False, encoding="utf-8-sig")
print(d6.to_string())
