# 不看预备-组合的代码，照《1137》口径自己写一遍；只到 2021-12-31
import pandas as pd, numpy as np
P=pd.read_parquet('probe/大顶换现金_1216/out/行情_1993_2021.parquet')
print(P.columns.tolist(), P.index[0], P.index[-1]); assert str(P.index[-1])[:10]<='2021-12-31'
def run(h,cut,n,a,b,back=False):
    q=P.loc[a:b]; s=P['SPY'].astype(float); m=s.rolling(200).mean(); px=q[h].astype(float).values
    ab=(s>m).loc[a:b].values; be=(s<m).loc[a:b].values
    rf=q[[c for c in q.columns if 'r' in c.lower() or '利' in c][0]].astype(float).values if RF else np.zeros(len(q))
    sh=1/px[0]; cash=0; out=False; armed=True; cb=ca=0; act=None; v=[];k=0
    for i in range(len(px)):
        if i and cash: cash*=1+rf[i]
        if act=='S': c=sh*px[i]*cut; sh-=c/px[i]; cash+=c; out=True;k+=1
        if act=='B': sh+=cash/px[i]; cash=0; out=False; armed=False
        act=None
        cb=cb+1 if be[i] else 0; ca=ca+1 if ab[i] else 0
        if ab[i] and not out: armed=True
        if not out and armed and cb>=3: act='S'
        elif out and ca>=n: act='B'
        v.append(sh*px[i]+cash)
    v=np.array(v); y=len(v)/252
    return (v[-1]/v[0])**(1/y)*100-100, (v/np.maximum.accumulate(v)-1).min()*100,k
RF=False
for h in('SPY','QQQ'):
  for a,b in(('2000','2010'),('2011','2021'),('1993','2021')):
    if h=='QQQ' and a=='1993': continue
    print(h,a,b,[tuple(round(x,1) for x in run(h,c,10,a,b)) for c in(0,.25,.5,.75)])
