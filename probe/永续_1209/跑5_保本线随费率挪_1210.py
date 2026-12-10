"""《1145》保本止损线随已付资金费往上挪（Gemini 第 2 问第 2 条前半句）：
到第一目标平一半后，剩下一半的止损 = 进场价 ×（1 + 已付资金费占进场价的比例），每次结算更新。其余照默认做法币版。"""
import importlib.util, pandas as pd, numpy as np
spec = importlib.util.spec_from_file_location('p1', 'probe/永续_1209/跑_1209.py'); p1 = importlib.util.module_from_spec(spec); spec.loader.exec_module(p1)
x = pd.read_csv('probe/永续_1209/out/逐笔.csv'); x['t_in']=pd.to_datetime(x.t_in,utc=True); x['sig']=pd.to_datetime(x.sig,utc=True)
out=[]
for sym in ['BTC','ETH']:
    b,f=p1.load(sym); d=p1.daily(b)
    T=b.time_utc.values.astype('datetime64[ns]'); O,H,L,C=b.open.values,b.high.values,b.low.values,b.close.values
    ft=f.t.values.astype('datetime64[ns]'); fr=f.funding_rate.values; fm=f.mark_price.values
    for i,r in x[x.sym==sym].iterrows():
        side=1 if r.side=='多' else -1
        fill_day=r.t_in.normalize()
        tr=dict(lim=r.E)
        k_in,exits,_,_=p1.walk(b,tr,side,r.E,r.S,fill_day)
        new=r.R_net
        if exits[0][3]=='tp1':
            t1=np.datetime64(exits[0][0]); k=np.searchsorted(T,t1)+1
            k_last=np.searchsorted(T,np.datetime64(fill_day.tz_localize(None))+np.timedelta64(p1.MAXD+1,'D'))-1
            k_last=min(k_last,len(T)-1)
            tin=np.datetime64(r.t_in.tz_localize(None))
            def paid(t):  # 全仓到 t1，之后半仓；占进场价
                q0=np.searchsorted(ft,tin,'right'); q1=np.searchsorted(ft,t,'right'); s=0
                for q in range(q0,q1):
                    m=fm[q] if np.isfinite(fm[q]) else C[max(np.searchsorted(T,ft[q])-1,0)]
                    s+=side*fr[q]*m/r.E*(1.0 if ft[q]<=t1 else 0.5)
                return s
            px_out=None; kk=k
            for kk in range(k,k_last+1):
                st=r.E*(1+side*paid(T[kk]))
                hit=(L[kk]<=st) if side==1 else (H[kk]>=st)
                if hit:
                    gap=(O[kk]<=st) if side==1 else (O[kk]>=st)
                    px_out=O[kk] if gap else st; break
            if px_out is None: px_out=C[kk]
            gross=0.5*side*(exits[0][1]-r.E)/r.E+0.5*side*(px_out-r.E)/r.E
            fund=paid(T[kk])
            new=(gross-2*p1.FEE-fund)/r.stop_pct
        out.append(dict(币=sym,方向=r.side,进=r.t_in.strftime('%Y-%m-%d'),原R=round(r.R_net,2),挪后R=round(new,2)))
o=pd.DataFrame(out); o['差']=o.挪后R-o.原R
print(o[o.差.abs()>0.05].to_string())
print(o.groupby(['币','方向']).agg(笔数=('原R','size'),原合计=('原R','sum'),挪后合计=('挪后R','sum'),变了几笔=('差',lambda s:(s.abs()>0.05).sum())).round(2))
o.to_csv('probe/永续_1209/out/保本线随费率挪_逐笔.csv',index=False,encoding='utf-8-sig')
