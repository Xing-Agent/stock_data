# -*- coding: utf-8 -*-
"""《790》新策略三样用的日线面板（新策略 chat · 2026-12-06）。engine/ 不动，只调它的 _apply_split_fix。

大白话：把四个日线目录 + 退市库并成一张 2003-09 ~ 2021-12-31 的宽表（float32），存成 npz（不入库，约 10 分钟可复现）。
  · 四个目录：market_ext_1105、exam_pre2016_1107、exam_1042、market_extra_1107。同一个代码（不带 __CIK 后缀）的几段
    先按日期合并原始行（重复日期留后读到的），再做一次拆股修正（和《烤并池2004修接缝_A路_1108》同一做法，免得 2016 年初的假接缝）。
    带 __CIK 后缀的目录（同代码不同公司）各自单独一只，不合并。
  · 退市库 market_ext_1105/退市股日线_1121/：用 *_adj（数据组已按 Polygon 拆股记录折过）。代码在上面四个目录里已有的不并
    （数据组已按代码去掉了两个面板里已有的，这里再防一次）。破产的（怎么退的.csv = 破产）在最后交易日后一个交易日补一根 0 价 bar。
  · 分红：每天的现金分红（按同样的拆股系数折过），给持有收益用。
  · 修正表（数据组 11-23 / 11-28）：三只票的修正（MS 2006-01-13 以前整段不用；TYC、DUK 乘系数）、
    待核表里「漏记拆股(Yahoo 有记录)」的 25 处、分拆折算表里「要按表折」的。都只在我们自己的序列那天确实跳了、
    且「开盘 ÷ 前收」和系数差不到 4% 时才折（自证：折了几处、没折几处，写进报告）。
  · 留出池的票整只不进（规矩：留出池不碰）。考卷那批票照进（《338》的标普成分里一半是它们）。
"""
import glob, gzip, io, json, os, sys, time
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT); os.chdir(ROOT)
from engine import data as edata  # noqa: E402

OUT = os.path.join(HERE, "面板_1206.npz")
起, 止 = pd.Timestamp("2003-09-01"), pd.Timestamp("2021-12-31")
spy = pd.read_csv("market_ext_1105/指数ETF长历史_1120/SPY_日线.csv", parse_dates=["date"])
days = pd.DatetimeIndex(spy.date[(spy.date >= 起) & (spy.date <= 止)])
nd = len(days); pos = {d: i for i, d in enumerate(days)}
hold = set(json.load(io.open("probe/新策略_1106/holdout_newpool_1106.json", encoding="utf-8"))["留出池名单"])
报 = {"口径": __doc__.strip()}

# ---------- 1 四个目录 ----------
dirs = {}
for 根 in ("market_ext_1105", "exam_pre2016_1107", "exam_1042", "market_extra_1107"):
    for d in sorted(os.listdir(根)):
        full = os.path.join(根, d)
        if not os.path.isdir(full): continue
        for fn in ("daily.json.gz", "daily.json"):
            p = os.path.join(full, fn)
            if os.path.exists(p): dirs.setdefault(d, []).append(p); break
报["四个目录_只数"] = len(dirs)

F = ("open", "high", "low", "close", "volume", "div")
ent = []; cols = {f: [] for f in F}
def 放(name, df):
    df = df[(df.index >= 起) & (df.index <= 止)]
    df = df[df.index.isin(days)]
    if len(df) < 20: return
    ii = np.fromiter((pos[d] for d in df.index), int)
    for f in F:
        a = np.full(nd, np.nan, np.float32); a[ii] = df[f].to_numpy(np.float32); cols[f].append(a)
    ent.append(name)

t0 = time.time(); 跳过留出 = 0
for k, (name, paths) in enumerate(sorted(dirs.items())):
    base = name.split("__")[0]
    if base in hold or name in hold: 跳过留出 += 1; continue
    by = {}
    for p in paths:
        op = gzip.open if p.endswith(".gz") else open
        try:
            with op(p, "rt", encoding="utf-8") as fh: rows = json.load(fh).get("data") or []
        except (OSError, ValueError): continue
        for r in rows:
            d = str(r.get("date"))[:10]
            if "2003-06-01" <= d <= "2022-01-31": by[d] = r
    rows = [by[x] for x in sorted(by)]
    if not rows: continue
    df = pd.DataFrame(rows); df["date"] = pd.to_datetime(df["date"]); df = df.set_index("date").sort_index()
    for c in ("open", "high", "low", "close", "volume", "dividend_amount"):
        df[c] = pd.to_numeric(df.get(c), errors="coerce")
    raw_close = df["close"].copy(); dv = df["dividend_amount"].fillna(0.0)
    df = df[["open", "high", "low", "close", "volume"]].astype(float)
    df = edata._apply_split_fix(df, base, raw_rows=rows)
    fac = (df["close"] / raw_close.reindex(df.index)).fillna(1.0)
    df["div"] = dv.reindex(df.index).fillna(0.0) * fac
    放(name, df)
    if k % 500 == 0: print("目录", k, len(dirs), round(time.time() - t0), flush=True)
报["四个目录_留出池跳过"] = 跳过留出

# ---------- 2 退市库 ----------
have = {e.split("__")[0] for e in ent} | set(ent)
怎么 = pd.read_csv("market_ext_1105/退市股日线_1121/怎么退的.csv", dtype=str)
破产 = set(怎么.loc[怎么["怎么退的"] == "破产", "代码"])
nd0 = len(ent); 破产补0 = 0; 已有跳过 = 0
for f in sorted(glob.glob("market_ext_1105/退市股日线_1121/退市于*.parquet")):
    d = pd.read_parquet(f, columns=["symbol", "date", "open", "close", "open_adj", "high_adj", "low_adj", "close_adj", "volume_adj", "dividend_amount"])
    d = d[(d.date >= "2003-06-01") & (d.date <= "2021-12-31")]
    for sym, g in d.groupby("symbol", sort=True):
        if sym in have or sym.split("__")[0] in hold: 已有跳过 += 1; continue
        g = g.sort_values("date"); g = g.drop_duplicates("date", keep="last")
        df = pd.DataFrame({"open": g.open_adj.values, "high": g.high_adj.values, "low": g.low_adj.values, "close": g.close_adj.values,
                           "volume": g.volume_adj.values,
                           "div": (g.dividend_amount.fillna(0) * (g.close_adj / g.close).replace([np.inf, -np.inf], np.nan).fillna(1)).values},
                          index=pd.to_datetime(g.date.values))
        if sym in 破产 or sym.split("__")[0] in 破产:
            last = df.index[-1]; nx = days[days > last]
            if len(nx) and (nx[0] - last).days < 30:
                df.loc[nx[0]] = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]; 破产补0 += 1
        放(sym, df); have.add(sym)
    print("退市", os.path.basename(f), len(ent), round(time.time() - t0), flush=True)
报["退市库_并进"] = len(ent) - nd0; 报["退市库_已有或留出跳过"] = 已有跳过; 报["破产补0价bar"] = 破产补0

A = {f: np.vstack(cols[f]).T for f in F}; del cols   # (天, 票)
ix = {s: j for j, s in enumerate(ent)}

# ---------- 3 修正表（自证：只在那天确实跳了、且对得上时才折） ----------
def 折(sym, date, 系数, 来源, 记):
    j = ix.get(sym); d = pd.Timestamp(date)
    if j is None: 记.append((来源, sym, date, "没这只")); return
    i = int(days.searchsorted(d))
    if i <= 0 or i >= nd or days[i] != d: 记.append((来源, sym, date, "没这天")); return
    o, pc = A["open"][i, j], A["close"][i - 1, j]
    if not (np.isfinite(o) and np.isfinite(pc) and pc > 0): 记.append((来源, sym, date, "没价")); return
    r = o / pc
    if abs(r / 系数 - 1) < 0.04:
        for f in ("open", "high", "low", "close", "div"): A[f][:i, j] *= 系数
        A["volume"][:i, j] /= 系数; 记.append((来源, sym, date, "折了"))
    else:
        记.append((来源, sym, date, f"没折(开÷前收 {r:.3f} 对不上 {系数:.3f})"))
记 = []
t3 = pd.read_csv("market_ext_1105/日线修正_1123/三只票的修正.csv")
for _, r in t3.iterrows():
    if pd.notna(r["系数"]): 折(r["代码"], r["从哪天"], float(r["系数"]), "三只票", 记)
j = ix.get("MS")
if j is not None:
    A_ms = days <= pd.Timestamp("2006-01-13")
    for f in F: A[f][A_ms, j] = np.nan
    记.append(("三只票", "MS", "2004-01-02~2006-01-13", "整段不用（不是摩根士丹利）"))
g = pd.read_csv("market_ext_1105/日线修正_1123/2005-2014面板_单日跳超30pct且没记拆股_待核.csv")
for _, r in g[g["结论"].astype(str).str.startswith("漏记拆股")].iterrows():
    if pd.notna(r["应补系数"]): 折(r["代码"], r["日期"], float(r["应补系数"]), "漏记拆股25处", 记)
fz = pd.read_csv("market_ext_1105/日线修正_1123/分拆折算表_1128.csv")
for _, r in fz[fz["我们日线里"].astype(str).str.contains("要按表折")].iterrows():
    折(r["代码"], r["除权日"], float(r["系数"]), "分拆折算表", 记)
记 = pd.DataFrame(记, columns=["来源", "代码", "日期", "结果"])
记.to_csv(os.path.join(HERE, "out", "面板修正自证_1206.csv"), index=False, encoding="utf-8-sig")
报["修正表"] = 记.groupby(["来源", 记["结果"].str[:2]]).size().astype(int).to_dict()
报["修正表"] = {f"{a}|{b}": int(v) for (a, b), v in 报["修正表"].items()}

np.savez(OUT, days=days.values.astype("datetime64[D]"), syms=np.array(ent), **A)
报["只数"] = len(ent); 报["天数"] = nd; 报["耗时秒"] = round(time.time() - t0)
io.open(os.path.join(HERE, "out", "烤面板_报告_1206.json"), "w", encoding="utf-8").write(json.dumps(报, ensure_ascii=False, indent=1))
print(json.dumps({k: v for k, v in 报.items() if k != "口径"}, ensure_ascii=False, indent=1))
