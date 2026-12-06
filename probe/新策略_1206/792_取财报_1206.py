# -*- coding: utf-8 -*-
"""《792》应计项要用的三样财报数：净利润、经营现金流、总资产。从 fundamentals_ext/<目录>/fundamentals.json.gz 读，只要 pit_eligible 的版本。
每条留：期初、期末、能看到的时间（available_at = SEC 受理时间，UTC）、申报类型。输出 out/792_财报长表_1206.parquet。
大白话：「能看到的时间」是 10-Q / 10-K 交到 SEC 的时间，通常比财报新闻稿晚几天到几周 —— 用它对齐只会更晚、不会偷看。
"""
import gzip, json, os, sys, time
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
FD = os.path.join(ROOT, "fundamentals_ext")
备用 = {"OperatingCashFlow": ["us-gaap:NetCashProvidedByUsedInOperatingActivitiesContinuingOperations|USD", "us-gaap:NetCashProvidedByUsedInOperatingActivities|USD"],
      "NetIncome": ["us-gaap:NetIncomeLoss|USD", "us-gaap:ProfitLoss|USD"], "TotalAssets": ["us-gaap:Assets|USD"]}
rows = []; t0 = time.time(); 计 = {"目录": 0, "有三样": 0}
for k, d in enumerate(sorted(os.listdir(FD))):
    p = os.path.join(FD, d, "fundamentals.json.gz")
    if not os.path.exists(p): continue
    计["目录"] += 1
    try:
        J = json.load(gzip.open(p, "rt", encoding="utf-8")); fv = J["financial_versions"]; raw = J.get("raw_tags") or {}
    except Exception: continue
    got = 0
    for m in ("NetIncome", "OperatingCashFlow", "TotalAssets"):
        recs = fv.get(m) or []
        if recs: got += 1
        for r in recs:
            if not r.get("pit_eligible"): continue
            v = r.get("value", r.get("val"))
            if v is None: continue
            rows.append((d, m, r.get("period_start"), r.get("period_end"), r.get("available_at"), r.get("form"), float(v), 1))
    计["有三样"] += got == 3
    # 补：raw_tags 里的原始科目（只有申报日期、没有受理时刻 → 按申报日的第二天 00:00 UTC 才算能看到，只会更晚）。
    # 用的时候同一期如果主表那版已经能看到，就用主表那版（主表优先，见 792_应计项 最新版()）。
    for m, tags in 备用.items():
        for tg in tags:
            for x in raw.get(tg) or []:
                val, st, en, fy, fp, form, filed = x[:7]
                if val is None or not en or not filed: continue
                if form not in ("10-K", "10-Q", "10-K/A", "10-Q/A", "10-KT", "10-QT", "20-F", "40-F", "6-K", "8-K"): continue
                av = (pd.Timestamp(filed) + pd.Timedelta(days=1)).strftime("%Y-%m-%dT00:00:00+00:00")
                rows.append((d, m, st, en, av, form, float(val), 0))
    if k % 500 == 0: print(k, len(rows), round(time.time() - t0), flush=True)
df = pd.DataFrame(rows, columns=["目录", "科目", "期初", "期末", "能看到", "申报", "值", "主表"])
df["期初"] = pd.to_datetime(df["期初"], errors="coerce"); df["期末"] = pd.to_datetime(df["期末"], errors="coerce")
df["能看到"] = pd.to_datetime(df["能看到"], utc=True, errors="coerce").dt.tz_convert(None)
df = df.dropna(subset=["期末", "能看到"])
df.to_parquet(os.path.join(HERE, "out", "792_财报长表_1206.parquet"))
print(计, len(df), df.groupby(["科目", "主表"]).size().to_dict(), df["能看到"].min(), round(time.time() - t0))
