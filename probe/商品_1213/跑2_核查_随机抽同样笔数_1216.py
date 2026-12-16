import sys, os, numpy as np, pandas as pd
sys.path.insert(0,'probe/商品_1213')
import 引擎_商品版_1213 as E
sys.argv=['x']
exec(open('probe/商品_1213/跑2_挑品种_1216.py',encoding='utf-8').read().split("if __name__")[0])
D=load_all(); sets=monthly_sets(D)
rng=np.random.default_rng(7)
for mode in 'AB':
  for side in (1,-1):
    allt=[]
    for v,d in D.items():
      t=E.trades(d,side,mode,0.5,cost=lambda px,tk=E.TICK.get(v,(1,10))[0]:2*tk+1e-4*abs(px)); t['品种']=v; allt.append(t)
    T=pd.concat(allt).reset_index(drop=True)
    for g in ['G1','G2']:
      m=T.apply(lambda r:(lambda a: a is not None and r.品种 in a[g][0 if side==1 else 1])(active(sets,r.sig)),axis=1)
      for seg,a,b in SEGS:
        inseg=(T.fill>=a)&(T.fill<=b); x=T[inseg]; real=T[inseg&m].R_mult
        sims=[x.R_mult.sample(len(real),random_state=int(s)).mean() for s in rng.integers(0,1e9,2000)]
        print(mode,'多' if side==1 else '空',g,seg,len(real),round(real.mean(),3),'随机抽同样笔数排第',round((np.array(sims)<real.mean()).mean()*100,1),'分位')
