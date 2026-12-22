# 《1252》港股短打法：池子放宽到 2,000 万港元、最多拿 10 天、止损放宽，看单子多了以后怎样（预备-A股港股，2026-12-22）
# 复用 九_港股原样搬_1221.py 的备数和函数（只把池子门槛 5,000 万换成 2,000 万），出场改：最多 10 天；止损 0.5 ATR（原样）或 2.5 ATR（按进场价往下，盘中）。
import os, sys, numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); __file__=os.path.join(HERE,'九_港股原样搬_1221.py')
src=open(__file__,encoding='utf-8').read().split('段们 = [',1)[0].replace('cache=True','cache=False').replace('(adv20 >= 5e7)','(adv20 >= 2e7)').replace('"突破_HK.parquet"','"突破_HK_2000万.parquet"')
exec(compile(src,__file__,'exec'))
OUT=os.path.join(HERE,'out_1252'); os.makedirs(OUT,exist_ok=True)
def 造单2(rows,maxh,m,从进场价):
    Q=[]
    for r in rows.itertuples():
        lim=r.线-r.合深度*r.A if np.isfinite(r.合深度) else -1.0
        k,E=进场(O,L,C,int(r.j),int(r.t),float(lim))
        if k<0: continue
        a=ATR[k,r.j]; S=(E-m*a) if 从进场价 else (L[k,r.j]-m*a)
        if not (E-S>0) or not np.isfinite(S): continue
        ED,EF,EP=出场(O,H,L,C,int(r.j),int(k),float(E),float(S),maxh,True)
        A0=ATR[k-1,r.j] if k>0 and np.isfinite(ATR[k-1,r.j]) else a
        Q.append((int(r.j),int(k),float(E),float(S),float(A0),float(r.adv60 if np.isfinite(r.adv60) else 0),ED,EF,EP))
    return Q
段们=[("2005–2014","2005-01-04","2014-12-31"),("2015–2024","2015-01-02","2024-12-31"),("2025–今天","2025-01-02","2026-12-18")]
档们=[("原样 120 天、0.5 ATR",120,0.5,False),("拿 10 天、0.5 ATR",10,0.5,False),("拿 10 天、2.5 ATR（从进场价算）",10,2.5,True),("拿 20 天、2.5 ATR",20,2.5,True)]
rng=np.random.default_rng(1252); res=[]
for 样本,sel in (("强弱前两成",lambda e:e.强_老<=0.2),("全部突破",lambda e:e.强_老<=1.01)):
    for 名,maxh,m,fe in 档们:
        for 段,a,b in 段们:
            d0=int(idx.searchsorted(pd.Timestamp(a))); d1=int(idx.searchsorted(pd.Timestamp(b),side="right"))-1
            e_=ev[(ev.t>=d0)&(ev.t<=d1)&ev.灯]; e_=e_[sel(e_)]
            Q=造单2(e_,maxh,m,fe)
            if not Q: continue
            J,K,E,S,A0,KEY,ED,EF,EP=打包(Q)
            eq,npos,ntr,took,c0,got=账户(C,J,K,E,A0,KEY,ED,EF,EP,d0,d1,FEE,税,10)
            r=dict(样本=样本,档=名,段=段,**量(eq,d0,d1),**笔(took,c0,got),平均拿几只=round(float(np.nanmean(npos[d0:d1+1])),1))
            mult=(E-S)/np.array([ATR[k,j] for j,k in zip(J,K)]); ys=[]
            for s_ in range(30):
                R_=[]
                for q in range(len(J)):
                    k=K[q]; cand=np.flatnonzero(M[k]&np.isfinite(C[k])&np.isfinite(ATR[k]))
                    if len(cand)==0: continue
                    j2=int(rng.choice(cand)); E2=float(C[k,j2]); S2=E2-mult[q]*float(ATR[k,j2])
                    if not (E2-S2>0): continue
                    ED2,EF2,EP2=出场(O,H,L,C,j2,int(k),E2,S2,maxh,False)
                    A02=ATR[k-1,j2] if np.isfinite(ATR[k-1,j2]) else ATR[k,j2]
                    R_.append((j2,int(k),E2,S2,float(A02),float(-KEY[q]),ED2,EF2,EP2))
                if not R_: continue
                P_=打包(R_); ys.append(量(账户(C,P_[0],P_[1],P_[2],P_[4],P_[5],P_[6],P_[7],P_[8],d0,d1,FEE,税,10)[0],d0,d1)["年化pct"])
            ys=np.array(ys); r["随机年化中位pct"]=round(float(np.median(ys)),1); r["随机里排第几"]=f"{int((ys>r['年化pct']).sum())+1}/{len(ys)+1}"
            res.append(r); print({k_:r.get(k_) for k_ in ("样本","档","段","年化pct","最深回撤pct","成交笔数","平均拿几只","随机里排第几")},flush=True)
pd.DataFrame(res).to_csv(os.path.join(OUT,"表_港股短打法.csv"),index=False,encoding="utf-8-sig"); print("ALL DONE",flush=True)
