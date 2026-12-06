# -*- coding: utf-8 -*-
"""把笔数少的格子一笔一笔列出来（④波动收窄 0.8 档两段、②强弱线 10 天档两段、⑤财报跳空 5% 档）。只读到 2021-12-31。"""
import os, sys, importlib, numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); sys.argv=[""]; import runpy
src=open(os.path.join(HERE,"选股工具_1206.py"),encoding="utf-8").read()
src=src.replace('if __name__ == "__main__":','if True:').replace('        # 账户','        LIST.append((段名,ev,f,P,底,标上,回调[t],上50占[t,J],数["idx"]))\n        continue\n        # 账户')
g={"__name__":"x","LIST":[], "__file__":os.path.join(HERE,"选股工具_1206.py")}; LIST=g["LIST"]
exec(compile(src.replace("json.dump(覆盖","pass #").replace('pd.DataFrame(单笔行).to_csv','0 and pd.DataFrame(单笔行).to_csv'),"x","exec"),g)
rows=[]
for 段名,ev,f,P,底,标上,回调,上50,idx in LIST:
    for k in ["②强弱线先新高·10天内","④波动收窄·10天<0.8×50天","⑤财报跳空不补·跳空≥5%"]:
        if k not in f: continue
        m=底&f[k]
        for q in np.flatnonzero(m):
            rows.append(dict(段=段名,工具=k,票=ev.票[q],突破日=str(idx[ev.t[q]])[:10],每笔pct=round(float(P[q]),2),标普在200上=bool(标上[q]),标普离63天高点pct=round(float(回调[q])*100,1),六十天在50日线上占比=round(float(上50[q])*100)))
d=pd.DataFrame(rows); d.to_csv(os.path.join(HERE,"out","少数格逐笔.csv"),index=False,encoding="utf-8-sig")
pd.set_option('display.width',200); pd.set_option('display.max_rows',400); print(d.to_string())
