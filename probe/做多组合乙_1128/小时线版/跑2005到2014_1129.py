# -*- coding: utf-8 -*-
"""《868》把《675》小时线版（默认档）和《678》「只做每段第一个扳机」原样搬到 2005–2014。规则一个字不改，对照用《678》的 D（不偷看的随机）。
数据：
  小时线：market_ext_1105/ 下所有 小时线_2005_2014_* 目录（现在只有「退市补的」1,410 只；池子里那 1,804 只到了以后放进同一类目录，重跑就会一起用上）。
  日线：退市那批用丁重建的补退市面板（probe/补退市池_1129/面板_补退市_1129.parquet，照《695》复现）；池子那批用它自己的小时线拼（见 拼日线）；池子 = 补退市池中档掩膜（流动性池掩膜2004补退市_中_1129.parquet）。
  标普：SPY 1 小时线 2004–2014（扣标普用同一时刻）。
退市的票：小时线在退市那天就断了。单子到断的时候还没平：被收购 / 其他原因按最后一根收盘平（照引擎）；破产（怎么退的.csv）按清零算（整笔亏光）。
  到 2014 年底数据结束时还没平的（不是退市），照《675》不进统计。
用法：python3 跑2005到2014_1129.py <标签>   （标签只用来给缓存目录起名，比如 第一步）"""
import os, sys, glob, json, time
import numpy as np, pandas as pd, pyarrow.parquet as pq
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(os.path.dirname(HERE), "第几枪"))
import 小时版_1129 as K
K0 = K.K0; ROOT = K.ROOT; CACHE = os.environ.get("XING_CACHE", "/tmp/w"); OUT = os.path.join(HERE, "out")
标签 = sys.argv[1] if len(sys.argv) > 1 else "第一步"
TMP = os.path.join(CACHE, f"小时2005_{标签}"); os.makedirs(TMP, exist_ok=True); t0 = time.time()
src = open(os.path.join(os.path.dirname(HERE), "第几枪", "第几枪_1129.py"), encoding="utf-8").read()
ns = {"__file__": os.path.join(os.path.dirname(HERE), "第几枪", "第几枪_1129.py")}; exec(src.split("档们 = ")[0].replace("@njit(cache=True)", "@njit"), ns); 随机骰子 = ns["随机骰子"]; 挑N = ns["挑N"]

# ---------- 数据
dirs = sorted(d for d in glob.glob(os.path.join(ROOT, "market_ext_1105/小时线_2005_2014_*")) if os.path.isdir(d))
print("小时线目录", [os.path.basename(d) for d in dirs], flush=True)
MK = pd.read_parquet(os.path.join(ROOT, "probe/补退市池_1129/流动性池掩膜2004补退市_中_1129.parquet"))
PF = pq.ParquetFile(os.path.join(ROOT, "probe/补退市池_1129/面板_补退市_1129.parquet")); names = PF.schema_arrow.names
有日线 = set(n.split("'")[3] for n in names if n.startswith("('close',"))
ix = [c for c in (PF.schema_arrow.pandas_metadata or {}).get("index_columns", []) if isinstance(c, str)]
日期 = pd.DatetimeIndex(PF.read(columns=ix).column(0).to_pandas())
hs = set(); 池子票 = set()
for d in dirs:
    for f in glob.glob(d + "/20*.parquet"):
        u = set(pd.read_parquet(f, columns=["symbol"]).symbol.unique()); hs |= u
        if "池子" in os.path.basename(d): 池子票 |= u
syms = sorted(hs & 有日线 & set(MK.columns)); print("小时线票", len(hs), "能用的（有日线、在池子名单里）", len(syms), flush=True)
退 = pd.read_csv(os.path.join(ROOT, "market_ext_1105/退市股日线_1121/怎么退的.csv"))
破产 = set(退.loc[退["怎么退的"].astype(str).str.contains("破产"), "代码"].astype(str))


def 日线(ss):
    cols = [f"('{f}', '{s}')" for s in ss for f in ("open", "high", "low", "close", "volume")]
    cols = [c for c in cols if c in set(names)]
    t = PF.read(columns=cols); have = set(t.column_names)
    out = {}
    for s in ss:
        out[s] = pd.DataFrame({f: (t.column(f"('{f}', '{s}')").to_numpy(zero_copy_only=False) if f"('{f}', '{s}')" in have else np.nan) for f in ("open", "high", "low", "close", "volume")}, index=日期).astype(float)
    return out


def 拼日线(h):
    """池子那批的日线用它自己的小时线拼（研究库日线有没折算的拆股、《875》5 只接错公司，小时线这边都已经改对）。收盘不含 16:00 集合竞价那一笔。"""
    g = h.groupby(h.t.dt.normalize())
    return pd.DataFrame({"open": g.open.first(), "high": g.high.max(), "low": g.low.min(), "close": g.close.last(), "volume": g.volume.sum()}).astype(float)


def 小时(ss):
    L = []
    for d in dirs:
        for f in sorted(glob.glob(d + "/20*.parquet")):
            x = pd.read_parquet(f, columns=["symbol", "time_utc", "session", "open_adj", "high_adj", "low_adj", "close_adj", "volume_adj"], filters=[("symbol", "in", list(ss))])
            x = x[x.session == "regular"]
            L.append(pd.DataFrame({"symbol": x.symbol.to_numpy(), "t": pd.to_datetime(x.time_utc).dt.tz_convert("America/New_York").dt.tz_localize(None).to_numpy(),
                                   "open": x.open_adj.to_numpy(), "high": x.high_adj.to_numpy(), "low": x.low_adj.to_numpy(), "close": x.close_adj.to_numpy(), "volume": x.volume_adj.to_numpy()}))
    H = pd.concat(L, ignore_index=True); return H[H.t <= "2014-12-31 23:59"].sort_values(["symbol", "t"])


# ---------- 对价：抽 30 只，每天最后一根小时线收盘 vs 日线收盘
rng = np.random.default_rng(868); 抽 = list(rng.choice(syms, 30, replace=False)); H = 小时(抽); D = 日线(抽); 对 = []
for s in 抽:
    h = H[H.symbol == s]; last = h.groupby(h.t.dt.normalize()).close.last(); dc = D[s].close.reindex(last.index)
    ok = dc.notna(); bad = (abs(last[ok] / dc[ok] - 1) > 0.03)
    对.append(dict(票=s, 对上的天=int(ok.sum() - bad.sum()), 差超3pct的天=int(bad.sum()), 举例=";".join(f"{d.date()}:{a:.2f}vs{b:.2f}" for d, a, b in zip(last[ok][bad].index[:3], last[ok][bad], dc[ok][bad]))))
对 = pd.DataFrame(对); 对.to_csv(os.path.join(OUT, f"2005到2014_对价抽查_{标签}.csv"), index=False, encoding="utf-8-sig")
print("对价：抽", len(对), "只，共", int(对.对上的天.sum() + 对.差超3pct的天.sum()), "天，差超 3% 的", int(对.差超3pct的天.sum()), "天", flush=True)

# ---------- 跑
包 = [syms[i:i + 150] for i in range(0, len(syms), 150)]
for bi, ss in enumerate(包):
    fb = os.path.join(TMP, f"包{bi:02d}.parquet")
    if os.path.exists(fb): continue
    H = 小时(ss); D = 日线(ss); L = []
    for s in ss:
        h = H[H.symbol == s]
        if len(h) < 300: continue
        Dd = 拼日线(h) if s in 池子票 else D[s].dropna(subset=["close"]); days = MK.index[MK[s]]
        末 = h.t.iloc[-1]; 退市 = 末 < pd.Timestamp("2014-12-20")
        for 套 in (0, 1):
            for dv in (False, True):
                X = K.跑一只(h, Dd.loc[:末.normalize()] if 退市 else Dd, days, 套, 日线版=dv, 起="2005-01-03")
                if X is None: continue
                X["品种"] = s; X["套"] = 套; X["日线版"] = dv; X["退市"] = 退市; X["破产"] = s.split("__")[0] in 破产
                L.append(X)
    if L: pd.concat(L, ignore_index=True).to_parquet(fb)
    print("包", bi, "/", len(包), round(time.time() - t0), "秒", flush=True)
S = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(os.path.join(TMP, "包*.parquet")))], ignore_index=True)
# 退市时还没平的：照引擎按最后收盘平（R、pct 已经按最后一根收盘算好）；破产的按清零
m = S.期末没走完 & S.退市
清零 = m & S.破产
S.loc[清零, "pct"] = -1.0; S.loc[清零, "R"] = -1.0 / S.loc[清零, "风险占价"]
S.loc[m, "期末没走完"] = False
退市时还拿着 = int(m.sum()); 破产清零 = int(清零.sum())

# 扣标普
sp = pd.concat([pd.read_parquet(f, columns=["symbol", "time_utc", "session", "close_adj"], filters=[("symbol", "=", "SPY"), ("session", "=", "regular")])
                for f in sorted(glob.glob(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/小时线_2004_2014/*.parquet")))])
sp.index = pd.to_datetime(sp.time_utc).dt.tz_convert("America/New_York").dt.tz_localize(None); SPYh = sp.close_adj.sort_index()
SPYd = K0.M4.美股日线("SPY").close.loc[:"2014-12-31"]


def 扣(X):
    s = SPYd if X.日线版.iloc[0] else SPYh
    a = s.reindex(pd.DatetimeIndex(X["进时"]), method="ffill").to_numpy(); b = s.reindex(pd.DatetimeIndex(X["出时"]), method="ffill").to_numpy()
    return X.assign(扣标普pct=X["pct"] - (b / a - 1))


def 概(Y):
    if not len(Y): return dict(笔数=0)
    Yr = Y.rename(columns={"进时": "进日", "出时": "出日"})
    d = dict(笔数=int(len(Y)), 每笔pct=round(float(Y.pct.mean()) * 100, 3), 每笔R=round(float(Y.R.mean()), 3), 赚钱笔占比pct=round(float((Y.R > 0).mean()) * 100, 1),
             最深一笔R=round(float(Y.R.min()), 2), 累计最深亏R=round(K0.最深(Yr), 1), 扣标普每笔pct=round(float(Y["扣标普pct"].mean()) * 100, 3), R中位=round(float(Y.R.median()), 2))
    if len(Y) < 30: d["备注"] = "样本不够，下不了结论"
    return d


套名 = {0: "顺势回踩", 1: "V形反转"}; res = []
段们 = [("2005–2014", 2005, 2014), ("2005–2006", 2005, 2006), ("2007–2009", 2007, 2009), ("2008", 2008, 2008), ("2010–2014", 2010, 2014)]
for 套 in (1, 0):
    for dv in (False, True):
        X = 扣(S[(S.套 == 套) & (S.日线版 == dv) & (~S.期末没走完)].reset_index(drop=True)); yr = pd.to_datetime(X.进时).dt.year
        for 段名, a, b in 段们:
            Z = X[(yr >= a) & (yr <= b)]
            for 步 in (1, 2, 3, 4):
                Y = pd.concat([K.挑(g, 步) for _, g in Z.groupby("品种")]) if len(Z) else Z
                d = dict(套=套名[套], 版=("日线版" if dv else "小时线版"), 段=段名, 步=步, **概(Y))
                if 步 == 4:
                    池 = Z[Z.向 & Z.区]
                    d["D_不偷看的随机"] = 随机骰子(Z, Y, 1); d["随机A_方向加位置"] = K0.随机(池, len(Y), Y)
                    Ya = pd.concat([挑N(g, None) for _, g in Z.groupby("品种")]); d["对比_全做"] = dict(**概(Ya), **随机骰子(Z, Ya, None))
                res.append(d)
                if 步 == 4: print(套名[套], d["版"], 段名, d["笔数"], d.get("每笔R"), "D", d["D_不偷看的随机"].get("D_我们排在第几分位"), "全做", d["对比_全做"].get("每笔R"), flush=True)
# 覆盖：每天池子里有多少只，我们有小时线的有多少只
cov = {}
for y in range(2005, 2015):
    mk = MK.loc[str(y)]; n_all = mk.sum(axis=1).mean(); n_us = mk[[s for s in syms if s in mk.columns]].sum(axis=1).mean()
    cov[str(y)] = dict(每天在池平均=round(float(n_all)), 其中有小时线的=round(float(n_us)), 占几成=round(float(n_us / n_all) * 100, 1))
json.dump(dict(标签=标签, 小时线目录=[os.path.basename(d) for d in dirs], 票=len(syms), 覆盖=cov, 退市时还拿着的笔数=退市时还拿着, 其中破产清零=破产清零, 结果=res),
          open(os.path.join(OUT, f"2005到2014_{标签}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
print("DONE", round(time.time() - t0), json.dumps(cov, ensure_ascii=False), flush=True)
