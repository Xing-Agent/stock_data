"""《1617》「长期拿」这套（V0.30.38）——说明见报告。只读到 2021-12-31。"""
import os, sys, numpy as np, pandas as pd
from multiprocessing import Pool
ROOT = "/home/claude/stock_data"; HERE = os.path.dirname(os.path.abspath(__file__)); FEE = 0.0005

def 跑一笔(C, L, A, MA, t0, H, pub, obs, 买="三次", p=0.10, 营收n=2, 低N=60, 低法="留一半", T23=None):
    """C/L/A/MA：这只票的日线；pub：财报公布后第一个交易日下标（升序）；obs：[(下标, 营收同比)] 升序（含买进以前的）。
    返回 dict：盈亏（% of 计划的 1 份）、最深浮亏、营收卖出日、低点卖出日、买进的日子。"""
    nxt = lambda d: next((x for x in pub if x > d), None)
    if 买 == "一次": buys = {t0: 1.0}; T2 = T3 = None
    else:
        if T23 is not None: T2, T3 = T23
        else:
            if C[t0] > MA[t0]:
                dd = next((d for d in range(t0 + 1, H + 1) if C[d] <= (1 - p) * C[t0]), None); e = nxt(t0)
                T2 = min([x for x in (dd, e) if x is not None and x <= H], default=None)
            else:
                T2 = next((d for d in range(t0 + 1, H + 1) if np.isfinite(MA[d]) and C[d] > MA[d]), None)
            T3 = None
            if T2 is not None:
                T3 = nxt(T2) if len(pub) else T2 + 63
                if T3 is not None and T3 > H: T3 = None
        buys = {t0: 1 / 3}
        if T2 is not None: buys[T2] = buys.get(T2, 0) + 1 / 3
        if T3 is not None: buys[T3] = buys.get(T3, 0) + 1 / 3
    obs_d = {}
    for i_, y in obs: obs_d.setdefault(i_, []).append(y)
    hist = [y for (i_, y) in obs if i_ <= t0]
    sh = cost = cash = 0.0; worst = 0.0; line = -np.inf; half = False; 营收卖 = -1; 低卖 = -1; stop_buy = False
    for d in range(t0, H + 1):
        if d in buys and not stop_buy:
            w = buys[d]; sh += w / C[d]; cost += w * (1 + FEE)
        if d > t0 and d in obs_d:
            hist += obs_d[d]
            if 营收n and sh > 0 and len(hist) >= 营收n and all(y < 0 for y in hist[-营收n:]):
                cash += sh * C[d] * (1 - FEE); sh = 0; 营收卖 = d; stop_buy = True
        if 低法 != "不动" and d > t0 and sh > 0 and not half and C[d] < line:
            q = sh * (0.5 if 低法 == "留一半" else 1.0); cash += q * C[d] * (1 - FEE); sh -= q; half = True; 低卖 = d
            stop_buy = True                       # 跌破大低点以后不再往里加
        worst = min(worst, cash + sh * C[d] - cost)
        if stop_buy and sh <= 0: break
        lo = np.nanmin(L[max(0, d - 低N + 1):d + 1]); ref = min(max(lo, 0.80 * C[d]), 0.95 * C[d]); line = max(line, ref - 0.5 * A[d])
    last = min(d, H); pnl = cash + sh * C[last] * (1 - FEE) - cost
    return dict(盈亏=pnl * 100, 最深浮亏=worst * 100, 营收卖=营收卖, 低卖=低卖, T2=T2 if T2 is not None else -1, T3=T3 if T3 is not None else -1, 投入=cost)

def 持有到(C, t0, H, x):
    """一次买满、在 x 那天收盘全卖的盈亏（%）。"""
    return ((C[x] * (1 - FEE)) / (C[t0] * (1 + FEE)) - 1) * 100

_缓 = {}
def _数(码):
    if 码 not in _缓:
        z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{码}.npz", allow_pickle=True)
        C = z["C"].astype(float); H_ = z["H"].astype(float); L = z["L"].astype(float); idx = pd.to_datetime(z["idx"])
        pc = np.vstack([C[:1], C[:-1]]); TR = np.fmax(np.fmax(H_ - L, np.abs(H_ - pc)), np.abs(L - pc))
        A = pd.DataFrame(TR).rolling(14, min_periods=10).mean().to_numpy(); MA = pd.DataFrame(C).rolling(200, min_periods=180).mean().to_numpy()
        REV = pd.read_parquet(os.path.join(HERE, "营收同比.parquet")); PUB = pd.read_parquet(os.path.join(HERE, "财报公布日.parquet"))
        _缓[码] = dict(C=C, L=L, A=A, MA=MA, idx=idx, syms=z["syms"], M=z["M"], REV={k: g.sort_values("能看到的日子") for k, g in REV.groupby("代码")}, PUB={k: np.sort(g.公布日.values) for k, g in PUB.groupby("代码")})
    return _缓[码]

def 一批(args):
    码, items = args; z = _数(码); idx = z["idx"]; out = []
    rng = np.random.default_rng(1617 + len(items) + items[0][1])
    for j, t0, H in items:
        C, L, A, MA = z["C"][:, j], z["L"][:, j], z["A"][:, j], z["MA"][:, j]; s = z["syms"][j]
        if not (np.isfinite(C[t0:H + 1]).all() and np.isfinite(MA[t0])): continue
        pub = sorted(set(idx.searchsorted(pd.to_datetime(z["PUB"].get(s, [])), side="right"))) if s in z["PUB"] else []
        pub = [x for x in pub if x < len(idx)]
        g = z["REV"].get(s); obs = []
        if g is not None:
            di = idx.searchsorted(pd.to_datetime(g.能看到的日子.values), side="right"); obs = [(int(i_), float(y)) for i_, y in zip(di, g.营收同比.values) if i_ < len(idx)]
        有营收 = any(i_ > t0 and i_ <= H for i_, _ in obs)
        r = dict(段=码, j=j, t0=t0, H=H, 在200日线上=int(C[t0] > MA[t0]), 有营收数据=int(有营收), 持有天数=H - t0)
        # 卡里的整套
        base = 跑一笔(C, L, A, MA, t0, H, pub, obs); r.update({f"卡_{k}": v for k, v in base.items()})
        # ① 买法：一次 vs 三次（跌 8 / 10 / 15），走法分「卡里的走法」和「不走」
        for 走, kw in (("卡走", {}), ("不走", dict(营收n=0, 低法="不动"))):
            x = 跑一笔(C, L, A, MA, t0, H, pub, obs, 买="一次", **kw); r[f"一次_{走}_盈亏"] = x["盈亏"]; r[f"一次_{走}_最深"] = x["最深浮亏"]
            for p in (0.08, 0.10, 0.15):
                x = 跑一笔(C, L, A, MA, t0, H, pub, obs, p=p, **kw); r[f"三次{int(p*100)}_{走}_盈亏"] = x["盈亏"]; r[f"三次{int(p*100)}_{走}_最深"] = x["最深浮亏"]; r[f"三次{int(p*100)}_{走}_投入"] = x["投入"]
        # 随机：三次买，第二、三次换成随便两天（不走），20 次
        rs = []
        for _ in range(20):
            t2, t3 = sorted(rng.integers(t0 + 1, H + 1, 2)); x = 跑一笔(C, L, A, MA, t0, H, pub, obs, 营收n=0, 低法="不动", T23=(int(t2), int(t3))); rs.append((x["盈亏"], x["最深浮亏"]))
        r["随机三次_不走_盈亏"] = float(np.mean([a for a, b in rs])); r["随机三次_不走_最深"] = float(np.mean([b for a, b in rs]))
        # ② 营收：一次买满、只用营收走（1 / 2 / 3 季），对照不走、随便一天卖
        for n in (1, 2, 3):
            x = 跑一笔(C, L, A, MA, t0, H, pub, obs, 买="一次", 营收n=n, 低法="不动"); r[f"营收{n}_盈亏"] = x["盈亏"]; r[f"营收{n}_卖日"] = x["营收卖"]
            if x["营收卖"] > 0:
                e = x["营收卖"]; f = min(len(C) - 1, e + 126); r[f"营收{n}_卖后半年涨跌"] = (C[f] / C[e] - 1) * 100; r[f"营收{n}_卖后半年最低"] = (np.nanmin(C[e:f + 1]) / C[e] - 1) * 100
                r[f"营收{n}_随机200"] = [持有到(C, t0, H, int(dd)) for dd in rng.integers(t0 + 1, H + 1, 200)]
        r["不走_盈亏"] = 持有到(C, t0, H, H)
        # ③ 跌破大低点：一次买满、只用低点走（60 / 120 / 240 × 留一半 / 全卖），对照不动、随便一天卖一半
        for N in (60, 120, 240):
            for 法 in ("留一半", "全卖"):
                x = 跑一笔(C, L, A, MA, t0, H, pub, obs, 买="一次", 营收n=0, 低N=N, 低法=法); r[f"低{N}{法}_盈亏"] = x["盈亏"]; r[f"低{N}{法}_最深"] = x["最深浮亏"]; r[f"低{N}{法}_卖日"] = x["低卖"]
                if 法 == "留一半" and x["低卖"] > 0:
                    e = x["低卖"]; f = min(len(C) - 1, e + 126); r[f"低{N}_卖后半年涨跌"] = (C[f] / C[e] - 1) * 100
                    r[f"低{N}留一半_随机200"] = [((0.5 * C[int(dd)] + 0.5 * C[H]) * (1 - FEE) / (C[t0] * (1 + FEE)) - 1) * 100 for dd in rng.integers(t0 + 1, H + 1, 200)]
        x = 跑一笔(C, L, A, MA, t0, H, pub, obs, 买="一次", 营收n=0, 低法="不动"); r["不动_最深"] = x["最深浮亏"]
        out.append(r)
    return out

if __name__ == "__main__":
    jobs = []
    for 码, a0 in (("一", "2005-01-03"), ("二", "2015-01-02")):
        z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{码}.npz", allow_pickle=True); idx = pd.to_datetime(z["idx"]); M = z["M"]; T = len(idx)
        lo = int(idx.searchsorted(pd.Timestamp(a0))); rng = np.random.default_rng(16170 + (码 == "二"))
        cand = np.argwhere(M[lo:T - 252]); pick = cand[rng.choice(len(cand), 2000, replace=False)]
        items = [(int(j), int(t + lo), int(min(T - 1, t + lo + 504))) for t, j in pick]
        for k in range(0, 2000, 50): jobs.append((码, items[k:k + 50]))
    A_ = []
    with Pool(2) as pl:
        for i, o in enumerate(pl.imap_unordered(一批, jobs)):
            A_ += o
            if i % 10 == 0: print(i, len(jobs), len(A_), flush=True)
    pd.to_pickle(A_, os.path.join(HERE, "逐笔.pkl")); print("done", len(A_))
