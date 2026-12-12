"""C 包：原来那批单子 97% 在涨，跌和横盘的地盘没测过。这里另造两批多单（不挑行情，造完再按行情分组），把该放回地盘的工具重跑。
  批一「碰区间底」：前 40 天高低差 3~10 倍 ATR；当天最低碰到 40 天最低 + 0.25ATR 以内、收盘没跌破 40 天最低 → 第二天开盘买。
         止损 = 40 天最低 − 0.5ATR（下单前就知道）。同一只票 10 天内只算一笔。
  批二「回踩 20 日线」：前 10 天至少 8 天收在 20 日线上，当天最低碰到 20 日线、收盘还在线上 → 第二天开盘买；止损 = 当天最低 − 0.5ATR。
  底子出场（两批一样）：止损；1.5R 平一半、止损挪到成本；最多 60 天。跳空按开盘价成交。
  换的工具（一次只换一样）：
    T1 固定 2R 全平；到压力位先平（第一目标改成前高：批一 = 40 天最高，批二 = 60 天最高）；时间止损（满 15 天最高浮盈没到 0.5R 且还亏 → 次日开盘走）；
    T2 涨 25% 全平；S3 吊灯（进场以来最高 − 3ATR，只上移，替换原止损）；S2 收盘跌破 50 日线次日开盘走；跟着均线走（浮盈到过 2R 以后，收盘跌破 20 日线次日开盘走、不设 60 天上限而是 120 天）；
    S1 固定 7% 止损（替换原止损）；ATR 倍数止损（进场价 − 前一天 2 倍 ATR，替换原止损）。
  进场工具：批一里「假跌破收回」（当天最低跌破 40 天最低、收盘收回）对「碰到没跌破」。
所有 R 都按底子那一笔的风险（进场价 − 原止损）算。"""
import os, sys, numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import 分组算 as F
D0 = f"{F.ROOT}/probe/大盘强弱换尺子_1201"
工具 = ["底子", "T1 固定盈亏比2R全平", "到压力位先平", "时间止损", "T2 涨25%全平", "S3 吊灯3ATR", "S2 收盘跌破50日线", "跟着均线走", "S1 固定7%止损", "ATR倍数止损2ATR"]

@njit(cache=True)
def 走(O, H, L, C, A, M20, M50, j, k, E, S, 前高, mode):
    n = C.shape[0]; R = E - S; st = S; 上限 = 60
    if mode == 8: st = E * 0.93
    if mode == 9: st = E - 2.0 * A[k - 1, j]
    if mode == 7: 上限 = 120
    tg = E + 1.5 * R
    if mode == 2: tg = 前高 if 前高 > E else E + 1.5 * R
    full = -1.0
    if mode == 1: full = E + 2 * R
    if mode == 4: full = E * 1.25
    half = False; got = 0.0; pos = 1.0; hh = H[k, j]; mfe = 0.0; 走开 = False; last = k
    for d in range(k + 1, min(n, k + 上限 + 1)):
        o = O[d, j]; h = H[d, j]; l = L[d, j]; c = C[d, j]
        if not (c == c): continue
        last = d
        if 走开: return got + pos * ((o if o == o else c) - E) / R
        if l <= st: return got + pos * (min(o, st) if o == o else st - E) / R if False else got + pos * ((min(o, st) if o == o else st) - E) / R
        if full > 0 and h >= full: return got + pos * ((max(o, full) if o == o else full) - E) / R
        if (not half) and full < 0 and h >= tg:
            got += 0.5 * ((max(o, tg) if o == o else tg) - E) / R; pos = 0.5; half = True; st = max(st, E)
        hh = max(hh, h); mfe = max(mfe, (h - E) / R)
        if mode == 5:
            ch = hh - 3 * A[d, j]
            if ch > st: st = ch
        if mode == 3 and d - k == 15 and mfe < 0.5 and c < E: 走开 = True
        if mode == 6 and M50[d, j] == M50[d, j] and c < M50[d, j]: 走开 = True
        if mode == 7 and mfe >= 2.0 and M20[d, j] == M20[d, j] and c < M20[d, j]: 走开 = True
    return got + pos * (C[last, j] - E) / R

@njit(cache=True)
def 找(O, H, L, C, A, M20, Mk, 批):
    T, N = C.shape; out = []
    for j in range(N):
        last = -99
        for t in range(60, T - 1):
            if not Mk[t, j] or t - last < 10: continue
            a = A[t, j]
            if not (a > 0): continue
            if 批 == 1:
                hi = -1e18; lo = 1e18
                for u in range(t - 40, t):
                    if H[u, j] > hi: hi = H[u, j]
                    if L[u, j] < lo: lo = L[u, j]
                w = (hi - lo) / a
                if w < 3 or w > 10: continue
                if L[t, j] <= lo + 0.25 * a and C[t, j] >= lo:
                    S = lo - 0.5 * a; spring = 1.0 if L[t, j] < lo else 0.0
                    out.append((j, t, S, hi, spring)); last = t
            else:
                if not (M20[t, j] == M20[t, j]): continue
                cnt = 0
                for u in range(t - 10, t):
                    if C[u, j] > M20[u, j]: cnt += 1
                if cnt >= 8 and L[t, j] <= M20[t, j] and C[t, j] > M20[t, j]:
                    hi = -1e18
                    for u in range(t - 60, t):
                        if H[u, j] > hi: hi = H[u, j]
                    out.append((j, t, L[t, j] - 0.5 * a, hi, 0.0)); last = t
    return out

单 = []
for 段 in ("一", "二"):
    z = np.load(f"{D0}/数_{段}.npz", allow_pickle=True); O, H, L, C, A = (z[k] for k in ("O", "H", "L", "C", "ATR")); Mk = z["M"]
    Cs = pd.DataFrame(C); M20 = Cs.rolling(20, min_periods=20).mean().to_numpy(); M50 = Cs.rolling(50, min_periods=50).mean().to_numpy(); del Cs
    idx = pd.to_datetime(z["idx"]); a = pd.Timestamp("2005-01-03" if 段 == "一" else "2015-01-02")
    for 批 in (1, 2):
        sig = 找(O, H, L, C, A, M20, Mk, 批)
        df = pd.DataFrame(sig, columns=["j", "t", "S", "前高", "假跌破"]); df["j"] = df.j.astype(int); df["t"] = df.t.astype(int)
        df = df[(idx[df.t.values] >= a)].reset_index(drop=True)
        k = df.t.values + 1; E = O[k, df.j.values]; ok = np.isfinite(E) & (E > df.S.values); df = df[ok].reset_index(drop=True); k = k[ok]; E = E[ok]
        for mi, nm in enumerate(工具):
            df[nm] = [走(O, H, L, C, A, M20, M50, int(j), int(kk), float(e), float(s), float(ph), mi) for j, kk, e, s, ph in zip(df.j, k, E, df.S, df.前高)]
        F.贴(df, 段); df["段"] = 段; df["批"] = "碰区间底" if 批 == 1 else "回踩20日线"; 单.append(df)
        print(段, 批, len(df), flush=True)
U = pd.concat(单, ignore_index=True); U.to_parquet(os.path.join(HERE, "C_地盘单子.parquet"), index=False)
rows = []
for 批, g in U.groupby("批"):
    for nm in 工具[1:]:
        for 定义 in ("周线30", "日线150", "摆动", "大盘"):
            gg = g.copy(); gg["R"] = gg[nm] - gg["底子"]
            rr = F.报(nm, 批, {s: (gg[gg.段 == s], None) for s in ("一", "二")}, 定义, base=None, 带分位=(定义 in ("周线30",)))
            for r in rr:
                s = "一" if r["段"] == "2005–2014" else "二"; x = gg[gg.段 == s]
                mm = (x[定义] != -9) if r["行情"] == "合计" else (x[定义] == {"涨": 1, "跌": -1, "横盘": 0}[r["行情"]])
                r["用了每笔R"] = round(float(x.loc[mm, nm].mean()), 3) if mm.any() else None; r["用了胜率pct"] = round(float((x.loc[mm, nm] > 0).mean() * 100), 1) if mm.any() else None
                r["不用每笔R"] = round(float(x.loc[mm, "底子"].mean()), 3) if mm.any() else None; r["差R"] = r.pop("每笔R", None); r.pop("胜率pct", None)
            rows += rr
    if 批 == "碰区间底":   # 进场工具：假跌破收回 对 碰到没跌破（都用底子出场）
        for 定义 in ("周线30", "日线150", "摆动", "大盘"):
            段们 = {s: (g[(g.段 == s) & (g.假跌破 == 1)].assign(R=lambda x: x["底子"]), g[(g.段 == s) & (g.假跌破 == 0)].assign(R=lambda x: x["底子"])) for s in ("一", "二")}
            rows += F.报("假跌破收回（对碰到没跌破）", 批, 段们, 定义, 带分位=(定义 == "周线30"))
T = pd.DataFrame(rows); T.to_csv(os.path.join(HERE, "C_地盘单子.csv"), index=False)
J = pd.concat([F.判(T, d).assign(定义=d) for d in ("周线30", "日线150", "摆动", "大盘")]); J.to_csv(os.path.join(HERE, "C_地盘单子_判.csv"), index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(J[J.定义 == "周线30"].to_string())
