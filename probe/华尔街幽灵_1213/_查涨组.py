import os, sys, numpy as np, pandas as pd
sys.argv=['x']; HERE=os.getcwd(); sys.path.insert(0,HERE)
from 表四表五 import *
ROOT="/home/claude/stock_data"
for 段 in ("一","二"):
    z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True); O, H, L, C, A, Mk = (z[k] for k in ("O", "H", "L", "C", "ATR", "M"))
    V = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/量_{段}.npz")["V"].astype(float); VA = pd.DataFrame(V).rolling(20, min_periods=15).mean().shift(1).to_numpy()
    RG = G.周线30(C, z["idx"]); idx = pd.to_datetime(z["idx"]); a0 = pd.Timestamp("2005-01-03" if 段 == "一" else "2015-01-02"); rnd = np.random.default_rng(1062).random(C.shape); ok0=np.asarray(idx>=a0)
    for Lb in (20,40,60):
        re = np.array(P3.找(H, L, C, A, Mk, Lb, False, rnd)); re = re[ok0[re[:, 1].astype(int)]]; Jr=re[:,0].astype(np.int64); Tr=re[:,1].astype(np.int64)
        for 平半 in (True,False):
            P,RK=批走(O, H, L, C, V, VA, A, Jr, Tr, re[:,2].copy(), re[:,3].copy(), re[:,4].copy(), 平半)
            d=pd.DataFrame(dict(j=Jr,t=Tr,p=P,rk=RK,rg=RG[Tr,Jr],年=idx[Tr].year)); d=d[np.isfinite(d.p)&(d.rg==1)]
            top=d.groupby('j').p.sum().nlargest(5).index; e=d[~d.j.isin(top)]
            yr=d.groupby('年').apply(lambda g:g.p.sum()/g.rk.sum())
            print(段,Lb,'平半' if 平半 else '不平', '尺一',round(d.p.sum()/d.rk.sum(),3),'去掉最赚5只',round(e.p.sum()/e.rk.sum(),3),'年份正/总',int((yr>0).sum()),len(yr), '最赚5只占总盈亏%',round(d[d.j.isin(top)].p.sum()/d.p.sum()*100,1))
