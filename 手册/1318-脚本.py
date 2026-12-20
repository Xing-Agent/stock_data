# 1318：试《1317》待拍板——大周期在跌、没筑底急拉到 0.5~0.618、超买，出派发样子后多半跌回 0.382
# 单进程 pandas。美股用 2015-2021 现货日线（前复权），信号和结果都不读 2022 以后；BTC、ETH 用 Coinbase 日线 2017-2026。
import pandas as pd, numpy as np, os
M='market_ext_1105/ETF和币_1120/日线/'
OUT='手册/1318-输出/'; os.makedirs(OUT,exist_ok=True)

def load_us(s):
    d=pd.read_csv(M+s+'_日线.csv')
    d=d.rename(columns={'open_adj':'o','high_adj':'h','low_adj':'l','close_adj':'c','volume_adj':'v'})
    d['date']=pd.to_datetime(d['date']); d=d[d.date<='2021-12-31']
    return d[['date','o','h','l','c','v']].reset_index(drop=True)
def load_cb(f):
    d=pd.read_csv(f); k=d.columns[0]
    d=d.rename(columns={k:'date','open':'o','high':'h','low':'l','close':'c','volume':'v'})
    d['date']=pd.to_datetime(d['date'].astype(str).str[:10]); return d[['date','o','h','l','c','v']].reset_index(drop=True)

def ind(d):
    pc=d.c.shift(1)
    tr=pd.concat([d.h-d.l,(d.h-pc).abs(),(d.l-pc).abs()],axis=1).max(axis=1)
    d['atr']=tr.rolling(20).mean()
    d['sma200']=d.c.rolling(200).mean(); d['sma50']=d.c.rolling(50).mean()
    d['down_slope']=d.sma200<d.sma200.shift(20)
    m=d.c.rolling(20).mean(); sd=d.c.rolling(20).std(ddof=0); d['bbu']=m+2*sd
    ln=d.l.rolling(9).min(); hn=d.h.rolling(9).max(); rsv=(d.c-ln)/(hn-ln)*100
    K=[50.];D=[50.]
    for x in rsv.fillna(50).values[1:]:
        K.append(K[-1]*2/3+x/3); D.append(D[-1]*2/3+K[-1]/3)
    d['J']=3*np.array(K)-2*np.array(D)
    return d

def scan(d, cfg, start):
    """cfg: strict(Gemini) / loose(Lin) / 消融开关"""
    n=len(d); res=[]; cool=-1
    H=d.h.values; L=d.l.values; C=d.c.values; O=d.o.values; A=d.atr.values; J=d.J.values; BB=d.bbu.values
    for t in range(220,n-1):
        if d.date[t]<start or t<=cool: continue
        # 大周期在跌
        if not C[t]<d.sma200[t]: continue
        if cfg['slope'] and not (d.down_slope[t] or d.sma50[t]<d.sma200[t]): continue
        # 上一段跌幅：过去 120 天最高 H，H 之后到 t 之前的最低 L
        w0=t-120; hi=w0+int(np.argmax(H[w0:t]));
        if hi>=t-2: continue
        lo=hi+int(np.argmin(L[hi:t])); Hh,Ll=H[hi],L[lo]
        if lo>=t: continue
        if Hh-Ll<5*A[lo]: continue
        rng=Hh-Ll; f382,f5,f618=Ll+.382*rng,Ll+.5*rng,Ll+.618*rng
        # 近 5 天最高碰过 0.5~0.65，而且还没有收在 0.618+0.5ATR 上面
        if not (H[t-4:t+1].max()>=f5 and H[t-4:t+1].max()<=Ll+.65*rng): continue
        if (C[lo:t+1]>f618+.5*A[t]).any(): continue
        # 第一次碰 0.5 是哪天
        tz=lo+int(np.argmax(H[lo:t+1]>=f5))
        if cfg['vrally']:
            if tz-lo>cfg['vdays']: continue
            if cfg['strict'] and ((C[lo:tz+1]<=Ll+.25*rng).sum()>5): continue
        # 超买：近 3（宽松 5）天 J>100 或收在布林上轨上面
        if cfg['ob']:
            k=cfg['obwin']
            ob=(J[t-k+1:t+1]>100).any() or (C[t-k+1:t+1]>BB[t-k+1:t+1]).any() or (H[t-k+1:t+1]>=BB[t-k+1:t+1]).any() if not cfg['strict'] else ((J[t-k+1:t+1]>100).any() or (H[t-k+1:t+1]>=BB[t-k+1:t+1]).any())
            if not ob: continue
        # 派发样子（t 日收盘看到）
        if cfg['trigger']:
            up=(H[t]-max(O[t],C[t]))/(H[t]-L[t]+1e-12)
            a=up>=0.45 and C[t]<=O[t]
            b=H[t]<H[t-1] and C[t]<L[t-1]
            c=C[t]<f5 and C[t-1]>=f5
            if not (a or b or c): continue
        # t+1 开盘进空，三重障碍 20 天
        e=O[t+1]; stop=f618+.5*A[t]
        if e>=stop or e<=f382: continue
        R=stop-e; out='到期'; pnl=None; hit_low=False
        end=min(n-1,t+20)
        for j in range(t+1,end+1):
            if L[j]<=f382: out='成'; pnl=(e-f382)/R; break
            if C[j]>stop: out='败'; pnl=-(C[j]-e)/R; break
        if pnl is None: pnl=(e-C[end])/R
        hit_low=(L[t+1:min(n,t+41)]<=Ll).any()
        res.append(dict(日期=d.date[t].date(),H=round(Hh,2),L=round(Ll,2),进=round(e,2),止损=round(stop,2),目标382=round(f382,2),
                        拉到0_5用了几天=tz-lo,结果=out,R=round(pnl,2),四十天回前低=hit_low,目标R=round((e-f382)/R,2)))
        cool=t+20
    return pd.DataFrame(res)

def base_random(d,start,k=20):
    # 对照：所有在 200 日线下的日子，次日开盘空，同样 3 个 ATR 的止损距离、同样距离的目标（1:1），看先到哪边
    H=d.h.values;L=d.l.values;C=d.c.values;O=d.o.values;A=d.atr.values; w=0;l=0
    for t in range(220,len(d)-1):
        if d.date[t]<start or not C[t]<d.sma200[t]: continue
        e=O[t+1]; s=e+1.5*A[t]; g=e-1.5*A[t]
        for j in range(t+1,min(len(d)-1,t+k)+1):
            if L[j]<=g: w+=1;break
            if C[j]>s: l+=1;break
    return w,l

CFG={
 'Gemini严格':dict(strict=True,slope=True,vrally=True,vdays=15,ob=True,obwin=3,trigger=True),
 'Lin宽松':dict(strict=False,slope=False,vrally=True,vdays=20,ob=True,obwin=5,trigger=True),
 '去掉没筑底急拉':dict(strict=False,slope=False,vrally=False,vdays=20,ob=True,obwin=5,trigger=True),
 '去掉超买':dict(strict=False,slope=False,vrally=True,vdays=20,ob=False,obwin=5,trigger=True),
 '去掉派发样子(碰到就空)':dict(strict=False,slope=False,vrally=True,vdays=20,ob=True,obwin=5,trigger=False),
 '最宽(只要200日线下碰到0.5~0.65)':dict(strict=False,slope=False,vrally=False,vdays=20,ob=False,obwin=5,trigger=False),
 '最宽+派发样子':dict(strict=False,slope=False,vrally=False,vdays=20,ob=False,obwin=5,trigger=True),
}
SYM={'QQQ':load_us('QQQ'),'TQQQ':load_us('TQQQ'),'SOXL':load_us('SOXL'),
     'BTC':load_cb('market_tech_exam_1118/BTC_日线_Coinbase.csv'),'ETH':load_cb('market_tech_exam_1118/ETH_日线_Coinbase.csv')}
start={'QQQ':pd.Timestamp('2015-01-01'),'TQQQ':pd.Timestamp('2015-01-01'),'SOXL':pd.Timestamp('2015-01-01'),'BTC':pd.Timestamp('2017-08-01'),'ETH':pd.Timestamp('2017-08-01')}
lines=[]
for s,d in SYM.items():
    d=ind(d)
    w,l=base_random(d,start[s]); lines.append(f'{s} 对照（200日线下随便哪天空，1.5ATR 止损对 1.5ATR 目标，20 天）：成 {w}、败 {l}、成的比例 {w/max(1,w+l):.0%}')
    for name,c in CFG.items():
        r=scan(d,c,start[s])
        r.to_csv(OUT+f'{s}_{name}.csv',index=False)
        if len(r)==0: lines.append(f'  {name}: 0 次'); continue
        lines.append(f'  {name}: {len(r)} 次｜成 {(r.结果=="成").sum()} 败 {(r.结果=="败").sum()} 到期 {(r.结果=="到期").sum()}｜成的比例 {(r.结果=="成").mean():.0%}｜平均 {r.R.mean():+.2f}R｜目标中位 {r.目标R.median():.2f}R｜40天回前低 {r.四十天回前低.mean():.0%}')
        if name in ('Gemini严格','Lin宽松'):
            for _,x in r.iterrows(): lines.append(f'      {x.日期} 高{x.H} 低{x.L} 拉到0.5用{x.拉到0_5用了几天}天 进{x.进} 止损{x.止损} 目标{x.目标382} → {x.结果} {x.R:+.2f}R 回前低={x.四十天回前低}')
open(OUT+'结果.txt','w').write('\n'.join(lines)+'\n'); print('\n'.join(lines))
