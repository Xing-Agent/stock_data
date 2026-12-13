"""《1062》包一（时间止损）、包二（放量减仓）。引擎外；只读到 2021-12-31；engine/ 不动。
底子单子（三批）：
  碰区间底、回踩 20 日线 —— 《1108》C 包那两批（probe/工具箱按个股行情_1212/C_地盘单子.parquet），信号日收盘定、第二天开盘进。
  突破单 —— 默认做法（对照 B）的箱体突破 + 等回踩挂单（probe/大盘强弱换尺子_1201/突破_*.parquet，全池）：挂单价 = 线 − 合深度×ATR（合占比 ≥1/3，
            否则突破日收盘追），等 20 天，成交价 min(开盘, 挂单价)，止损 = 成交日最低 − 0.5ATR。
底子出场：止损（跳空按开盘价）；1.5R 平一半、止损挪成本；最多 60 天。
包一：进场后第 N 天收盘（进场那天算第 0 天）还没高过 成本 + k×ATR（ATR 用进场前一天的）→ 下一天开盘全走。N = 2/3/4/5，k = 0.25/0.5/0.75。已经平过一半的不管。
包二：持有期间某天 量 ≥ X × 前 20 天均量、振幅 ≥ 1.8ATR、收阳 → 当天收盘平一半；第二天不创新高、收盘又跌破那根实体中点 → 再下一天开盘清光。只触发一次。X = 2.0/2.5/3.0。
       另一版：财报公布后 3 个交易日内（含当天）不用这条（财报日历 2014 起才有，2005–2014 那段等于没排除，照实标）。
成本：进出各 5 个基点。R = 每股赚的 ÷ (成本 − 原止损)；百分点 = 每股赚的 ÷ 成本 × 100 − 0.10。"""
import os, sys, numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = "/home/claude/stock_data"
sys.path.insert(0, f"{ROOT}/probe/工具箱按个股行情_1212"); import 分组算 as F
FEE = 0.0010

@njit(cache=True)
def 走(O, H, L, C, V, VA, A, ER, j, k, E, S, mode, N, thr, X, 用财报):
    """返回 (每股赚的, 平仓日, 被规则动过?, 踢出后10天内到过2R?)"""
    n = C.shape[0]; R = E - S; st = S; tg = E + 1.5 * R; half = False; pos = 1.0; got = 0.0; last = k
    a0 = A[k - 1, j]; 走开 = False; 放量日 = -1; 动过 = False
    for d in range(k + 1, min(n, k + 61)):
        o = O[d, j]; h = H[d, j]; l = L[d, j]; c = C[d, j]
        if not (c == c): continue
        last = d
        if 走开:
            px = o if o == o else c
            res = got + pos * (px - E)
            hit = 0.0
            for u in range(d, min(n, d + 10)):
                if H[u, j] >= E + 2 * R: hit = 1.0; break
            return res, d, 1.0, hit
        if l <= st: return got + pos * ((min(o, st) if o == o else st) - E), d, (1.0 if 动过 else 0.0), 0.0
        if (not half) and h >= tg:
            got += 0.5 * ((max(o, tg) if o == o else tg) - E); pos *= 0.5; half = True; st = max(st, E)
        if mode == 1 and (not half) and d - k == N and c < E + thr * a0: 走开 = True
        if mode == 2:
            if 放量日 < 0 and VA[d, j] > 0 and V[d, j] >= X * VA[d, j] and (h - l) >= 1.8 * A[d - 1, j] and c > o and not (用财报 and ER[d, j]):
                got += 0.5 * pos * (c - E); pos *= 0.5; 放量日 = d; 动过 = True
            elif 放量日 >= 0 and d == 放量日 + 1:
                mid = (O[放量日, j] + C[放量日, j]) / 2
                if h <= H[放量日, j] and c < mid: 走开 = True
    return got + pos * (C[last, j] - E), last, (1.0 if 动过 else 0.0), 0.0

def 财报矩阵(syms, idx):
    e = pd.read_csv(f"{ROOT}/probe/fund_expand_1103/earnings_calendar_8k202_1103.csv.gz", usecols=["folder", "effective_trade_date", "is_main_release"])
    e = e[e.is_main_release == True].dropna(subset=["effective_trade_date"]); e["d"] = pd.to_datetime(e.effective_trade_date)
    M = np.zeros((len(idx), len(syms)), bool); pos = {s: i for i, s in enumerate(syms)}
    for s, g in e.groupby("folder"):
        if s not in pos: continue
        ii = idx.searchsorted(g.d.values)
        for i in ii:
            if i < len(idx): M[i:min(len(idx), i + 3), pos[s]] = True
    return M

def 造突破单(z, 段, A):
    ev = pd.read_parquet(f"{ROOT}/probe/大盘强弱换尺子_1201/突破_{段}.parquet"); O, L, C = z["O"], z["L"], z["C"]; out = []
    for j, t, 线, At, p, q in zip(ev.j, ev.t, ev.线, ev.A, ev.合占比, ev.合深度):
        if np.isfinite(p) and p >= 1 / 3 and np.isfinite(q):
            lim = 线 - q * At; k = -1
            for d in range(t + 1, min(len(C), t + 21)):
                if L[d, j] <= lim: k = d; E = min(O[d, j], lim); break
            if k < 0 or not np.isfinite(E): continue
        else:
            k = t; E = C[t, j]
        S = L[k, j] - 0.5 * A[k, j]
        if E > S: out.append((int(j), int(t), int(k), float(E), float(S)))
    return pd.DataFrame(out, columns=["j", "t", "k", "E", "S"])

def 版本们():
    v = [("底子", 0, 0, 0.0, 0.0, False)]
    for N in (2, 3, 4, 5):
        for thr in (0.25, 0.5, 0.75): v.append((f"时间止损 N={N} 门槛{thr}ATR", 1, N, thr, 0.0, False))
    for X in (2.0, 2.5, 3.0):
        v.append((f"放量减仓 {X}倍", 2, 0, 0.0, X, False)); v.append((f"放量减仓 {X}倍·财报后3天不用", 2, 0, 0.0, X, True))
    return v

if __name__ == "__main__":
    C0 = pd.read_parquet(f"{ROOT}/probe/工具箱按个股行情_1212/C_地盘单子.parquet")[["j", "t", "S", "段", "批"]]
    rng = np.random.default_rng(1062); 全 = []
    for 段 in ("一", "二"):
        z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True); O, H, L, C, A = (z[k] for k in ("O", "H", "L", "C", "ATR"))
        V = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/量_{段}.npz")["V"].astype(float)
        VA = pd.DataFrame(V).rolling(20, min_periods=15).mean().shift(1).to_numpy()
        idx = pd.to_datetime(z["idx"]); ER = 财报矩阵(list(z["syms"]), idx); a = pd.Timestamp("2005-01-03" if 段 == "一" else "2015-01-02")
        批们 = {}
        for b in ("碰区间底", "回踩20日线"):
            d = C0[(C0.段 == 段) & (C0.批 == b)].copy(); d["k"] = d.t + 1; d["E"] = O[d.k.values, d.j.values]; 批们[b] = d[np.isfinite(d.E) & (d.E > d.S)]
        bt = 造突破单(z, 段, A); 批们["突破单"] = bt[idx[bt.t.values] >= a]
        for b, d in 批们.items():
            d = d.reset_index(drop=True)
            # 随机对照：同一只票、同一段里随机一天第二天开盘进，止损离进场价的 ATR 倍数照原单
            m_ = d.E.values - d.S.values; atrm = m_ / A[d.k.values - 1, d.j.values]
            lo = int(idx.searchsorted(a)) + 1; hi = len(idx) - 62
            rk = rng.integers(lo, hi, len(d)); rE = O[rk, d.j.values]; rS = rE - atrm * A[rk - 1, d.j.values]
            for 名, mode, N, thr, X, 用 in 版本们():
                for 来源, kk, EE, SS in (("真单", d.k.values, d.E.values, d.S.values), ("随机", rk, rE, rS)):
                    res = [走(O, H, L, C, V, VA, A, ER, int(j), int(k), float(e), float(s), mode, N, thr, X, 用) if (e == e and s == s and e > s) else (np.nan, -1, 0.0, 0.0)
                           for j, k, e, s in zip(d.j.values, kk, EE, SS)]
                    r = np.array(res); df = pd.DataFrame({"j": d.j.values, "t": kk - 1, "k": kk, "E": EE, "S": SS, "每股": r[:, 0], "平仓日": r[:, 1].astype(int), "动过": r[:, 2], "踢错": r[:, 3]})
                    df["R"] = df.每股 / (df.E - df.S) - FEE * df.E / (df.E - df.S); df["pct"] = df.每股 / df.E * 100 - FEE * 100
                    df["版本"] = 名; df["来源"] = 来源; df["批"] = b; df["段"] = 段; df["风险pct"] = (df.E - df.S) / df.E * 100
                    df["年"] = idx[np.clip(df.k.values, 0, len(idx) - 1)].year
                    全.append(df)
            print(段, b, len(d), flush=True)
    U = pd.concat(全, ignore_index=True); U = U[np.isfinite(U.R)]
    U.to_parquet(os.path.join(HERE, "包一包二_单笔.parquet"), index=False)
    print("done", len(U))
