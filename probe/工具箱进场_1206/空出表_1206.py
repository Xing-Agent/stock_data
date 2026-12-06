import pandas as pd, numpy as np
def 统(g):
    if not len(g): return "—"
    p=g.R; w=p[p>0].sum(); l=-p[p<0].sum()
    return f"{len(g)}{'⚠' if len(g)<50 else ''} / {g.P.mean():+.2f}% / {g.R.mean():+.2f}R / {(p>0).mean()*100:.0f}% / {w/l if l>0 else np.nan:.2f}"
for 段 in ("一","二","ETF"):
    D=pd.read_parquet(f"out/空单_{段}.parquet"); R=pd.read_csv(f"out/空随机_{段}.csv")
    if 段=="ETF":
        for nm,(a,b) in {"2005-2014":("2005","2014"),"2015-2021":("2015","2021")}.items():
            g0=D[(D.信号日>=a)&(D.信号日<=b+"-12-31")]
            print("== ETF",nm)
            for (样,档,md),g in g0.groupby(["样","档","最长"]):
                print(f"{样}|{档}|{md}天| 全部 {统(g)} | 适用 {统(g[g.适用])} | 不适用 {统(g[g.不适用])}")
        print(R.to_string()); continue
    print("=====",段)
    for (样,档,md),g in D.groupby(["样","档","最长"]):
        print(f"{样}|{档}|{md}天| 全部 {统(g)} | 适用 {统(g[g.适用])} | 不适用 {统(g[g.不适用])}")
    print(R.to_string())
