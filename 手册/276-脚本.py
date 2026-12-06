# 276：试《275》待拍板第1条——颈线一破就进（盘中挂单）vs 收线确认再进
# 颈线 = 前 20 根的最低点（做空）/ 最高点（做多）。1 小时线只取常规时段；2020-2021 和 2026（2022-2025 封存不用）。
import pandas as pd, numpy as np
D='/home/claude/stock_data/market_tech_exam_1119/'
TK=['QQQ','TQQQ','SOXL','SOXX']
def load(t):
    x=pd.read_csv(D+f'{t}_1h_含盘前盘后_拆股折算.csv'); x['time']=pd.to_datetime(x['time'],utc=True)
    et=x['time'].dt.tz_convert('America/New_York'); x=x[(et.dt.hour>=9)&(et.dt.hour<=15)&(et.dt.weekday<5)]
    return x.reset_index(drop=True)
ok=lambda ts: ts.year in (2020,2021,2026)
def sim(o,h,l,c,j0,e,stop,side,H):
    R=(stop-e) if side<0 else (e-stop)
    if R<=0: return None
    tgt=e-2*R if side<0 else e+2*R
    for j in range(j0,min(j0+H,len(c))):
        if (side<0 and h[j]>=stop) or (side>0 and l[j]<=stop): return -1.0
        if (side<0 and l[j]<=tgt) or (side>0 and h[j]>=tgt): return 2.0
    j=min(j0+H,len(c))-1
    return (e-c[j])/R*(1 if side<0 else 1) if side<0 else (c[j]-e)/R
def run(x,side,N=20,K=5,H=70,buf=0.1,cbuf=0.25):
    o,h,l,c=x.open.values,x.high.values,x.low.values,x.close.values
    tr=np.maximum(h-l,np.maximum(abs(h-np.roll(c,1)),abs(l-np.roll(c,1)))); atr=pd.Series(tr).rolling(14).mean().values
    out=[];last=-999
    for t in range(N+3,len(x)-H-K-1):
        if not ok(x.time.iloc[t]) or not ok(x.time.iloc[t+H+K]) or t-last<=N: continue
        a=atr[t-1]
        if np.isnan(a) or a<=0: continue
        if side<0:
            neck=l[t-N:t].min(); lvl=neck-buf*a
            if not (l[t]<=lvl): continue
            last=t; eA=min(o[t],lvl); sA=max(h[t-3:t].max(),o[t])+0.5*a
        else:
            neck=h[t-N:t].max(); lvl=neck+buf*a
            if not (h[t]>=lvl): continue
            last=t; eA=max(o[t],lvl); sA=min(l[t-3:t].min(),o[t])-0.5*a
        # A：盘中一破就进（同一根里先算止损，偏保守）
        rA=sim(o,h,l,c,t,eA,sA,side,H)
        # B：K 根内收盘破颈线 0.25×ATR 才进，收盘价进
        rB=None
        for j in range(t,t+K):
            if (side<0 and c[j]<neck-cbuf*a) or (side>0 and c[j]>neck+cbuf*a):
                sB=(max(h[j-3:j+1].max(),neck)+0.5*a) if side<0 else (min(l[j-3:j+1].min(),neck)-0.5*a)
                rB=sim(o,h,l,c,j+1,c[j],sB,side,H); break
        if rA is None: continue
        out.append({'seg':'2026' if x.time.iloc[t].year==2026 else '2020-2021','A':rA,'B':rB,'conf':rB is not None})
    return pd.DataFrame(out)
for side,name in ((-1,'做空：跌破颈线'),(1,'做多：突破颈线')):
    a=pd.concat([run(load(t),side).assign(tk=t) for t in TK])
    for g in ('2020-2021','2026'):
        d=a[a.seg==g]; b=d[d.conf]
        half=(0.5*d.A+0.5*d.B.fillna(0)).mean()
        print(f"\n[{name} · 1小时 {g}] 盘中破了 {len(d)} 次；之后 5 根内收线确认的 {d.conf.mean():.0%}（没确认 = 被拉回 {1-d.conf.mean():.0%}）")
        print(f"  A 一破就进（全仓）：平均 {d.A.mean():+.2f}R，到2R {np.mean(d.A==2):.0%}，打止损 {np.mean(d.A==-1):.0%}")
        print(f"     其中后来没确认的 {len(d)-len(b)} 次：平均 {d[~d.conf].A.mean():+.2f}R，打止损 {np.mean(d[~d.conf].A==-1):.0%}")
        print(f"  B 收线确认再进：进了 {len(b)} 次，平均 {b.B.mean():+.2f}R，到2R {np.mean(b.B==2):.0%}，打止损 {np.mean(b.B==-1):.0%}；摊到每次盘中破位 {b.B.sum()/len(d):+.2f}R")
        print(f"  一半一半（盘中进一半，确认再加一半）：摊到每次盘中破位 {half:+.2f}R")
