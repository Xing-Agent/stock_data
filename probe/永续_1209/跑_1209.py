"""《1019》预备-永续 · 拿历史验三样（2026-12-09，北京时间）
① 默认做法（币版）的历史交易，扣掉当时真实资金费率前后成绩差多少
② 「资金费率高就不做多」三档，有没有用（和随机跳过同样多笔比）
③ 不同杠杆下，有多少笔会在到止损之前先被强平；止损那根 K 线穿过止损多远（插针余量）
④ 顺带：资金费率 + 持仓量 当「拥挤」提醒，之后 7 天怎么走

只读：market_ext_1105/币_15分钟线和资金费_1122/、market_ext_1105/币_持仓量和SOL_1123/
不动 engine/、skills_v2/。

默认做法（币版），照《961》对照 B 的写法搬到单个币上：
- 信号：日线（UTC 0 点切）收盘 > 前 20 天最高价（箱顶）。信号那天收盘才知道。
- 挂单：箱顶 − 0.5 × ATR14（信号那天收盘算好），挂 10 天。持仓或挂单中不接新信号。
- 成交：哪天最低价 ≤ 挂单价，按 min(开盘, 挂单价) 成交；成交时刻 = 当天第一根碰到挂单价的 15 分钟线。
- 止损：成交那天最低 − 0.5 × ATR（当天收盘才知道），第二天 0 点起生效。
- 出场：碰止损全走（开盘就越过按开盘价）；到 1.5 倍风险平一半、止损挪到进场价；最多拿 120 天。
- 同一根 15 分钟线上止损和目标都碰到，按先止损算。交易费每边 0.05%。
做空是镜像（跌破前 20 天最低价）。
"""
import sys, json
import numpy as np, pandas as pd

D = 'market_ext_1105/币_15分钟线和资金费_1122/'
OI = 'market_ext_1105/币_持仓量和SOL_1123/持仓量_Binance_1小时/'
OUT = 'probe/永续_1209/out/'
FEE = 0.0005
BOX, DEPTH, VALID, STOPK, TP, MAXD = 20, 0.5, 10, 0.5, 1.5, 120
MMR = 0.005      # 维持保证金率，Binance 第一档，待核
LEVS = [3, 5, 10, 20, 50]
RNG = np.random.default_rng(20261209)

SEGS = [('2019-09~2021-12', '2019-09-01', '2022-01-01'),
        ('2022', '2022-01-01', '2023-01-01'),
        ('2023~2026-11', '2023-01-01', '2026-12-01')]


def load(sym):
    import glob
    fs = sorted(glob.glob(f'{D}永续15分钟_Binance/{sym}_*.parquet'))
    b = pd.concat([pd.read_parquet(f) for f in fs]).sort_values('time_utc').reset_index(drop=True)
    b = b[['time_utc', 'open', 'high', 'low', 'close']]
    f = pd.read_csv(f'{D}资金费_Binance/{sym}USDT_资金费.csv')
    f['t'] = pd.to_datetime(f.time_utc, utc=True)
    return b, f


def daily(b):
    d = b.set_index('time_utc').resample('1D').agg({'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last'}).dropna()
    pc = d.close.shift()
    tr = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1)
    d['atr'] = tr.rolling(14).mean()
    d['boxH'] = d.high.rolling(BOX).max().shift()
    d['boxL'] = d.low.rolling(BOX).min().shift()
    return d


def gen_trades(d, side):
    """返回挂单成交的单子：信号日、成交日、进场价、止损。"""
    out, i, n = [], 0, len(d)
    idx = d.index
    while i < n - 1:
        r = d.iloc[i]
        if np.isnan(r.atr) or np.isnan(r.boxH):
            i += 1; continue
        sig = (r.close > r.boxH) if side == 1 else (r.close < r.boxL)
        if not sig:
            i += 1; continue
        lim = r.boxH - DEPTH * r.atr if side == 1 else r.boxL + DEPTH * r.atr
        filled = None
        for j in range(i + 1, min(i + 1 + VALID, n)):
            q = d.iloc[j]
            if (side == 1 and q.low <= lim) or (side == -1 and q.high >= lim):
                px = min(q.open, lim) if side == 1 else max(q.open, lim)
                stop = q.low - STOPK * q.atr if side == 1 else q.high + STOPK * q.atr
                filled = j
                out.append(dict(sig=idx[i], fill=idx[j], lim=lim, E=px, S=stop, atr_sig=r.atr))
                break
        if filled is None:
            i = i + VALID + 1
        else:
            i = filled + 1  # 出场后才能接新信号，下面在走完后再跳
            out[-1]['_j'] = filled
    return out


def walk(b, tr, side, E, S, t_fill_day, maxd=MAXD):
    """在 15 分钟线上走：返回 进场时刻、出场时刻、两半的出场价、止损那根的穿透、路径最低/最高（用于强平）。"""
    T = b.time_utc.values
    O, H, L, C = b.open.values, b.high.values, b.low.values, b.close.values
    d0 = np.datetime64(t_fill_day.tz_localize(None))
    k0 = np.searchsorted(T.astype('datetime64[ns]'), d0)
    day_end = d0 + np.timedelta64(1, 'D')
    # 成交时刻：当天第一根碰到挂单价的
    k = k0
    lim = tr['lim']
    while k < len(T) and T[k] < day_end:
        if (side == 1 and L[k] <= lim) or (side == -1 and H[k] >= lim):
            break
        k += 1
    k_in = min(k, len(T) - 1)
    k_stop_on = np.searchsorted(T.astype('datetime64[ns]'), day_end)
    k_last = np.searchsorted(T.astype('datetime64[ns]'), d0 + np.timedelta64(maxd + 1, 'D')) - 1
    k_last = min(k_last, len(T) - 1)
    R = abs(E - S)
    tp = E + side * TP * R
    stop, half_done, exits = S, False, []
    pathx = E   # 进场后到出场前的最不利价（多头看最低，空头看最高）
    overshoot = np.nan
    kk = k_in
    for kk in range(k_in, k_last + 1):
        # 进场那根：只算成交之后，最不利价从这根开始记
        adverse = L[kk] if side == 1 else H[kk]
        if kk >= k_stop_on:
            hit = (L[kk] <= stop) if side == 1 else (H[kk] >= stop)
            if hit:
                gap = (O[kk] <= stop) if side == 1 else (O[kk] >= stop)
                px = O[kk] if gap else stop
                overshoot = side * (stop - adverse) / E   # 这根穿过止损多远（占进场价）
                pathx = min(pathx, adverse) if side == 1 else max(pathx, adverse)
                rem = 1 if not half_done else 0.5
                exits.append((T[kk], px, rem, 'stop' if not half_done else 'be'))
                return k_in, exits, pathx, overshoot
            if (not half_done) and ((H[kk] >= tp) if side == 1 else (L[kk] <= tp)):
                exits.append((T[kk], tp, 0.5, 'tp1'))
                half_done = True
                pathx = min(pathx, adverse) if side == 1 else max(pathx, adverse)
                stop = E
                continue
        pathx = min(pathx, adverse) if side == 1 else max(pathx, adverse)
    rem = 1 if not half_done else 0.5
    exits.append((T[kk], C[kk], rem, 'time'))
    return k_in, exits, pathx, overshoot


def funding_cost(f, b, side, t_in, exits, E):
    """持仓期间每次结算：多头付 rate × 当时标记价/进场价（占进场名义金额），空头相反。返回 占进场价的比例（正=付出）。"""
    ft = f.t.values.astype('datetime64[ns]')
    rate = f.funding_rate.values
    mk = f.mark_price.values
    T = b.time_utc.values.astype('datetime64[ns]')
    C = b.close.values
    cost, t_prev, size = 0.0, np.datetime64(pd.Timestamp(t_in).tz_localize(None) if pd.Timestamp(t_in).tzinfo else t_in), 1.0
    segs = []
    for (te, px, frac, why) in exits:
        segs.append((t_prev, np.datetime64(te), size))
        size -= frac
        t_prev = np.datetime64(te)
    n_set = 0
    for (a, z, sz) in segs:
        lo, hi = np.searchsorted(ft, a, 'right'), np.searchsorted(ft, z, 'right')
        for q in range(lo, hi):
            m = mk[q]
            if not np.isfinite(m):
                kk = max(np.searchsorted(T, ft[q]) - 1, 0); m = C[kk]
            cost += side * rate[q] * sz * m / E
            n_set += 1
    return cost, n_set


def known_funding(f, t, n=9):
    """t 时刻已经结算的最近 n 次（3 天）平均，年化。"""
    ft = f.t.values.astype('datetime64[ns]')
    q = np.searchsorted(ft, np.datetime64(t.tz_localize(None) if t.tzinfo else t), 'right')
    r = f.funding_rate.values[max(q - n, 0):q]
    return r.mean() * 3 * 365 if len(r) else np.nan


def run(sym, side):
    b, f = load(sym)
    d = daily(b)
    raw = gen_trades(d, side)
    rows, busy_until = [], None
    for tr in raw:
        if busy_until is not None and tr['sig'] <= busy_until:
            continue
        E, S = tr['E'], tr['S']
        if side * (E - S) <= 0:
            continue
        k_in, exits, pathx, ovs = walk(b, tr, side, E, S, tr['fill'])
        t_in = b.time_utc.iloc[k_in]
        t_out = pd.Timestamp(exits[-1][0]).tz_localize('UTC')
        busy_until = t_out.normalize()
        Rw = abs(E - S) / E
        gross = sum(frac * side * (px - E) / E for (te, px, frac, why) in exits)
        fee = 2 * FEE
        fcost, nset = funding_cost(f, b, side, t_in.tz_localize(None), exits, E)
        rows.append(dict(sym=sym, side='多' if side == 1 else '空', sig=tr['sig'], t_in=t_in, t_out=t_out,
                         E=E, S=S, stop_pct=Rw, days=(t_out - t_in).total_seconds() / 86400,
                         R_gross=(gross - fee) / Rw, fund_pct=fcost, fund_R=-fcost / Rw, n_settle=nset,
                         R_net=(gross - fee - fcost) / Rw, tp1=any(e[3] == 'tp1' for e in exits),
                         how=exits[-1][3], adverse_pct=side * (E - pathx) / E, stop_overshoot_pct=ovs,
                         fund_known_ann=known_funding(f, tr['sig'] + pd.Timedelta(days=1))))
    return pd.DataFrame(rows), b, f, d


def stats(x, col):
    r = x[col]
    if len(r) == 0:
        return dict(笔数=0)
    w, l = r[r > 0], r[r <= 0]
    cum = r.cumsum(); dd = (cum - cum.cummax()).min()
    return dict(笔数=len(r), 胜率=round((r > 0).mean() * 100, 1),
                盈亏比=round(w.mean() / -l.mean(), 2) if len(w) and len(l) and l.mean() < 0 else np.nan,
                利润因子=round(w.sum() / -l.sum(), 2) if l.sum() < 0 else np.nan,
                每笔平均R=round(r.mean(), 3), 合计R=round(r.sum(), 2), 最深回撤R=round(dd, 2))


def seg(x, a, z):
    return x[(x.t_in >= pd.Timestamp(a, tz='UTC')) & (x.t_in < pd.Timestamp(z, tz='UTC'))]


def random_baseline(b, d, f, side, x, a, z, n_runs=200):
    """同一段里随机挑同样多个日子开盘进，止损宽度从真单子里抽，出场一样，扣费率。返回 每笔平均R（净）的分布。"""
    days = d.loc[(d.index >= pd.Timestamp(a, tz='UTC')) & (d.index < pd.Timestamp(z, tz='UTC'))].index[:-2]
    if len(x) == 0 or len(days) == 0:
        return np.array([])
    widths = x.stop_pct.values
    res = []
    for _ in range(n_runs):
        rr = []
        for dd in RNG.choice(days, size=len(x), replace=False):
            o = d.loc[dd, 'open']; w = RNG.choice(widths)
            E, S = o, o * (1 - side * w)
            tr = dict(lim=o)
            k_in, exits, _, _ = walk(b, tr, side, E, S, dd)
            gross = sum(frac * side * (px - E) / E for (te, px, frac, why) in exits)
            t_in = b.time_utc.iloc[k_in].tz_localize(None)
            fc, _ = funding_cost(f, b, side, t_in, exits, E)
            rr.append((gross - 2 * FEE - fc) / w)
        res.append(np.mean(rr))
    return np.array(res)


def liq_table(x):
    """每档杠杆：逐仓强平线距离 ≈ 1/L − MMR（多空近似对称）。
    A 结构上止损在强平线外（止损距离 ≥ 强平距离）；B 其中真的碰到强平线；
    C 止损在强平线内，但止损那根 K 线穿过去碰到了强平线（插针 / 滑点能打到）。"""
    out = []
    for L in LEVS:
        liqd = 1 / L - MMR
        A = x.stop_pct >= liqd
        B = A & (x.adverse_pct >= liqd)
        stopbar_low = x.stop_pct + x.stop_overshoot_pct.fillna(0)
        C = (~A) & x.stop_overshoot_pct.notna() & (stopbar_low >= liqd)
        out.append(dict(杠杆=L, 强平距离pct=round(liqd * 100, 2), 笔数=len(x),
                        止损在强平线外=int(A.sum()), 其中真被强平=int(B.sum()),
                        止损在线内但止损那根插针碰到强平=int(C.sum()),
                        合计会先被强平=int(B.sum() + C.sum()),
                        占比pct=round((B.sum() + C.sum()) / max(len(x), 1) * 100, 1),
                        止损一次亏掉保证金pct_中位=round(x.stop_pct.median() * L * 100, 0)))
    return pd.DataFrame(out)


def crowd(sym, b, f):
    o = pd.read_parquet(f'{OI}{sym}USDT_1小时.parquet')[['time_utc', 'open_interest_usdt', 'open_interest_coin']]
    o = o.set_index('time_utc').resample('1D').last()
    c = b.set_index('time_utc').close.resample('1D').last()
    ff = f.set_index('t').funding_rate.resample('1D').mean()
    df = pd.DataFrame({'close': c, 'fund3d_ann': ff.rolling(3).mean() * 3 * 365, 'oi': o.open_interest_coin}).dropna()
    df['oi7'] = df.oi / df.oi.shift(7) - 1
    df['ret7'] = df.close.shift(-7) / df.close - 1
    df = df.dropna()
    df['费率档'] = pd.cut(df.fund3d_ann, [-9, 0, 0.1, 0.3, 9], labels=['<0', '0~10%', '10~30%', '>30%'])
    df['持仓量7天'] = pd.cut(df.oi7, [-9, 0, 0.1, 9], labels=['减少', '增0~10%', '增>10%'])
    g = df.groupby(['费率档', '持仓量7天'], observed=True).ret7.agg(天数='count', 之后7天平均=lambda s: round(s.mean() * 100, 2),
                                                                中位=lambda s: round(s.median() * 100, 2),
                                                                上涨占比=lambda s: round((s > 0).mean() * 100, 1))
    base = dict(天数=len(df), 之后7天平均=round(df.ret7.mean() * 100, 2), 中位=round(df.ret7.median() * 100, 2),
                上涨占比=round((df.ret7 > 0).mean() * 100, 1))
    return g.reset_index(), base, df


def main():
    import os
    os.makedirs(OUT, exist_ok=True)
    allx, rep = [], {}
    for sym in ['BTC', 'ETH']:
        for side in [1, -1]:
            x, b, f, d = run(sym, side)
            allx.append(x)
            key = f'{sym}_{"多" if side == 1 else "空"}'
            rep[key] = {}
            for name, a, z in SEGS + [('全部', '2019-09-01', '2026-12-01')]:
                s = seg(x, a, z)
                rb = random_baseline(b, d, f, side, s, a, z, n_runs=100) if name != '全部' else np.array([])
                pct = round((rb < s.R_net.mean()).mean() * 100, 0) if len(rb) and len(s) else None
                rep[key][name] = dict(扣费率前=stats(s, 'R_gross'), 扣费率后=stats(s, 'R_net'),
                                      平均每笔费率R=round(s.fund_R.mean(), 3) if len(s) else None,
                                      持仓天数中位=round(s.days.median(), 1) if len(s) else None,
                                      随机每笔平均R中位=round(float(np.median(rb)), 3) if len(rb) else None,
                                      扣费后排在随机第几分位=pct)
            if side == 1:
                # 「资金费率高就不做多」三档
                rep[key]['费率过滤'] = {}
                for th in [0.20, 0.30, 0.45]:
                    for name, a, z in SEGS + [('全部', '2019-09-01', '2026-12-01')]:
                        s = seg(x, a, z)
                        skip = s.fund_known_ann > th
                        kept = s[~skip]
                        # 随机跳过同样多笔，1000 次
                        k = int(skip.sum())
                        rs = []
                        for _ in range(1000):
                            if len(s) == 0: break
                            m = np.zeros(len(s), bool)
                            if k: m[RNG.choice(len(s), k, replace=False)] = True
                            rs.append(s.R_net.values[~m].sum())
                        rs = np.array(rs)
                        rep[key]['费率过滤'][f'>{int(th*100)}%|{name}'] = dict(
                            跳过笔数=k, 跳过的那些每笔平均R=round(s[skip].R_net.mean(), 3) if k else None,
                            留下=stats(kept, 'R_net'), 不过滤合计R=round(s.R_net.sum(), 2),
                            过滤后合计R=round(kept.R_net.sum(), 2),
                            随机跳同样多笔合计R中位=round(float(np.median(rs)), 2) if len(rs) else None,
                            过滤排在随机第几分位=round(float((rs < kept.R_net.sum()).mean() * 100), 0) if len(rs) and k else None)
            lt = liq_table(x)
            lt.to_csv(f'{OUT}杠杆先强平_{key}.csv', index=False, encoding='utf-8-sig')
            rep[key]['杠杆'] = lt.to_dict('records')
            ov = x.stop_overshoot_pct.dropna()
            rep[key]['止损那根穿过止损多远pct'] = dict(笔数=len(ov), 中位=round(ov.median() * 100, 2) if len(ov) else None,
                                                  p90=round(ov.quantile(.9) * 100, 2) if len(ov) else None,
                                                  p95=round(ov.quantile(.95) * 100, 2) if len(ov) else None,
                                                  最大=round(ov.max() * 100, 2) if len(ov) else None)
            rep[key]['止损宽度pct'] = dict(中位=round(x.stop_pct.median() * 100, 2), p10=round(x.stop_pct.quantile(.1) * 100, 2),
                                         p90=round(x.stop_pct.quantile(.9) * 100, 2))
        g, base, _ = crowd(sym, b, f)
        g.to_csv(f'{OUT}拥挤_{sym}.csv', index=False, encoding='utf-8-sig')
        rep[f'{sym}_拥挤'] = dict(全部日子=base, 分档=g.to_dict('records'))
    X = pd.concat(allx)
    X.to_csv(f'{OUT}逐笔.csv', index=False, encoding='utf-8-sig')
    json.dump(rep, open(f'{OUT}汇总.json', 'w'), ensure_ascii=False, indent=1, default=str)
    print('ok', len(X))


if __name__ == '__main__':
    main()
