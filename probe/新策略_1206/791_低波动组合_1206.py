# -*- coding: utf-8 -*-
"""《790》第 1 样 → 报告《791》：低波动组合（Ang 等 2006；Baker 等 2011；规则照《824》第一件第 3 类）。engine/ 不动。

下单那一刻知道什么：
  · 调仓日 t = 每季第一个交易日。用 t−1 收盘为止的数：t−1 那天的标普成分（《338》成分表对到面板）、过去 L 天日收益（含分红）的波动率。
  · t 日开盘按等权买卖。t 日开盘价下单那一刻看得到，不用 t 日收盘价、最高最低价。
  · 两次调仓之间不动；持仓中途退市（被收购）= 按最后收盘价变现金拿到下次调仓；破产 = 归零。
规则：成分里波动最低的 N 只等权；已持有的只要还在前 B 名（B = 1.5×N，N=20 时 B=30）就留，不够 N 只从低往高补。
相邻档：N = 15 / 20 / 30；L = 126 / 252。滑点单边 5 / 15 个基点（按换手的那部分扣）。
疑似坏点：任何一只票某天收盘对前收 ≥ 1.8 倍或 ≤ 1/1.8 → 那天收益当 0（破产归零那根除外），持仓里碰到几次报出来。
随机对照：同样的调仓日、同样的成分池、同样 N 和留名规则，排名换成随机数，重抽 200 次。
用法：python3 791_低波动组合_1206.py
"""
import io, json, os, sys, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import 公共_1206 as G

t0 = time.time()
days, syms, P = G.读面板()
O, C, D, V = P["open"], P["close"], P["div"], P["volume"]; del P
nd, ns = C.shape
ADV = pd.DataFrame(C * V).rolling(20, min_periods=15).mean().to_numpy(np.float32)
mem, 计 = G.成分矩阵(days, syms, C, ADV); del ADV, V
up, spy_tr = G.标普状态(days)
up_prev = np.r_[False, up[:-1]]

# 日收益（含分红），坏点当 0
pc = np.vstack([np.full((1, ns), np.nan, np.float32), C[:-1]])
with np.errstate(invalid="ignore", divide="ignore"):
    ratio = C / pc
    R = (C + D) / pc - 1
    bad = ((ratio >= 1.8) | (ratio <= 1 / 1.8)) & (C > 0)
    R[bad] = 0.0
    ON = (O + D) / pc - 1                      # 隔夜（老持仓吃这一段，含当天除息）
    ON[bad] = 0.0
    ID = C / O - 1                             # 开盘到收盘（新持仓吃这一段）
    ID[bad] = 0.0
R = R.astype(np.float32); del ratio, pc
print("准备好", round(time.time() - t0), flush=True)

# 波动率（用到 t−1 为止）
def 波动(L):
    Rv = pd.DataFrame(np.where(np.isfinite(R), R, np.nan))
    sd = Rv.rolling(L, min_periods=int(L * 0.9)).std().to_numpy(np.float32)
    return sd
SD = {L: 波动(L) for L in (126, 252)}
print("波动率好了", round(time.time() - t0), flush=True)

q = pd.Series(days.quarter, index=days)
调日 = [i for i in range(1, nd) if days[i].quarter != days[i - 1].quarter or i == 1]


def 跑(seg, N, L, rng=None):
    a, b = (pd.Timestamp(x) for x in G.段[seg])
    ii = [i for i in 调日 if a <= days[i] <= b]
    end = int(days.searchsorted(b, side="right")) - 1
    B = int(round(1.5 * N))
    hold = np.array([], int); w = np.array([], float); cash = 1.0
    r_out = []; d_out = []; to_out = []; 坏点 = 0; 笔 = 0; 天_持仓 = []
    for k, t in enumerate(ii):
        nxt = ii[k + 1] if k + 1 < len(ii) else end + 1
        # —— 调仓：t−1 的成分和波动率
        el = np.flatnonzero(mem[t - 1] & np.isfinite(SD[L][t - 1]) & np.isfinite(O[t]) & (O[t] > 0))
        if rng is None: score = SD[L][t - 1, el]
        else: score = rng.random(len(el))
        order = el[np.argsort(score, kind="stable")]
        rank = {j: r for r, j in enumerate(order)}
        keep = [j for j in hold if j in rank and rank[j] < B]
        new = list(keep)
        for j in order:
            if len(new) >= N: break
            if j not in new: new.append(j)
        new = np.array(new, int)
        # 老持仓先吃隔夜，再在开盘换
        tot = w.sum() + cash
        if len(hold):
            on = ON[t, hold].astype(float); on = np.where(np.isfinite(on), on, 0.0)
            坏点 += int(bad[t, hold].sum())
            w = w * (1 + on)
        tot1 = w.sum() + cash
        old = dict(zip(hold.tolist(), w.tolist()))
        nw = np.full(len(new), tot1 / max(len(new), 1))
        换 = sum(abs(nw[m] - old.get(j, 0.0)) for m, j in enumerate(new)) + sum(v for j, v in old.items() if j not in set(new.tolist())) + 0.0
        笔 += sum(1 for j in new if j not in old)
        hold, w, cash = new, nw, 0.0
        idr = ID[t, hold].astype(float); idr = np.where(np.isfinite(idr), idr, 0.0); 坏点 += int(bad[t, hold].sum())
        w = w * (1 + idr)
        r_out.append((w.sum() + cash) / tot - 1); d_out.append(days[t]); to_out.append(换 / tot1)
        # —— 持有到下次调仓前一天
        for s in range(t + 1, nxt):
            tot = w.sum() + cash
            r = R[s, hold].astype(float)
            gone = ~np.isfinite(r)            # 没价了：按最后收盘变现金
            if gone.any():
                cash += w[gone].sum(); hold = hold[~gone]; w = w[~gone]; r = r[~gone]
            坏点 += int(bad[s, hold].sum())
            w = w * (1 + r)
            r_out.append((w.sum() + cash) / tot - 1); d_out.append(days[s]); to_out.append(0.0)
        天_持仓.append(len(hold))
    return np.array(r_out), pd.DatetimeIndex(d_out), np.array(to_out), dict(坏点=坏点, 笔=笔, 平均持有只数=float(np.mean(天_持仓)))


def 成绩(r, d, to, slip):
    rn = r - to * slip * 1e-4
    eq = np.cumprod(1 + rn)
    yr = G.每年(rn, d); pf, wr, nm = G.月度(rn, d)
    iu = up_prev[days.get_indexer(d)]
    return dict(年化=G.年化(eq, d), 最深回撤=G.最深回撤(eq), 月利润因子=pf, 月胜率=wr, 月数=nm,
                年换手_买加卖=float(to.sum() / ((d[-1] - d[0]).days / 365.25)), 最差一年=float(yr.min()), 最差一年是=int(yr.idxmin()),
                每年={int(k): float(v) for k, v in yr.items()}, 分状态=G.分状态(rn, iu)), rn


结果 = {"口径": __doc__.strip(), "成分覆盖_每年平均": {}, "档": {}, "随机": {}, "标普含分红同期": {}}
for seg, (a, b) in G.段.items():
    c = 计.loc[a:b]; 结果["成分覆盖_每年平均"][seg] = c.groupby(c.index.year).mean().round(1).to_dict(orient="index")
    m = (days >= pd.Timestamp(a)) & (days <= pd.Timestamp(b)); x = spy_tr[m]
    rr = np.r_[0, x[1:] / x[:-1] - 1]; eq = np.cumprod(1 + rr)
    结果["标普含分红同期"][seg] = dict(年化=G.年化(eq, days[m]), 最深回撤=G.最深回撤(eq), 每年={int(k): float(v) for k, v in G.每年(rr, days[m]).items()}, 只作参照="不拿它判输赢")
    for N in (15, 20, 30):
        for L in (126, 252):
            r, d, to, ex = 跑(seg, N, L)
            for slip in (5, 15):
                s_, rn = 成绩(r, d, to, slip)
                结果["档"][f"{seg}|N{N}|L{L}|滑{slip}"] = {**s_, **ex}
            print(seg, N, L, round(结果["档"][f"{seg}|N{N}|L{L}|滑5"]["年化"], 4), round(time.time() - t0), flush=True)
    # 随机对照（默认档 N20 L252）
    rng = np.random.default_rng(791); rs = []
    for rep in range(200):
        r, d, to, ex = 跑(seg, 20, 252, rng)
        s5, _ = 成绩(r, d, to, 5); s15, _ = 成绩(r, d, to, 15)
        rs.append((s5["年化"], s5["最深回撤"], s15["年化"], s5["分状态"]["标普200上"]["年化"], s5["分状态"]["标普200下"]["年化"]))
    rs = np.array(rs)
    def 分位(col, v): return float((rs[:, col] < v).mean())
    me = 结果["档"][f"{seg}|N20|L252|滑5"]; me15 = 结果["档"][f"{seg}|N20|L252|滑15"]
    结果["随机"][seg] = dict(次数=200, 年化_中位_滑5=float(np.median(rs[:, 0])), 年化_5到95分位=[float(np.percentile(rs[:, 0], 5)), float(np.percentile(rs[:, 0], 95))],
                          最深回撤_中位=float(np.median(rs[:, 1])), 年化_中位_滑15=float(np.median(rs[:, 2])),
                          标普200上年化_中位=float(np.median(rs[:, 3])), 标普200下年化_中位=float(np.median(rs[:, 4])),
                          默认档年化排在随机的分位_滑5=分位(0, me["年化"]), 默认档年化排在随机的分位_滑15=分位(2, me15["年化"]),
                          默认档最深回撤比随机浅的比例=float((rs[:, 1] < me["最深回撤"]).mean()),
                          标普200上_分位=分位(3, me["分状态"]["标普200上"]["年化"]), 标普200下_分位=分位(4, me["分状态"]["标普200下"]["年化"]))
    print(seg, "随机好了", round(time.time() - t0), flush=True)

io.open(os.path.join(HERE, "out", "791_结果_1206.json"), "w", encoding="utf-8").write(json.dumps(结果, ensure_ascii=False, indent=1, default=float))
print("完", round(time.time() - t0))
