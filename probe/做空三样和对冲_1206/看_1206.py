import pandas as pd, numpy as np
for 段 in ("一","二"):
    D=pd.read_parquet(f"out/单子_{段}.parquet"); D=D[~D.跳变剔]
    R=pd.read_parquet(f"out/随机_{段}.parquet")
    print("=====",段)
    def st(g):
        r=g["R净_借1"]; w=r[r>0].sum(); l=-r[r<0].sum()
        return f"n={len(g)} %毛={g['%'].mean()*100:+.2f} R净1={r.mean():+.3f} R净3={g['R净_借3'].mean():+.3f} 胜={(r>0).mean()*100:.0f}% PF={w/l if l>0 else np.nan:.2f} 天={g.拿几天.mean():.1f} 最差R={r.min():+.1f}"
    for (类,版,档),g in D[D.类!="2最弱反抽"].groupby(["类","版","档"]):
        rr=R[(R.类==类)&(R.版==版)&(R.档==档)]
        pct=(np.array(rr.随机均值.iloc[0])<g['%'].mean()).mean()*100 if len(rr) else np.nan
        print(类,版,档,st(g),f"随机均{np.mean(rr.随机均值.iloc[0])*100:+.2f} 分位{pct:.0f}")
    g0=D[D.类=="2最弱反抽"]
    for 档,g1 in g0.groupby("档"):
        for nm in ["不看开关","甲（标普<200且50<200）","乙 利差升0.5","乙 利差升0.6","乙 利差升0.8"]:
            g=g1 if nm=="不看开关" else g1[g1.开关.str.contains(nm,regex=False)]
            rr=R[(R.类=="2最弱反抽")&(R.档==档)&(R.开关==nm)]
            if not len(g): print("2",档,nm,"0笔"); continue
            pct=(np.array(rr.随机均值.iloc[0])<g['%'].mean()).mean()*100
            print("2",档,nm,st(g),f"随机均{np.mean(rr.随机均值.iloc[0])*100:+.2f} 分位{pct:.0f}")
