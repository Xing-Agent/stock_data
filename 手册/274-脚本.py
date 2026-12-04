# 274：试《273》待拍板第1条——时间止损（突破后 N 根拉不开就走）
import pandas as pd, numpy as np
D='/home/claude/stock_data/market_tech_exam_1119/'
TK=['QQQ','TQQQ','SOXL','SOXX']
def load(t,kind):
    f=D+f'{t}_{"日线" if kind=="d" else "1h_含盘前盘后"}_拆股折算.csv'
    x=pd.read_csv(f); x['time']=pd.to_datetime(x['time'],utc=True)
    if kind=='h':
        et=x['time'].dt.tz_convert('America/New_York'); x=x[(et.dt.hour>=9)&(et.dt.hour<=15)&(et.dt.weekday<5)]
    return x.reset_index(drop=True)
def seg_ok(ts,kind):
    y=ts.year
    return y<=2021 if kind=='d' else (y in (2020,2021,2026))
def run(x,kind,NS,N=20,H=None):
    H=H or (40 if kind=='d' else 70)
    h,l,c=x.high.values,x.low.values,x.close.values
    tr=np.maximum(h-l,np.maximum(abs(h-np.roll(c,1)),abs(l-np.roll(c,1))))
    atr=pd.Series(tr).rolling(14).mean().values
    out=[];last=-999
    for t in range(N,len(x)-H-1):
        if not seg_ok(x.time.iloc[t],kind) or not seg_ok(x.time.iloc[t+H],kind): continue
        if not (c[t]>h[t-N:t].max() and t-last>N): continue
        last=t; e=c[t]; a=atr[t]
        if np.isnan(a) or a<=0: continue
        stop=l[t-2:t+1].min()-0.5*a; R=e-stop
        if R<=0: continue
        tgt=e+2*R
        # 照常拿：到止损（同根先算止损）或到 2R 全平，否则第 H 根收盘平
        res=(c[t+H]-e)/R; exitj=t+H
        for j in range(t+1,t+H+1):
            if l[j]<=stop: res=-1.0; exitj=j; break
            if h[j]>=tgt: res=2.0; exitj=j; break
        r={'seg':x.time.iloc[t].year,'base':res}
        for n in NS:
            walked=bool((h[t+1:t+n+1]>=e+a).any())
            r[f'w{n}']=walked
            if walked or exitj<=t+n: r[f't{n}']=res   # 走开了或 N 根内已经出场：和照常一样
            else: r[f't{n}']=(c[t+n]-e)/R           # 没走开：第 N 根收盘走
        out.append(r)
    return pd.DataFrame(out)
NS={'h':[2,4,8],'d':[2,4,8]}
for kind in ('h','d'):
    a=pd.concat([run(load(t,kind),kind,NS[kind]).assign(tk=t) for t in TK])
    groups=[('2020-2021',a[a.seg<=2021]),('2026',a[a.seg==2026])] if kind=='h' else [('2010-2015',a[a.seg<=2015]),('2016-2021',a[a.seg>=2016])]
    u='根1小时线' if kind=='h' else '天'
    for g,df in groups:
        print(f"\n[{'1小时' if kind=='h' else '日线'} {g}] 突破 {len(df)} 次；照常拿 平均 {df.base.mean():+.2f}R，到 2R {np.mean(df.base==2):.0%}，打止损 {np.mean(df.base==-1):.0%}")
        for n in NS[kind]:
            nw=df[~df[f'w{n}']]
            print(f"  {n}{u}内没走出1倍ATR: {len(nw)}次({len(nw)/len(df):.0%}) | 这批照常拿 平均 {nw.base.mean():+.2f}R、到2R {np.mean(nw.base==2):.0%}、打止损 {np.mean(nw.base==-1):.0%} | 这批第{n}根走 平均 {nw[f't{n}'].mean():+.2f}R | 全体用时间止损 平均 {df[f't{n}'].mean():+.2f}R")
