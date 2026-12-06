# -*- coding: utf-8 -*-
"""⑥（板块前 30%）、⑦（≥25% 且加速）逐笔。读 选股工具2 存下的筛子，重算底子单。"""
import os, sys, importlib, numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); S=importlib.import_module("选股工具_1206")
rows=[]
for 段,名 in (("一","2005-2014"),("二","2015-2021")):
    z=np.load(os.path.join(S.DING,f"数_{段}.npz"),allow_pickle=True); 数={k:z[k] for k in z.files}; idx=数["idx"].astype("datetime64[D]")
    ev=pd.read_parquet(os.path.join(S.DING,f"突破_{段}.parquet")).reset_index(drop=True); nE=len(ev); f=np.load(os.path.join(HERE,"out",f"后两样筛子_{段}.npz"))
    Q,_,ED,EF,EP,RPS,A0,_,_=S.G.造单(数,ev,"老规矩","老",0); 老=S.摊开(nE,Q,ED,EF,EP,RPS,A0); R,P,D=S.B.单笔(老[0],老[1],老[2],老[3],老[5])
    底=老[5]&(ev.强_老.to_numpy()<=0.2)&np.isfinite(P)
    for k in ["⑥强板块龙头·板块前30%","⑦盈利加速·≥25%且比上季快"]:
        for q in np.flatnonzero(底&f[k]):
            rows.append(dict(段=名,工具=k,票=ev.票[q],突破日=str(idx[ev.t[q]])[:10],每笔pct=round(float(P[q]),2),本季同比pct=round(float(f["g0"][q])*100) if np.isfinite(f["g0"][q]) else None,上季同比pct=round(float(f["g1"][q])*100) if np.isfinite(f["g1"][q]) else None))
d=pd.DataFrame(rows); d.to_csv(os.path.join(HERE,"out","后两样逐笔.csv"),index=False,encoding="utf-8-sig")
for (a,b),g in d.groupby(["段","工具"]):
    x=g.每笔pct.sort_values(ascending=False).to_numpy(); print(a,b,len(x),"均",round(x.mean(),2),"去掉最好3笔",round(x[3:].mean(),2),"最好3笔",g.sort_values("每笔pct",ascending=False).head(3)[["票","突破日","每笔pct"]].values.tolist(),"年份分布",g.突破日.str[:4].value_counts().sort_index().to_dict())
print(d[d.工具.str.startswith("⑦")].to_string())
