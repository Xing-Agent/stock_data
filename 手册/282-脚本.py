# 282：《281》的两条再试小周期和相邻档（Lin 12-08 同意）
# A) 1 小时线：指数 ETF（QQQ SPY DIA IWM SMH）2015-01 到 2021-12 只取常规时段；BTC、ETH 2017-01 到 2026-11（Coinbase，24 小时）
#    「下跌」用同一周期的 20 / 50 根均线（照卡的日线定义搬到 1 小时上）；反抽高点确认后看 20 根
# B) 日线换摆动点宽度：左右各 2 根、5 根（《281》用的是 3 根）
# 定义和《281》完全一样，只换数据和参数。单进程，只用 pandas。
import pandas as pd, numpy as np
E='/home/claude/stock_data/market_ext_1105/ETF和币_1120/'
C='/home/claude/stock_data/market_tech_exam_1118/'
W=20
ETF=('QQQ','SPY','DIA','IWM','SMH')

def etf_day(t):
    x=pd.read_csv(E+f'日线/{t}_日线.csv'); x['d']=pd.to_datetime(x['date'])
    x=x[(x.d>='2004-01-01')&(x.d<='2021-12-31')]
    return x.rename(columns={'open_adj':'o','high_adj':'h','low_adj':'l','close_adj':'c'})[['d','o','h','l','c']].reset_index(drop=True)
def coin_day(t):
    x=pd.read_csv(C+f'{t}_日线_Coinbase.csv'); x['d']=pd.to_datetime(x['time']).dt.tz_localize(None)
    return x.rename(columns={'open':'o','high':'h','low':'l','close':'c'})[['d','o','h','l','c']].reset_index(drop=True)
_etf_h=None
def etf_hour(t):
    global _etf_h
    if _etf_h is None:
        _etf_h=pd.concat([pd.read_parquet(E+f'小时线_2015起/{y}.parquet',columns=['symbol','time_utc','session','open_adj','high_adj','low_adj','close_adj']) for y in range(2015,2022)])
        _etf_h=_etf_h[_etf_h.session=='regular']
    x=_etf_h[_etf_h.symbol==t].sort_values('time_utc')
    return x.rename(columns={'time_utc':'d','open_adj':'o','high_adj':'h','low_adj':'l','close_adj':'c'})[['d','o','h','l','c']].reset_index(drop=True)
def coin_hour(t):
    x=pd.concat([pd.read_parquet(E+f'币_小时线_Coinbase/{y}.parquet',columns=['symbol','time_utc','open','high','low','close']) for y in range(2017,2027)])
    x=x[x.symbol==t].sort_values('time_utc')
    return x.rename(columns={'time_utc':'d','open':'o','high':'h','low':'l','close':'c'})[['d','o','h','l','c']].reset_index(drop=True)

def prep(x,K):
    h,l,c=x.h.values,x.l.values,x.c.values
    pc=np.r_[c[0],c[:-1]]
    tr=np.maximum(h-l,np.maximum(abs(h-pc),abs(l-pc)))
    x['atr']=pd.Series(tr).rolling(14).mean()
    m20=x.c.rolling(20).mean(); m50=x.c.rolling(50).mean()
    x['down']=(x.c<m20)&(m20<m50)&(m20<m20.shift(3))
    n=len(x); ph=np.zeros(n,bool); pl=np.zeros(n,bool)
    for i in range(K,n-K):
        if h[i]==h[i-K:i+K+1].max() and h[i]>h[i-K:i].max(): ph[i]=True
        if l[i]==l[i-K:i+K+1].min() and l[i]<l[i-K:i].min(): pl[i]=True
    x['ph']=ph; x['pl']=pl
    return x
def piv_seq(x):
    seq=[]
    H=x.h.values; L=x.l.values; PH=x.ph.values; PL=x.pl.values
    for i in range(len(x)):
        for t,v,on in (('H',H[i],PH[i]),('L',L[i],PL[i])):
            if not on: continue
            if seq and seq[-1][0]==t:
                if (t=='H' and v>seq[-1][2]) or (t=='L' and v<seq[-1][2]): seq[-1]=(t,i,v)
            else: seq.append((t,i,v))
    return seq
def outcome(x,iB,L,B,K):
    s=iB+K; e=min(s+W,len(x))
    if e-s<W: return None
    a=x.atr.iat[iB]; lo=x.l.values[s:e].min()
    return lo<L, max(0.0,(L-lo)/a), (x.c.iat[s-1]-lo)/a, (x.c.values[s:e]>B).any()

def run(series,K):
    r1=[];r2=[]
    for name,grp,x in series:
        x=prep(x.copy(),K); seq=piv_seq(x); chain=0
        dn=x.down.values; atr=x.atr.values
        for k in range(2,len(seq)):
            (t0,i0,H),(t1,i1,L),(t2,i2,B)=seq[k-2],seq[k-1],seq[k]
            if not (t0=='H' and t1=='L' and t2=='H'): continue
            if not dn[i1] or np.isnan(atr[i2]): chain=0; continue
            if B<H: chain=chain+1 if chain>0 else 1
            else: chain=0; continue
            o=outcome(x,i2,L,B,K)
            if o is None: continue
            broke,extra,drop,rev=o
            r1.append(dict(grp=grp,r=(B-L)/(H-L),broke=broke,extra=extra,drop=drop))
            r2.append(dict(grp=grp,n=min(chain,5),broke=broke,drop=drop,big=drop>=3,rev=rev))
    return pd.DataFrame(r1),pd.DataFrame(r2)

lab=['没到0.382','0.382~0.5','0.5~0.618','0.618~1']
f1=dict(次数=('broke','size'),跌破前低=('broke','mean'),破后再跌ATR中位=('extra','median'),最多跌ATR中位=('drop','median'))
f2=dict(次数=('broke','size'),跌破前低=('broke','mean'),最多跌ATR中位=('drop','median'),跌超3ATR=('big','mean'),又收回这次反抽高点=('rev','mean'))
def report(title,d1,d2):
    d1['档']=pd.cut(d1.r,[0,.382,.5,.618,1],labels=lab,include_lowest=True)
    print(f'\n######## {title}')
    print('-- 第 1 条：反抽高度');
    for g,dd in list(d1.groupby('grp'))+[('全部',d1)]:
        print(f'[{g}]'); print(dd.groupby('档',observed=False).agg(**f1).round(2).to_string())
    print('-- 第 2 条：第几次反抽')
    for g,dd in list(d2.groupby('grp'))+[('全部',d2)]:
        print(f'[{g}]'); print(dd.groupby('n').agg(**f2).round(2).rename(index={5:'5+'}).to_string())

pd.set_option('display.width',200)
hour=[(t,'ETF 1小时 2015-2021',etf_hour(t)) for t in ETF]+[(t,'币 1小时 2017-2026',coin_hour(t)) for t in ('BTC','ETH')]
report('A · 1 小时线，摆动点左右各 3 根',*run(hour,3))
day=[(t,'ETF 日线 2004-2021',etf_day(t)) for t in ETF]+[(t,'币 日线 2017-2026',coin_day(t)) for t in ('BTC','ETH')]
for K in (2,5):
    report(f'B · 日线，摆动点左右各 {K} 根',*run(day,K))
