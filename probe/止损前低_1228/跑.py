"""《1725》第二节 →《1727》：止损要不要放到前低下面。
进场 = 等回踩第 1 层（和《1605》《1641》同一批：美股 18,777 / 7,740 笔）；比特币照同一套规则在 2017–2021 日线上重新找（Coinbase，只读到 2021-12-31）。
A = 现在的止损（0.618 线下 0.5ATR，等于 multi_levels 的 far − 0.5ATR；整数关口那一步没模拟）。
B(k) = 止损下面 1 倍 ATR 以内有「最近 20 天（到信号日为止）的最低点」，就把止损挪到那个低点下 k 倍 ATR（k=0.1/0.25/0.5）；没有就不动。
每笔冒的钱一样（股数跟着止损重算），所以成绩一律按「每笔冒险的钱」当 1 来算（R）。
走法两种：① 卡上写的：到第一目标卖一半，剩下止损挪到成本，之后收盘跌破 20 日线全走（最多 120 天）；② 《1641》甲：到第一目标卖一半、剩下挪成本、15 天时间止损。单边 5bp。
不碰 engine/，2022 年以后不读。"""
import os, sys, numpy as np, pandas as pd
from numba import njit
ROOT = "/home/claude/stock_data"; HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, f"{ROOT}/probe/历史上出现过几次_1214"); import 回放 as R
FEE = 0.0005

@njit(cache=True)
def 卖(O, H, L, C, MA, ed, E, S, T1, 走法):
    """返回 (R, 是否整笔打止损, 打止损那天)。走法 0 = 卡上写的（20 日线），1 = 15 天时间止损。"""
    n = len(C); R0 = E - S
    if not (R0 > 0): return np.nan, 0, -1
    cost = FEE * E
    if L[ed] <= S: return (min(O[ed], S) if False else S - E - cost - FEE * S) / R0, 1, ed
    pos = 1.0; stop = S; half = False; pnl = 0.0; last = ed
    for d in range(ed + 1, n):
        if not np.isfinite(C[d]): continue
        last = d; o = O[d] if np.isfinite(O[d]) else C[d]
        if L[d] <= stop:
            px = min(o, stop); pnl += pos * (px - E); cost += FEE * pos * px
            full = 1 if not half else 0; pos = 0.0
            return (pnl - cost) / R0, full, d
        if not half and H[d] >= T1:
            px = max(o, T1); pnl += 0.5 * (px - E); cost += FEE * 0.5 * px; pos = 0.5; half = True; stop = max(stop, E)
        if 走法 == 0 and half and np.isfinite(MA[d]) and C[d] < MA[d]:
            pnl += pos * (C[d] - E); cost += FEE * pos * C[d]; pos = 0.0; break
        if (走法 == 1 and d - ed >= 15) or d - ed >= 120:
            pnl += pos * (C[d] - E); cost += FEE * pos * C[d]; pos = 0.0; break
    if pos > 0: pnl += pos * (C[last] - E); cost += FEE * pos * C[last]
    return (pnl - cost) / R0, 0, last

def 新止损(S, a, low20, k):
    m = np.isfinite(low20) & (low20 <= S) & (low20 >= S - a)
    return np.where(m, low20 - k * a, S), m

def 跑一批(O2, H2, L2, C2, J, T, Ey, Sy, Ty, a, tag):
    """O2.. 是 (天, 票) 矩阵；J 票号，T 信号日。"""
    out = []
    MA = pd.DataFrame(C2).rolling(20).mean().to_numpy()
    low20 = np.array([np.nanmin(L2[max(0, t - 19):t + 1, j]) for j, t in zip(J, T)])
    for 名, k in (("A 现在的", None), ("B 挪到前低下 0.1ATR", 0.1), ("B 挪到前低下 0.25ATR（主）", 0.25), ("B 挪到前低下 0.5ATR", 0.5)):
        S2, m = (Sy, np.zeros(len(Sy), bool)) if k is None else 新止损(Sy, a, low20, k)
        for 走法, wn in ((0, "卡上写的走法（20 日线）"), (1, "15 天时间止损")):
            r = np.empty(len(J)); fs = np.zeros(len(J), np.int64); sd = np.zeros(len(J), np.int64)
            for i in range(len(J)):
                j = J[i]; r[i], fs[i], sd[i] = 卖(O2[:, j], H2[:, j], L2[:, j], C2[:, j], MA[:, j], T[i] + 1, Ey[i], S2[i], Ty[i], 走法)
            # 被扫后 10 天内收盘回到买价以上
            back = np.array([fs[i] == 1 and np.nanmax(C2[sd[i] + 1:sd[i] + 11, J[i]], initial=-np.inf) >= Ey[i] for i in range(len(J))])
            out.append(dict(批=tag, 止损=名, 走法=wn, J=J, ED=T + 1, SD=sd, r=r, 全打止损=fs, 回来了=back, 挪了=m, 止损距离pct=(Ey - S2) / Ey))
    return out

def 指标(d, 年):
    r = d["r"]; ok = np.isfinite(r); r = r[ok]; pos = r[r > 0]; neg = r[r < 0]
    # 回撤：按卖出那天把 R 累加
    s = pd.Series(r).groupby(d["SD"][ok]).sum().sort_index().cumsum(); dd = float((s - s.cummax()).min()) if len(s) else 0.0
    fs = d["全打止损"][ok] == 1
    return dict(笔数=int(ok.sum()), 挪了止损的占比=round(100 * d["挪了"][ok].mean(), 1), 平均止损距离pct=round(100 * np.mean(d["止损距离pct"][ok]), 2),
                胜率_整笔赚钱=round(100 * (r > 0).mean(), 1), 每笔平均R=round(r.mean(), 3), 利润因子=round(pos.sum() / -neg.sum(), 3) if len(neg) else None,
                整笔打止损占比=round(100 * fs.mean(), 1), 被扫后10天内收盘回到买价=round(100 * d["回来了"][ok][fs].mean(), 1) if fs.any() else None,
                最深回撤R=round(dd, 1), 每年平均R=round(r.sum() / 年, 1))

if __name__ == "__main__":
    rows = []; 逐 = []
    S1 = pd.read_parquet(f"{ROOT}/probe/整套重测_1215/第1层_信号日.parquet")
    for 段, 段名, 年 in (("一", "美股 2005–2014", 10), ("二", "美股 2015–2021", 7)):
        z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True); O, H, L, C = (z[x].astype(float) for x in ("O", "H", "L", "C"))
        s = S1[S1.段 == 段].sort_values(["j", "si", "T"]).reset_index(drop=True); s["trig"] = s.H_T + .05 * s.a
        s["E"] = np.where(s.O_次日 > s.trig, np.where(s.O_次日 - s.trig <= .3 * s.a, s.O_次日, np.nan), np.where(s.H_次日 >= s.trig, s.trig, np.nan))
        x = s[(s.振幅倍ATR >= .6) & np.isfinite(s.E)].groupby(["j", "si"], sort=False).head(1)
        res = 跑一批(O, H, L, C, x.j.values.astype(np.int64), x["T"].values.astype(np.int64), x.E.values, x.止损价.values, x.第一目标价.values, x.a.values, 段名)
        for d in res: rows.append(dict(批=段名, 止损=d["止损"], 走法=d["走法"], **指标(d, 年))); 逐.append(d)
        print(段名, len(x), flush=True)
    # ---- 比特币：同一套找信号（一_找信号.py 的规则，单只序列）----
    b = pd.read_csv(f"{ROOT}/probe/Lin复盘对照_1122/BTC日线_Coinbase.csv", parse_dates=["t"]); b = b[b.t <= "2021-12-31"].reset_index(drop=True)
    O, H, L, C, V = (b[k].to_numpy(float) for k in ("open", "high", "low", "close", "volume"))
    pc = np.r_[C[0], C[:-1]]; TR = np.maximum.reduce([H - L, np.abs(H - pc), np.abs(L - pc)])
    hs, ls = R.摆动(H, L); hidx = np.flatnonzero(hs); lidx = np.flatnonzero(ls); st = None; done = set(); sig = []
    for t in range(len(C)):
        if st is not None:
            near, far, S, T1, a = st["near"], st["far"], st["S"], st["T1"], st["a"]; rg = H[t] - L[t]
            if L[t] <= near and L[t] >= far - 0.25 * a and C[t] >= far and rg >= 0.6 * a and t + 1 < len(C) and not st.get("进了"):
                p1 = (min(O[t], C[t]) - L[t]) >= 0.45 * rg and (C[t] - L[t]) >= 0.45 * rg
                p2 = C[t] > O[t] and (H[t] - C[t]) <= 0.25 * rg and C[t] > C[t - 1]
                p3 = C[t] > O[t] and H[t] <= H[t - 1] and L[t] >= L[t - 1] and V[t] < V[t - 1]
                if p1 or p2 or p3:
                    trig = H[t] + 0.05 * a; e = (O[t + 1] if O[t + 1] - trig <= 0.3 * a else np.nan) if O[t + 1] > trig else (trig if H[t + 1] >= trig else np.nan)
                    if np.isfinite(e): sig.append((t, e, S, T1, a)); st["进了"] = True
        ws = t - 240 + 1; p = None
        if ws >= 0:
            a = TR[t - 13:t + 1].mean()
            if a > 0:
                p = R.计划("long", t, ws, H, L, C, TR, hidx[(hidx >= ws + 5) & (hidx <= t - 5)], lidx[(lidx >= ws + 5) & (lidx <= t - 5)], a)
        good = p is not None and p["ok"]
        if st is not None:
            if good and p["si"] == st["si"]:
                rng = p["ev"] - p["sv"]; st.update(near=p["ev"] - 0.5 * rng, far=p["far"], S=p["stop"], T1=p["t1"], a=a); st["天"] += 1
                if st["天"] > 60: done.add(st["si"]); st = None
            else: done.add(st["si"]); st = None
        if st is None and good and p["si"] not in done:
            rng = p["ev"] - p["sv"]; st = dict(si=p["si"], near=p["ev"] - 0.5 * rng, far=p["far"], S=p["stop"], T1=p["t1"], a=a, 天=0)
    sig = np.array(sig); print("比特币", len(sig))
    if len(sig):
        M = lambda v: v.reshape(-1, 1)
        res = 跑一批(M(O), M(H), M(L), M(C), np.zeros(len(sig), np.int64), sig[:, 0].astype(np.int64), sig[:, 1], sig[:, 2], sig[:, 3], sig[:, 4], "比特币 2017–2021")
        for d in res: rows.append(dict(批="比特币 2017–2021", 止损=d["止损"], 走法=d["走法"], **指标(d, 5))); 逐.append(d)
        pd.DataFrame(dict(信号日=b.t.iloc[sig[:, 0].astype(int)].dt.date.values, 进场=sig[:, 1].round(2), 止损A=sig[:, 2].round(2), 第一目标=sig[:, 3].round(2),
                          A_R=[d for d in 逐 if d["批"].startswith("比特币") and d["止损"].startswith("A") and "20" in d["走法"]][0]["r"].round(2), B025_R=[d for d in 逐 if d["批"].startswith("比特币") and "0.25" in d["止损"] and "20" in d["走法"]][0]["r"].round(2))).to_csv(os.path.join(HERE, "比特币逐笔.csv"), index=False)
    T_ = pd.DataFrame(rows); T_.to_csv(os.path.join(HERE, "表_止损前低.csv"), index=False); pd.to_pickle(逐, os.path.join(HERE, "逐笔.pkl"))
    pd.set_option("display.width", 300); pd.set_option("display.max_columns", 30); print(T_.to_string())
