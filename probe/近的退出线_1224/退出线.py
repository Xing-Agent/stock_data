"""主-策略 12-24 11:25：拿着赚钱的票，退出线离现价太远，要不要加一条近的（报告 1602）。
持仓来源：《1116》等回踩第 1 层的真单（同样的进场日、进场价），进场后不设目标、不设时间止损，只按「保护线」管：
  保护线 = 卡里 _hold_stop：下方最近支撑（近 250 根里左右各 5 根的摆动低点按 0.5ATR 并档、低于现价的最高一档）− 0.5ATR，贴整数关口就往下让 0.15ATR；
  没有支撑就用现价 − 2ATR。每天收盘重算，只往上挪不往下（用户每天来问，线不会自己往下放）。收盘跌破就在收盘全走。
起点 t*：进场后第一次「收盘比进场价高 10% 以上、且保护线离收盘超过 10%」的那天（在这之前已经被保护线打掉的不算）。
从 t* 起比：现行 = 只用保护线全走；三种「先走一半」（剩一半照现行）：
  A 收盘跌破最近支撑（每天重算，只往上挪）；B 收盘跌破 20 日线；C 收盘比 t* 以来最高收盘低 2 / 3 / 4 个 ATR（当天 14 日 ATR）。
都在当天收盘走，最多拿 250 个交易日。进出各 5 个基点。
随机对照：同一笔单，在 t* 到现行出场之间随便挑一天先走一半（×200），看「先走一半」的规则比随便哪天走一半好不好。只读到 2021-12-31。"""
import os, sys, numpy as np, pandas as pd
ROOT = "/home/claude/stock_data"; HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, f"{ROOT}/probe/历史上出现过几次_1214"); sys.path.insert(0, f"{ROOT}/probe/工具箱按个股行情_1212")
import 回放 as R, 行情标签 as G
FEE = 0.0005

def 保护线和支撑(d, H, L, C, TR, lidx):
    a = np.nanmean(TR[d - 13:d + 1]); ws = max(0, d - 249)
    if not (a > 0) or not np.isfinite(C[d]): return -np.inf, np.nan, np.nan
    li = lidx[(lidx >= ws) & (lidx <= d - 5)]
    sup = [v for v, c, i in R.并档([(i, L[i]) for i in li], .5 * a) if v < C[d]]
    if not sup: return C[d] - 2 * a, np.nan, a
    s1 = max(sup); line = s1 - .5 * a
    if not np.isfinite(line): return -np.inf, np.nan, a
    step = 1 if line < 20 else (5 if line < 200 else 10); nn = round(line / step) * step
    if nn > 0 and abs(line - nn) < .15 * a: line = nn - .15 * a
    return line, s1, a

def 一笔(e, E, H, L, C, TR, MA, lidx, T):
    """返回 None 或 dict：t*、各规则的出场。"""
    line = -np.inf; ts = -1
    for d in range(e, min(T, e + 250)):
        if not np.isfinite(C[d]): continue
        ln, s1, a = 保护线和支撑(d, H, L, C, TR, lidx); line = max(line, ln)
        if d > e and C[d] < line: return None                    # 还没到起点就被保护线打掉了
        if C[d] >= 1.10 * E and line < 0.90 * C[d]: ts = d; break
    if ts < 0: return None
    # 从 t* 往后：每天的保护线（只升）、最近支撑（只升）、20 日线、t* 以来最高收盘、ATR
    end = min(T - 1, e + 250); line_t = line; s1_t = -np.inf; hiC = C[ts]
    half = {"A 跌破最近支撑": -1, "B 跌破 20 日线": -1, "C 回落 2ATR": -1, "C 回落 3ATR": -1, "C 回落 4ATR": -1}
    out = -1; path = []
    for d in range(ts, end + 1):
        if not np.isfinite(C[d]): continue
        ln, s1, a = 保护线和支撑(d, H, L, C, TR, lidx)
        if d > ts:
            if C[d] < line_t: out = d; break
            if half["A 跌破最近支撑"] < 0 and np.isfinite(s1_t) and C[d] < s1_t: half["A 跌破最近支撑"] = d
            if half["B 跌破 20 日线"] < 0 and np.isfinite(MA[d]) and C[d] < MA[d]: half["B 跌破 20 日线"] = d
            for m in (2, 3, 4):
                k = f"C 回落 {m}ATR"
                if half[k] < 0 and C[d] <= hiC - m * a: half[k] = d
        line_t = max(line_t, ln); hiC = max(hiC, C[d])
        if np.isfinite(s1): s1_t = max(s1_t, s1)
        path.append(d)
    if out < 0: out = path[-1]
    return dict(ts=ts, out=out, half=half)

def 赚(E0, p0, ph, pout, h):
    """以 t* 收盘为基准、一整份的盈亏（% of t* 价）：h 有效就一半在 ph 走、一半在 pout 走。含卖出成本。"""
    if h is None: return (pout * (1 - FEE) - p0) / p0 * 100
    return (0.5 * ph * (1 - FEE) + 0.5 * pout * (1 - FEE) - p0) / p0 * 100

if __name__ == "__main__":
    S1 = pd.read_parquet(f"{ROOT}/probe/整套重测_1215/第1层_信号日.parquet"); rows = []; 逐笔 = []
    段名 = {"一": "2005–2014", "二": "2015–2021"}
    for 段 in ("一", "二"):
        z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True); O, H, L, C = (z[x].astype(float) for x in ("O", "H", "L", "C")); idx = pd.to_datetime(z["idx"])
        RG = G.周线30(C, z["idx"]); T = len(idx); MA = pd.DataFrame(C).rolling(20).mean().to_numpy()
        s = S1[S1.段 == 段].sort_values(["j", "si", "T"]).reset_index(drop=True); s["trig"] = s.H_T + .05 * s.a
        Ev = np.where(s.O_次日 > s.trig, np.where(s.O_次日 - s.trig <= .3 * s.a, s.O_次日, np.nan), np.where(s.H_次日 >= s.trig, s.trig, np.nan))
        m = (s.振幅倍ATR >= .6) & np.isfinite(Ev); x = s[m].assign(E=Ev[m]).groupby(["j", "si"], sort=False).head(1)
        rng = np.random.default_rng(1602)
        for j, g in x.groupby("j"):
            Hj, Lj, Cj = H[:, j], L[:, j], C[:, j]; fin = np.isfinite(Cj) & np.isfinite(Hj) & np.isfinite(Lj)
            pc = np.r_[Cj[0], Cj[:-1]]; TR = np.maximum.reduce([Hj - Lj, np.abs(Hj - pc), np.abs(Lj - pc)])
            _, ls = R.摆动(np.where(fin, Hj, -np.inf), np.where(fin, Lj, np.inf)); lidx = np.flatnonzero(ls)
            for e, E in zip((g["T"].values + 1).astype(int), g.E.values):
                r = 一笔(e, E, Hj, Lj, Cj, TR, MA[:, j], lidx, T)
                if r is None: continue
                ts, out = r["ts"], r["out"]; p0 = Cj[ts]; pout = Cj[out]
                pk = np.nanmax(Cj[ts:out + 1]); base = 赚(E, p0, None, pout, None)
                d = dict(段=段名[段], j=j, 进场日=e, 起点=ts, 现行出场=out, 行情=int(RG[ts, j]), 现行赚pct=base, 现行吐回pct=(pk - pout) / pk * 100,
                         起点时保护线离收盘pct=None)
                for k, h in r["half"].items():
                    if h < 0 or h >= out: d[k + "_触发"] = 0; d[k + "_多赚pct"] = 0.0; d[k + "_吐回pct"] = d["现行吐回pct"]; d[k + "_洗掉又涨回"] = np.nan; d[k + "_随机多赚pct"] = 0.0; continue
                    v = 赚(E, p0, Cj[h], pout, h); pk_h = np.nanmax(Cj[ts:h + 1])
                    later = Cj[h + 1:min(T, h + 61)]
                    d[k + "_触发"] = 1; d[k + "_多赚pct"] = v - base
                    d[k + "_吐回pct"] = 0.5 * (pk - Cj[h]) / pk * 100 + 0.5 * (pk - pout) / pk * 100
                    d[k + "_洗掉又涨回"] = float(np.nanmax(later) > pk_h) if len(later) and np.isfinite(later).any() else np.nan
                    days = np.arange(ts + 1, out); days = days[np.isfinite(Cj[days])] if len(days) else days
                    d[k + "_随机多赚pct"] = float(np.mean([赚(E, p0, Cj[rd], pout, rd) - base for rd in rng.choice(days, 200)])) if len(days) else 0.0
                逐笔.append(d)
        print(段, len([q for q in 逐笔 if q["段"] == 段名[段]]), flush=True)
    D = pd.DataFrame(逐笔); D.to_csv(os.path.join(HERE, "逐笔_退出线.csv"), index=False); print("done", len(D))
