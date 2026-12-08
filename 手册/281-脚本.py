# 281：试《280》待拍板第 1、2 条（Lin 12-08 同意照倾向办）
# 1) 下跌里反抽到多高（相对前一段跌幅的 0.382 / 0.5 / 0.618）被压下来，之后跌破前低的比例是不是不一样
# 2) 下跌通道里第 1、2、3、4、5+ 次反抽受阻之后，跌得是不是一次比一次狠（「第四下以后是大瀑布」）
# 数据：指数 ETF 日线（QQQ SPY DIA IWM SMH，2004-01 到 2021-12，2022 以后封存不用）；BTC、ETH 日线（Coinbase，2017-01 到 2026-11）
# 摆动点：左右各 3 根的最高 / 最低（分形）。「日线下跌」照卡：收盘 < 20 日线 < 50 日线，且 20 日线比 3 天前低。
# 只用 pandas，单进程，几秒跑完。
import pandas as pd, numpy as np
E='/home/claude/stock_data/market_ext_1105/ETF和币_1120/日线/'
C='/home/claude/stock_data/market_tech_exam_1118/'
K=3; W=20   # 分形半宽；反抽高点之后看 20 根

def load_etf(t):
    x=pd.read_csv(E+f'{t}_日线.csv'); x['d']=pd.to_datetime(x['date'])
    x=x[(x.d>='2004-01-01')&(x.d<='2021-12-31')]
    return x.rename(columns={'open_adj':'o','high_adj':'h','low_adj':'l','close_adj':'c'})[['d','o','h','l','c']].reset_index(drop=True)
def load_coin(t):
    x=pd.read_csv(C+f'{t}_日线_Coinbase.csv'); x['d']=pd.to_datetime(x['time']).dt.tz_localize(None)
    return x.rename(columns={'open':'o','high':'h','low':'l','close':'c'})[['d','o','h','l','c']].reset_index(drop=True)

def prep(x):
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
    # 交替的高低点序列（同类相邻取更极端的）
    seq=[]
    for i in range(len(x)):
        for typ in (('H',x.h.iat[i]) if x.ph.iat[i] else None, ('L',x.l.iat[i]) if x.pl.iat[i] else None):
            if typ is None: continue
            t,v=typ
            if seq and seq[-1][0]==t:
                if (t=='H' and v>seq[-1][2]) or (t=='L' and v<seq[-1][2]): seq[-1]=(t,i,v)
            else: seq.append((t,i,v))
    return seq

def outcome(x,iB,L,Hprev):
    # 从反抽高点确认那天（iB+K）起看 W 根：跌没跌破前低 L、最多再跌几倍 ATR、有没有收盘回到这次反抽高点之上
    s=iB+K; e=min(s+W,len(x))
    if e-s<W: return None
    a=x.atr.iat[iB]
    lo=x.l.values[s:e].min(); cl=x.c.values[s:e]
    broke=lo<L
    extra=max(0.0,(L-lo)/a)            # 跌破前低之后又跌了几倍 ATR
    drop=(x.c.iat[s-1]-lo)/a           # 从确认那天收盘起最多跌几倍 ATR
    rev=(cl>Hprev).any()
    return broke,extra,drop,rev

rows1=[];rows2=[]
for name,x in [(t,load_etf(t)) for t in ('QQQ','SPY','DIA','IWM','SMH')]+[(t,load_coin(t)) for t in ('BTC','ETH')]:
    x=prep(x); seq=piv_seq(x)
    seg_of=lambda i: ('币 2017-2026' if name in ('BTC','ETH') else ('ETF 2004-2012' if x.d.iat[i].year<=2012 else 'ETF 2013-2021'))
    chain=0
    for k in range(2,len(seq)):
        (t0,i0,H),(t1,i1,L),(t2,i2,B)=seq[k-2],seq[k-1],seq[k]
        if not (t0=='H' and t1=='L' and t2=='H'): continue
        if not x.down.iat[i1] or np.isnan(x.atr.iat[i2]):
            chain=0; continue
        # 第 2 条：数第几次反抽（每次反抽高点都比上一次低才算同一条通道）
        if B<H: chain=chain+1 if chain>0 else 1
        else: chain=0; continue
        r=(B-L)/(H-L)
        o=outcome(x,i2,L,B)
        if o is None: continue
        broke,extra,drop,rev=o
        rows1.append(dict(tk=name,seg=seg_of(i2),r=r,broke=broke,extra=extra,drop=drop))
        rows2.append(dict(tk=name,seg=seg_of(i2),n=min(chain,5),broke=broke,extra=extra,drop=drop,
                          big=drop>=3, rev=rev))

d1=pd.DataFrame(rows1); d2=pd.DataFrame(rows2)
bins=[0,0.382,0.5,0.618,1.0]; lab=['没到0.382','0.382~0.5','0.5~0.618','0.618~1']
d1['grp']=pd.cut(d1.r,bins,labels=lab,include_lowest=True)
pd.set_option('display.width',200)
print('==== 第 1 条：反抽高度 vs 之后 20 根里跌破前低 ====')
for seg,g in d1.groupby('seg'):
    t=g.groupby('grp',observed=False).agg(次数=('broke','size'),跌破前低=('broke','mean'),破后再跌ATR中位=('extra','median'),最多跌ATR中位=('drop','median'))
    print('\n['+seg+']'); print(t.round(2).to_string())
t=d1.groupby('grp',observed=False).agg(次数=('broke','size'),跌破前低=('broke','mean'),破后再跌ATR中位=('extra','median'),最多跌ATR中位=('drop','median'))
print('\n[全部]'); print(t.round(2).to_string())

print('\n==== 第 2 条：第几次反抽受阻 vs 之后 20 根 ====')
f=dict(次数=('broke','size'),跌破前低=('broke','mean'),最多跌ATR中位=('drop','median'),跌超3ATR=('big','mean'),又收回这次反抽高点=('rev','mean'))
for seg,g in d2.groupby('seg'):
    print('\n['+seg+']'); print(g.groupby('n').agg(**f).round(2).rename(index={5:'5+'}).to_string())
print('\n[全部]'); print(d2.groupby('n').agg(**f).round(2).rename(index={5:'5+'}).to_string())
