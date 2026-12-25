"""每只票的季度营收同比 + 财报公布日（SEC，首次公布那一版；Q4 = 全年 − 前三季）。来源 fundamentals_ext/<代码>/fundamentals.json.gz（2009 年起才有结构化财报）。"""
import os, json, gzip, numpy as np, pandas as pd
ROOT = "/home/claude/stock_data"; HERE = os.path.dirname(os.path.abspath(__file__))
syms = set()
for 码 in ("一", "二"): syms |= set(np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{码}.npz", allow_pickle=True)["syms"])
rows = []; 公布 = []
for s in sorted(syms):
    f = f"{ROOT}/fundamentals_ext/{s}/fundamentals.json.gz"
    if not os.path.exists(f): continue
    try: v = json.load(gzip.open(f))["financial_versions"].get("Revenue", [])
    except Exception: continue
    if not v: continue
    d = pd.DataFrame([dict(pe=x["period_end"], ps=x.get("period_start"), fp=x.get("fiscal_period"), av=x.get("available_at") or x.get("filed_at"), val=float(x["value"])) for x in v if x.get("value") not in (None, "")])
    d = d.dropna(subset=["pe", "ps", "av"]); d["pe"] = pd.to_datetime(d.pe); d["ps"] = pd.to_datetime(d.ps); d["av"] = pd.to_datetime(d.av, utc=True, format="mixed").dt.tz_convert(None).dt.normalize()
    d["dur"] = (d.pe - d.ps).dt.days
    d = d.sort_values("av").drop_duplicates(["pe", "ps"], keep="first")
    q = d[(d.dur >= 80) & (d.dur <= 100)][["pe", "av", "val"]].copy()
    fy = d[(d.dur >= 350) & (d.dur <= 380)]
    for _, r in fy.iterrows():              # Q4 = 全年 − 同一财年里已有的三个季度
        if ((q.pe - r.pe).abs() <= pd.Timedelta(days=10)).any(): continue
        prev = q[(q.pe > r.ps) & (q.pe < r.pe - pd.Timedelta(days=20))]
        if len(prev) == 3: q = pd.concat([q, pd.DataFrame([dict(pe=r.pe, av=max(r.av, prev.av.max()), val=r.val - prev.val.sum())])])
    q = q.sort_values("pe").drop_duplicates("pe")
    for _, r in q.iterrows():
        p = q[(q.pe - (r.pe - pd.Timedelta(days=365))).abs() <= pd.Timedelta(days=20)]
        if len(p) and p.val.iloc[0] > 0: rows.append((s, r.pe, max(r.av, p.av.iloc[0]), r.val / p.val.iloc[0] - 1))
    for a in sorted(set(d.av)): 公布.append((s, a))
pd.DataFrame(rows, columns=["代码", "期末", "能看到的日子", "营收同比"]).to_parquet(os.path.join(HERE, "营收同比.parquet"), index=False)
pd.DataFrame(公布, columns=["代码", "公布日"]).to_parquet(os.path.join(HERE, "财报公布日.parquet"), index=False)
print(len(rows), len(公布), len(set(r[0] for r in rows)))
