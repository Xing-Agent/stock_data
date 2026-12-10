# 290：《289》待拍板第 1 条（Lin 12-10 同意先拿历史试）
# 反弹过了 0.5 的那些，按「在过线以后收盘站上线几次」分：0 次＝只是影线扫过就收回（扫一针）；1 次；2 次以上＝站住过。
# 线：反弹过了 0.618 用 0.618 那条，过了 0.5 没过 0.618 用 0.5 那条。比较之后 20 根跌破前低的比例。
# 其它定义、数据、时间段和《282》完全一样（函数原样搬过来）。单进程，只用 pandas。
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


def run2(series,K):
    out=[]
    for name,grp,x in series:
        x=prep(x.copy(),K); seq=piv_seq(x)
        dn=x.down.values; atr=x.atr.values; hh=x.h.values; cc=x.c.values
        for k in range(2,len(seq)):
            (t0,i0,H),(t1,i1,L),(t2,i2,B)=seq[k-2],seq[k-1],seq[k]
            if not (t0=='H' and t1=='L' and t2=='H'): continue
            if not dn[i1] or np.isnan(atr[i2]) or B>=H: continue
            r=(B-L)/(H-L)
            o=outcome(x,i2,L,B,K)
            if o is None: continue
            broke,extra,drop,rev=o
            if r<0.5: kind='没过0.5'; lv=None
            else:
                lv=L+(0.618 if r>=0.618 else 0.5)*(H-L)
                j=i1+np.argmax(hh[i1:i2+1]>lv)          # 第一次碰到线的那根
                na=int((cc[j:i2+2]>lv).sum())             # 到高点后一根为止，收盘在线上几次
                kind='扫一针（0次站上）' if na==0 else ('站上1次' if na==1 else '站上2次以上')
                kind=('过0.618 ' if r>=0.618 else '0.5~0.618 ')+kind
            out.append(dict(grp=grp,kind=kind,broke=broke,extra=extra,drop=drop))
    return pd.DataFrame(out)
pd.set_option('display.width',200)
f=dict(次数=('broke','size'),跌破前低=('broke','mean'),破后再跌ATR中位=('extra','median'),最多跌ATR中位=('drop','median'))
def rep(t,d):
    print(f'\n######## {t}')
    for g,dd in list(d.groupby('grp'))+[('全部',d)]:
        print(f'[{g}]'); print(dd.groupby('kind').agg(**f).round(2).to_string())
hour=[(t,'ETF 1小时 2015-2021',etf_hour(t)) for t in ETF]+[(t,'币 1小时 2017-2026',coin_hour(t)) for t in ('BTC','ETH')]
rep('1 小时线，摆动点左右各 3 根',run2(hour,3))
day=[(t,'ETF 日线 2004-2021',etf_day(t)) for t in ETF]+[(t,'币 日线 2017-2026',coin_day(t)) for t in ('BTC','ETH')]
rep('日线，摆动点左右各 3 根',run2(day,3))
