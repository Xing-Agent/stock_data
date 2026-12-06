import pandas as pd, numpy as np
def 股(x): return np.where(x<0.028,"稳",np.where(x>0.05,"妖","标准"))
for 段 in ("一","二"):
    D=pd.read_parquet(f"out/单子_{段}.parquet"); D=D[~D.跳变剔].copy(); D["类别"]=股(D.股性); D["年"]=D.信号日.dt.year
    sel={"1A 8%|15天":(D.类=="1财报暴雷")&(D.版=="A只认财报日")&(D.档=="跌8%|15天"),
         "1B 8%|15天":(D.类=="1财报暴雷")&(D.版=="B不看财报日")&(D.档=="跌8%|15天"),
         "2 甲 1.2R|5天":(D.类=="2最弱反抽")&(D.档=="1.2R|5天")&D.开关.str.contains("甲"),
         "2 乙0.6 1.2R|5天":(D.类=="2最弱反抽")&(D.档=="1.2R|5天")&D.开关.str.contains("乙 利差升0.6",regex=False),
         "3 100%|30天":(D.类=="3翻倍破位")&(D.档=="涨100%|30天")}
    print("=====",段)
    for k,m in sel.items():
        g=D[m]; out=[]
        for col in ("标普200上","带","类别"):
            for v,h in g.groupby(col): out.append(f"{col}={v}:{len(h)}{'⚠' if len(h)<100 else ''}/{h.R净_借1.mean():+.2f}")
        print(k," | ".join(out))
        print("   年:", " ".join(f"{y}:{len(h)}/{h.R净_借1.mean():+.2f}" for y,h in g.groupby("年")))
