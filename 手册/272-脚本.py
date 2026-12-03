import pandas as pd, numpy as np, sys
D='/home/claude/stock_data/market_tech_exam_1119/'
TK=['QQQ','TQQQ','SOXL','SOXX']
DS=[0.3,0.5,0.7,1.0]
def load(t,kind):
    f=D+f'{t}_{"日线" if kind=="d" else "1h_含盘前盘后"}_拆股折算.csv'
    x=pd.read_csv(f); x['time']=pd.to_datetime(x['time'],utc=True)
    if kind=='h':
        et=x['time'].dt.tz_convert('America/New_York'); x=x[(et.dt.hour>=9)&(et.dt.hour<=15)&(et.dt.weekday<5)]
    return x.reset_index(drop=True)
def seg_ok(ts,kind):
    y=ts.year
    return y<=2021 if kind=='d' else (y in (2020,2021,2026))
def events(x,kind,N=20,P=5,H=None):
    H=H or (40 if kind=='d' else 70)
    h,l,c=x.high.values,x.low.values,x.close.values
    ma=pd.Series(c).rolling(200).mean().values
    out=[];last=-999
    for t in range(N,len(x)-P-H-1):
        if not seg_ok(x.time.iloc[t],kind) or not seg_ok(x.time.iloc[min(t+P+H,len(x)-1)],kind): continue
        if c[t]>h[t-N:t].max() and t-last>N:
            last=t; leg=l[t-N:t+1].min(); p=t+int(np.argmax(h[t:t+P+1])); pk=h[p]; rng=pk-leg
            if rng<=0: continue
            r={'seg':x.time.iloc[t].year,'pos':(None if np.isnan(ma[t]) else c[t]>ma[t])}
            r['base']=bool((c[p+1:p+1+H]>pk).any())
            for d in DS:
                lvl=pk-d*rng; hit=None
                for j in range(p+1,p+1+H):
                    if c[j]>pk: break
                    if l[j]<=lvl: hit=j;break
                if hit is None: r[d]=None
                else: r[d]=bool((c[hit+1:hit+1+H]>pk).any())
            out.append(r)
    return pd.DataFrame(out)
def summ(df,name):
    s=f'{name}: 突破{len(df)}次, 之后{"40天" if "日" in name else "70根"}内收盘创新高 {df.base.mean():.0%}'
    for d in DS:
        v=df[d].dropna(); s+=f' | 回踩到{int(d*100)}%: {len(v)}次, 之后创新高 {v.mean():.0%}' if len(v) else ''
    print(s)
res={}
for kind in ('d','h'):
    allx=[]
    for t in TK:
        e=events(load(t,kind),kind); e['tk']=t; allx.append(e)
    a=pd.concat(allx); res[kind]=a
    lab='日线(中长线)' if kind=='d' else '1小时(短线)'
    if kind=='d':
        summ(a[a.seg<=2015],lab+' 2010-2015'); summ(a[a.seg>=2016],lab+' 2016-2021')
        summ(a[a.pos==True],lab+' 在200日线上'); summ(a[a.pos==False],lab+' 在200日线下')
    else:
        summ(a[a.seg<=2021],lab+' 2020-2021'); summ(a[a.seg==2026],lab+' 2026')
    for t in TK: summ(a[a.tk==t],lab+' '+t)
