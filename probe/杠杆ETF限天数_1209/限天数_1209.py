"""1103：TQQQ/SOXL 默认做法 + 「进场后 N 天没到 1.5R，第二天开盘走」，N=7/10/15，和不加并排；外加跳空止损计数。
下单那一刻：突破日收盘后知道箱体、ATR、全池到当天为止的合占比/合深度（取 ≤t 最后一条）；挂单 20 天；止损 L[k]-0.5ATR[k] 次日起生效。"""
import os, sys, numpy as np, pandas as pd
from numba import njit
ROOT = "/home/claude/stock_data"; HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "probe/每只票的脾气_1129")); import 习惯甲_突破后回踩_1129 as 甲
END = "2021-12-31"; FEE = 0.0005; RNG = np.random.default_rng(1103)

# 全池合占比/合深度（按日期，因果：取 ≤ 当天最后一条）
pool = pd.concat([pd.read_parquet(f"{ROOT}/probe/大盘强弱换尺子_1201/突破_{s}.parquet")[["日", "合占比", "合深度"]] for s in ("一", "二")])
pool["日"] = pd.to_datetime(pool["日"]); pool = pool.sort_values("日").drop_duplicates("日", keep="last").set_index("日")
tb = pd.read_csv(f"{ROOT}/market_ext_1105/指数ETF长历史_1120/SPY_日线.csv", parse_dates=["date"]).set_index("date")  # 只取日历
z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_二.npz", allow_pickle=True); z1 = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_一.npz", allow_pickle=True)
tb3 = pd.concat([pd.Series(z1["tb3"], pd.to_datetime(z1["idx"])), pd.Series(z["tb3"], pd.to_datetime(z["idx"]))]); tb3 = tb3[~tb3.index.duplicated(keep="last")]


def 载(tk):
    d = pd.read_csv(f"{ROOT}/market_ext_1105/ETF和币_1120/日线/{tk}_日线.csv", parse_dates=["date"]).set_index("date").loc[:END]
    O, H, L, C, V = (d[c + "_adj"].to_numpy(float) for c in ("open", "high", "low", "close", "volume"))
    return d.index, O, H, L, C, V


@njit(cache=True)
def 出场(O, H, L, C, k, E, S, N):
    """返回 (R, 平仓日, 原因 0止损1到期2限天, 平半?, 跳空止损?, 跳空多亏R)。N<=0 不加限天。"""
    n = len(C); R = E - S; tgt = E + 1.5 * R; st = S; half = False; got = 0.0; last = k
    for d in range(k + 1, min(n, k + 121)):
        last = d
        if (not half) and N > 0 and d == k + N + 1:            # 第 k+N 天收盘还没到目标 → 今天开盘走
            return (O[d] * (1 - FEE) - E * (1 + FEE)) / R, d, 2, False, False, 0.0
        if L[d] <= st:
            px = min(O[d], st); gap = O[d] < st
            r = got + (0.5 if half else 1.0) * (px * (1 - FEE) - E * (1 + FEE)) / R
            return r, d, 0, half, gap, (st - px) / R * (0.5 if half else 1.0)
        if (not half) and H[d] >= tgt:
            px = max(O[d], tgt); got = 0.5 * (px * (1 - FEE) - E * (1 + FEE)) / R; half = True; st = E
    return got + (0.5 if half else 1.0) * (C[last] * (1 - FEE) - E * (1 + FEE)) / R, last, 1, half, False, 0.0


def 进场(dt, O, H, L, C, A, t, 线, Aт):
    p = pool["合占比"].asof(dt[t]); q = pool["合深度"].asof(dt[t]); lim = -1.0
    if np.isfinite(p) and p >= 1 / 3 and np.isfinite(q): lim = 线 - q * Aт
    if lim < 0: k, E = t, C[t]
    else:
        k = -1
        for d in range(t + 1, min(len(C), t + 21)):
            if L[d] <= lim: k = d; E = min(O[d], lim); break
        if k < 0: return None
    S = L[k] - 0.5 * A[k]
    return (k, E, S, lim) if E - S > 0 else None


def 账户(trs, dts, ETF, N, a, b):
    """trs：(tk,k,E,S,A0)；两只合一个账户，1% 风险 ÷ 0.8ATR，单只≤20%，现金吃 3 月国债。"""
    cal = pd.DatetimeIndex(sorted(set(ETF["TQQQ"][0]) | set(ETF["SOXL"][0])))
    cal = cal[(cal >= a) & (cal <= b)]; eq = 1.0; out = []; pos = []
    plan = []
    for tr in trs:
        tk, k, E, S, A0 = tr; dt, O, H, L, C = ETF[tk][:5]
        if not (a <= dt[k] <= b): continue
        R, dx, why, half, gap, _ = 出场(O, H, L, C, k, E, S, N)
        # 逐日现金流：只需进场日、平半日、平仓日价格 → 简化为按日盯市
        plan.append((tk, k, E, S, A0, dx))
    plan.sort(key=lambda x: x[1]); cash = 1.0; open_ = []; pi = 0; curve = []
    idx = {tk: {d: i for i, d in enumerate(ETF[tk][0])} for tk in ETF}
    for day in cal:
        r3 = tb3.asof(day); cash *= 1 + (r3 if np.isfinite(r3) else 0) / 252 if cash > 0 else 1
        # 平仓/平半/限天（用出场同样规则逐日走）
        still = []
        for p in open_:
            tk, k, E, S, sh, st, half, tgt = p; dt, O, H, L, C = ETF[tk][:5]; i = idx[tk].get(day)
            if i is None or i <= k: still.append(p); continue
            if (not half) and N > 0 and i == k + N + 1: cash += sh * O[i] * (1 - FEE); continue
            if L[i] <= st: cash += sh * min(O[i], st) * (1 - FEE); continue
            if (not half) and H[i] >= tgt: cash += sh / 2 * max(O[i], tgt) * (1 - FEE); sh /= 2; half = True; st = E
            if i >= k + 120: cash += sh * C[i] * (1 - FEE); continue
            still.append((tk, k, E, S, sh, st, half, tgt))
        open_ = still
        while pi < len(plan) and ETF[plan[pi][0]][0][plan[pi][1]] <= day:
            tk, k, E, S, A0, dx = plan[pi]; pi += 1
            if ETF[tk][0][k] != day or any(p[0] == tk for p in open_): continue
            val = cash + sum(p[4] * ETF[p[0]][4][max(0, (idx[p[0]].get(day) or p[1]) - 0)] for p in open_)
            sh = min(0.01 * val / (0.8 * A0), 0.2 * val / E)
            if sh * E * (1 + FEE) > cash: sh = cash / (E * (1 + FEE))
            cash -= sh * E * (1 + FEE); open_.append((tk, k, E, S, sh, S, False, E + 1.5 * (E - S)))
        mv = sum(p[4] * ETF[p[0]][4][idx[p[0]][day]] if idx[p[0]].get(day) is not None else 0 for p in open_)
        curve.append(cash + mv)
    e = np.array(curve); yrs = len(e) / 252; cagr = e[-1] ** (1 / yrs) - 1; mdd = (e / np.maximum.accumulate(e) - 1).min()
    return round(cagr * 100, 2), round(mdd * 100, 1)


def 统计(R):
    R = np.asarray(R); w = R[R > 0]; l = R[R <= 0]
    return dict(笔数=len(R), 胜率pct=round(len(w) / len(R) * 100, 1) if len(R) else np.nan,
                盈亏比=round(w.mean() / -l.mean(), 2) if len(w) and len(l) and l.mean() < 0 else np.nan,
                利润因子=round(w.sum() / -l.sum(), 2) if len(l) and l.sum() < 0 else np.nan,
                平均R=round(R.mean(), 3) if len(R) else np.nan, 合计R=round(R.sum(), 2), 最差一笔R=round(R.min(), 2) if len(R) else np.nan)


def 找突破2(o, h, l, c, v, 要放量):
    """照抄 甲.找突破 的进场部分；要放量=False 时去掉「量 > 1.4 倍 50 日均量」这一条（补充版）。"""
    WIN = 20; n = len(c); pc = np.r_[np.nan, c[:-1]]
    tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0); atr = pd.Series(tr).rolling(14, min_periods=14).mean().to_numpy()
    top = pd.Series(h).shift(1).rolling(WIN, min_periods=WIN).max().to_numpy(); bot = pd.Series(l).shift(1).rolling(WIN, min_periods=WIN).min().to_numpy()
    va = pd.Series(v).shift(1).rolling(50, min_periods=40).mean().to_numpy(); a1 = np.r_[np.nan, atr[:-1]]
    vok = (v > 1.4 * va) if 要放量 else np.ones(n, bool)
    ev = []; last = -99
    for i in np.where((c > top + 0.3 * a1) & vok & ((top - bot) >= 2 * a1) & ((top - bot) <= 6 * a1))[0]:
        if i - last < WIN or i + 1 >= n: continue
        if (h[i - WIN:i] >= top[i] - 0.25 * a1[i]).sum() < 2 or (l[i - WIN:i] <= bot[i] + 0.25 * a1[i]).sum() < 2: continue
        last = i; ev.append(dict(i=int(i), L=top[i], A=atr[i]))
    return ev, atr


VER = sys.argv[1] if len(sys.argv) > 1 else "默认"; 要放量 = VER == "默认"
ETF = {}; 单 = []
for tk in ("TQQQ", "SOXL"):
    dt, O, H, L, C, V = 载(tk); ev, A = 找突破2(O, H, L, C, V, 要放量); ETF[tk] = (dt, O, H, L, C, A)
    for e in ev:
        t = e["i"]; x = 进场(dt, O, H, L, C, A, t, e["L"], e["A"])
        if x is None: continue
        k, E, S, lim = x
        if dt[k] < pd.Timestamp("2010-01-01"): continue
        单.append(dict(票=tk, 突破日=dt[t].date(), 进场日=dt[k].date(), 方式="挂单" if lim > 0 else "收盘追", k=k, E=E, S=S, A0=A[max(k - 1, 0)]))
print("进场笔数", len(单))
段s = (("2010-2014", "2010-02-11", "2014-12-31"), ("2015-2021", "2015-01-01", "2021-12-31"))
行 = []; 明细 = []; 赶 = []; 跳 = []
for N in (0, 7, 10, 15):
    for nm, a, b in 段s:
        RR = []; trs = []
        for u in 单:
            if not (pd.Timestamp(a) <= pd.Timestamp(u["进场日"]) <= pd.Timestamp(b)): continue
            dt, O, H, L, C, A = ETF[u["票"]]
            r, dx, why, half, gap, gl = 出场(O, H, L, C, u["k"], u["E"], u["S"], N); RR.append(r); trs.append((u["票"], u["k"], u["E"], u["S"], u["A0"]))
            if N == 0:
                明细.append(dict(段=nm, 票=u["票"], 突破日=u["突破日"], 进场日=u["进场日"], 方式=u["方式"], R=round(r, 2), 平仓日=dt[dx].date(), 拿几天=dx - u["k"],
                               怎么走的=["止损", "120天到期", "限天"][why] + ("(已平半)" if half else ""), 跳空止损=gap, 跳空多亏R=round(gl, 2)))
            if N > 0 and why == 2:
                r0, dx0, why0, half0, *_ = 出场(O, H, L, C, u["k"], u["E"], u["S"], 0)
                赶.append(dict(N=N, 段=nm, 票=u["票"], 进场日=u["进场日"], 限天R=round(r, 2), 不加R=round(r0, 2), 差R=round(r - r0, 2),
                              判=("走对了" if r > r0 else "走早了"), 不加时后来=["止损", "120天到期", "限天"][why0] + ("(先到了1.5R)" if half0 else "")))
        # 随机：同票同段、同笔数，随机日收盘进
        rnd = []
        for _ in range(300):
            s = []
            for u in 单:
                if not (pd.Timestamp(a) <= pd.Timestamp(u["进场日"]) <= pd.Timestamp(b)): continue
                dt, O, H, L, C, A = ETF[u["票"]]; ia = max(int(np.searchsorted(dt, pd.Timestamp(a))), 20); ib = int(np.searchsorted(dt, pd.Timestamp(b), "right")) - 2
                k = int(RNG.integers(ia, ib)); E = C[k]; S = L[k] - 0.5 * A[k]
                if E - S > 0: s.append(出场(O, H, L, C, k, E, S, N)[0])
            rnd.append(np.mean(s))
        rnd = np.array(rnd); st = 统计(RR); cg, md = 账户(trs, None, ETF, N, pd.Timestamp(a), pd.Timestamp(b))
        行.append(dict(规矩=("不加" if N == 0 else f"N={N}"), 段=nm, **st, 账户年化pct=cg, 账户最深回撤pct=md,
                      随机平均R中位=round(np.median(rnd), 3), 比随机高几成pct=round((rnd < st["平均R"]).mean() * 100, 0)))
T = pd.DataFrame(行); M = pd.DataFrame(明细); G = pd.DataFrame(赶)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30); pd.set_option("display.max_rows", 300)
print(T.to_string()); print(M.to_string()); print(G.to_string())
T.to_csv(f"{HERE}/汇总_{VER}.csv", index=False); M.to_csv(f"{HERE}/逐笔_{VER}.csv", index=False); G.to_csv(f"{HERE}/被赶出去的_{VER}.csv", index=False)
