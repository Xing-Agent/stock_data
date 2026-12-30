"""Lin 12-30 16:14 问：强势成长（长得快 + 半年最强前两成 + 突破后等跌回来买）是不是库里最好的？
做法：拿《894》的突破清单（只取半年最强前两成、在池里的），每笔按默认做法走一遍，再按突破那天已经申报的营收同比分堆比。
和正式那版的差别（所以只比「堆和堆」，不拿来报年化）：一笔一笔独立算，不排账户、不限 10 只；日线用 market_ext_1105，找不到的票跳过。
规矩：突破后 20 个交易日内，最低价跌穿「线 − 合深度×ATR」1 分钱算成交（开盘更低按开盘）；止损 = 成交那天最低 − 半个 ATR，从第二天起看，跳空按开盘；
涨到 1.5 倍风险卖一半，剩下止损提到买入价；最多 120 天；来回各 0.05%。
分堆：营收同比（最近一个单季比去年同季）三档门槛 15% / 20% / 25%。只用到 2021-12-31，2022 年起读进来就丢。"""
import os, sys, json, gzip, importlib.util, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
R = "/home/claude/stock_data"; END = "2021-12-31"
src = open(f"{R}/probe/融合派_1211/基本面月表_1211.py").read().split('if __name__ == "__main__"')[0]
B = {"__file__": f"{R}/probe/融合派_1211/基本面月表_1211.py", "__name__": "b"}; exec(compile(src, "b", "exec"), B)
FB = [f"{R}/fundamentals_ext", f"{R}/fundamentals_ext_退市补_1211"]; dirs = {}
for b in FB:
    for d in os.listdir(b):
        if os.path.exists(f"{b}/{d}/fundamentals.json.gz"): dirs.setdefault(d.split("__")[0], []).append(f"{b}/{d}")
PD = {}
for d in os.listdir(f"{R}/market_ext_1105"):
    p = f"{R}/market_ext_1105/{d}/daily.json.gz"
    if os.path.exists(p): PD.setdefault(d.split("__")[0], []).append(p)
def 价(s):
    best = None
    for p in PD.get(s, []):
        J = json.load(gzip.open(p)); rs = [x for x in J["data"] if x["date"] <= END]
        if rs: best = (best or []) + rs
    if not best: return None
    d = pd.DataFrame(best)[["date", "open", "high", "low", "close", "split_coefficient"]].drop_duplicates("date").sort_values("date").reset_index(drop=True)
    f = d.split_coefficient.fillna(1).replace(0, 1).to_numpy(float); k = np.ones(len(d)); c = 1.0
    for i in range(len(d) - 1, -1, -1): k[i] = c; c *= f[i]
    for x in ("open", "high", "low", "close"): d[x] = d[x].astype(float) / k
    return d
def 走(d, i, 挂, A):
    O, H, L, C = (d[x].to_numpy() for x in ("open", "high", "low", "close")); n = len(d)
    for t in range(i + 1, min(i + 21, n)):
        if O[t] <= 挂 - .01: e = O[t]; break
        if L[t] <= 挂 - .01: e = 挂; break
    else: return None
    sl0 = min(L[t], e) - .5 * A; r = e - sl0
    if r <= 0 or t + 1 >= n: return None
    half = False; sl = sl0; got = 0.0
    for u in range(t + 1, min(t + 121, n)):
        if O[u] <= sl: x = O[u]; break
        if L[u] <= sl: x = sl; break
        if not half and H[u] >= e + 1.5 * r: half = True; got = .5 * (max(O[u], e + 1.5 * r) - e); sl = e
    else: u = min(t + 120, n - 1); x = C[u]
    pnl = got + (.5 if half else 1.0) * (x - e) - .001 * e
    return dict(日=d.date[t], R=pnl / r, 涨跌=pnl / e, 天=u - t)
rows, 缺 = [], {"价": 0, "对不上": 0, "没成交": 0}
for 段 in ("一", "二"):
    ev = pd.read_parquet(f"{R}/probe/大盘强弱换尺子_1201/突破_{段}.parquet"); ev = ev[(ev.强_老 <= .20) & ev.在池]; ev = ev[(ev.日 >= "2009-06-01") & (ev.日 <= END)]
    for s, g in ev.groupby("票"):
        d = 价(s)
        if d is None: 缺["价"] += len(g); continue
        ix = {x: i for i, x in enumerate(d.date)}; F = None
        for d0 in dirs.get(s, []):
            try: f_ = B["读"](f"{d0}/fundamentals.json.gz"); F = f_ if F is None or sum(len(v[2]) for v in f_.values()) > sum(len(v[2]) for v in F.values()) else F
            except Exception: pass
        for q in g.itertuples():
            i = ix.get(str(q.日)[:10])
            if i is None or abs(d.close[i] / q.收盘 - 1) > .03: 缺["对不上"] += 1; continue
            挂 = q.线 - q.合深度 * q.A if np.isfinite(q.合占比) and q.合占比 >= 1 / 3 and np.isfinite(q.合深度) else q.收盘
            r = 走(d, i, 挂, q.A)
            if r is None: 缺["没成交"] += 1; continue
            yy = np.nan; pf = np.nan
            if F:
                D = int((np.datetime64(str(q.日)[:10]) - B["D0"]).astype(np.int64)); qs = B["单季"](F, "Revenue", D)
                if qs and D - qs[-1][0] <= 200:
                    p = [x for e, x in qs if abs(qs[-1][0] - 365 - e) <= 12 and x > 0]; yy = qs[-1][1] / p[-1] - 1 if p else np.nan
                pf = B["ttm"](F, "NetIncome", D)
            rows.append(dict(段="2009-2014" if 段 == "一" else "2015-2021", 票=s, 突破=str(q.日)[:10], 营收同比=yy, 净利=pf, **r))
X = pd.DataFrame(rows); X.to_csv(f"{R}/probe/招牌策略_1230/长得快_逐笔.csv", index=False, encoding="utf-8-sig"); print("缺", 缺, "成交", len(X), "有营收", X.营收同比.notna().sum())
def 说(x): 
    if len(x) < 5: return f"{len(x)} 笔，太少"
    w = x.R[x.R > 0].sum(); l = -x.R[x.R < 0].sum(); return f"{len(x):4d} 笔  平均 {x.R.mean():+.2f}R  平均涨跌 {x.涨跌.mean()*100:+.2f}%  胜率 {100*(x.R>0).mean():.0f}%  赚/亏 {w/l:.2f}  去掉最好5% {x.R.sort_values()[:int(len(x)*.95)].mean():+.2f}R"
rng = np.random.default_rng(1230)
for 段, g in X.groupby("段"):
    print("==", 段, "\n全部        ", 说(g)); h = g[g.营收同比.notna()]; print("有营收数的  ", 说(h))
    for th in (.15, .20, .25):
        a, b = h[h.营收同比 > th], h[h.营收同比 <= th]; sims = np.array([h.R.sample(len(a), random_state=int(rng.integers(1e9))).mean() for _ in range(1000)]) if len(a) else np.array([0])
        print(f"长得快 >{th:.0%} ", 说(a), f"| 随机挑同样多，排第 {100*(sims<a.R.mean()).mean():.0f} 分位"); print("   其余      ", 说(b))
    a = h[(h.营收同比 > .20) & (h.净利 > 0)]; print("快又赚钱    ", 说(a)); a = h[(h.营收同比 > .20) & ~(h.净利 > 0)]; print("快但亏钱    ", 说(a))
