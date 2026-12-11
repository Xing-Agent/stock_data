# 292：Lin 12-11 让试的两件事（单进程，只用 pandas / numpy）
# 一、几个顶（或几个底）的同一价位，第 2、3、4 次去碰的时候：
#     碰了几次 × 最后一段是「盘涨（贴着慢慢涨上去）」还是「急拉」 × 大周期顺不顺 → 之后 20 根有没有突破。
#     做空那边（几个底、阴跌）把价格上下翻过来，用同一套算。
#     另记一样：这次碰之前的那次回落（翻过来就是跌破底部前的那次反抽）是不是这个价位以来最深的（Lin 说的「诱多最高」）。
# 二、突破以后剩下半仓的止损：挪到成本 / 挪到这一段的 0.382 外面 / 两者取近的，比每笔平均。
# 数据、时间段照《290》：1 小时线 ETF（QQQ SPY DIA IWM SMH）2015–2021 常规时段；币（BTC ETH）2017–2026；日线 ETF 2004–2021、币 2017–2026。
import pandas as pd, numpy as np, sys
E='/home/claude/stock_data/market_ext_1105/ETF和币_1120/'
C='/home/claude/stock_data/market_tech_exam_1118/'
ETF=('QQQ','SPY','DIA','IWM','SMH')
K=3            # 摆动点左右各 3 根
TOL=0.5        # 两个顶相差不超过 0.5 个 ATR 算同一价位
W=20           # 碰到以后看 20 根
BRK=0.25       # 收盘高出价位 0.25 个 ATR 算突破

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

def flip(x):
    y=x.copy(); y['h']=-x.l; y['l']=-x.h; y['c']=-x.c; y['o']=-x.o; return y

def events(x):
    h=x.h.values; l=x.l.values; c=x.c.values; n=len(x)
    pc=np.r_[c[0],c[:-1]]
    atr=pd.Series(np.maximum(h-l,np.maximum(abs(h-pc),abs(l-pc)))).rolling(14).mean().values
    m200=pd.Series(c).rolling(200).mean().values
    up=(c>m200)&(m200>np.r_[np.full(50,np.nan),m200[:-50]])   # 大周期往上：在 200 根均线上、均线比 50 根前高
    ph=np.zeros(n,bool)
    for i in range(K,n-K):
        if h[i]==h[i-K:i+K+1].max() and h[i]>h[i-K:i].max(): ph[i]=True
    lv=[]; ev=[]
    for j in range(n):
        a=atr[j]
        if np.isnan(a) or a<=0: continue
        # 新确认的顶
        p=j-K
        if p>=0 and ph[p]:
            v=h[p]; hit=None
            for L in lv:
                if abs(v-L['P'])<=TOL*atr[p]: hit=L; break
            if hit:
                hit['dips'].append(hit['cur_dip']); hit['cur_dip']=0.0
                hit['n']+=1; hit['P']=max(hit['P'],v); hit['last']=p; hit['armed']=False
            else:
                lv.append(dict(P=v,n=1,last=p,armed=False,dips=[],cur_dip=0.0))
        keep=[]
        for L in lv:
            P=L['P']
            if j<=L['last']+K: keep.append(L); continue
            L['cur_dip']=max(L['cur_dip'],(P-l[j])/a)
            if c[j]>P+BRK*a: continue                      # 已经突破，这个价位不再跟
            if j-L['last']>300 or c[j]<P-15*a: continue    # 太久或离太远，不再跟
            if not L['armed'] and c[j]<P-1.0*a: L['armed']=True
            if L['armed'] and h[j]>=P-0.3*a and j>=7:
                w=slice(j-5,j)
                rng=(h[w]-l[w]).max()
                grind=(rng<=1.2*a) and ((c[w]>=P-1.5*a).sum()>=3) and (l[j-1]>=l[j-5])
                spike=c[j-6]<P-2.5*a
                style='盘涨' if grind else ('急拉' if spike else '其他')
                deep=bool(L['dips']) and L['cur_dip']>=max(L['dips'])
                ev.append(dict(j=j,P=P,a=a,n=min(L['n'],4),style=style,up=bool(up[j]),deep=deep,dip=L['cur_dip']))
                L['armed']=False
            keep.append(L)
        lv=keep
    rows=[]
    for e in ev:
        j,P,a=e['j'],e['P'],e['a']
        if j+W+130>=n: continue
        cc=c[j:j+W]; brk=np.where(cc>P+BRK*a)[0]
        broke=len(brk)>0
        r=dict(e); r['broke']=broke
        r['follow']=(h[j:j+40].max()-P)/a
        if broke:
            b=j+brk[0]
            r['false']=bool((c[b+1:b+6]<P).any())
            r.update(trade(x,h,l,c,atr,b,j,e))
        rows.append(r)
    return rows

def trade(x,h,l,c,atr,b,j,e):
    # 突破那根收盘进，止损放在「碰价位到突破」这几根的最低点再往下 0.2 ATR；1.5 倍风险平一半。
    a=atr[b]; ent=c[b]; st=min(l[j:b+1])-0.2*a
    R=ent-st
    if R<0.5*a: st=ent-0.5*a; R=0.5*a
    tp=ent+1.5*R
    legLow=e['P']-e['dip']*e['a']
    out={}
    k=b+1; hit=None
    while k<b+121:
        if l[k]<=st: hit=('stop',k); break
        if h[k]>=tp: hit=('tp',k); break
        k+=1
    if hit is None: out['全仓R']=(c[b+120]-ent)/R; out['到1.5R']=False; return out
    if hit[0]=='stop': out['全仓R']=-1.0; out['到1.5R']=False; return out
    out['到1.5R']=True; t=hit[1]
    res={}
    for name in ('挪成本','挪0.382外','两者取近'):
        H=h[t]; s=ent if name!='挪0.382外' else -1e18
        ex=None
        for k in range(t+1,b+121):
            if name!='挪成本':
                s382=H-0.382*(H-legLow)-0.1*atr[k-1]   # 从这一段起点到目前最高点，回撤 0.382 再让 0.1 ATR，只往上挪
                s=max(s,s382)
            if l[k]<=s: ex=s; break
            H=max(H,h[k])
        if ex is None: ex=c[b+120]
        res[name]=(ex-ent)/R
    for name,v in res.items():
        out['剩半仓R_'+name]=v; out['全仓R_'+name]=0.5*1.5+0.5*v
    return out

def collect(series):
    R=[]
    for name,grp,x in series:
        for side,xx in (('顶·往上突破',x),('底·往下跌破',flip(x))):
            for r in events(xx):
                r.update(grp=grp,side=side,sym=name); R.append(r)
    return pd.DataFrame(R)

pd.set_option('display.width',220)
def rep(title,d):
    print(f'\n################ {title}')
    for side,ds in d.groupby('side'):
        trend='顺（大周期涨）' if side.startswith('顶') else '顺（大周期跌）'
        ds=ds.assign(大周期=np.where(ds.up,trend,'不顺'))
        print(f'\n==== {side}')
        print('-- 第几次碰（1=第二次去碰）× 大周期：之后 20 根突破的比例 / 次数')
        print(ds.pivot_table(index='n',columns='大周期',values='broke',aggfunc=['mean','size']).round(2).to_string())
        print('-- 大周期顺的里面，碰的次数 × 最后一段怎么上来的')
        dd=ds[ds.up]
        print(dd.pivot_table(index='n',columns='style',values='broke',aggfunc=['mean','size']).round(2).to_string())
        print('-- 大周期不顺的里面，碰的次数 × 最后一段怎么上来的')
        dd=ds[~ds.up]
        print(dd.pivot_table(index='n',columns='style',values='broke',aggfunc=['mean','size']).round(2).to_string())
        print('-- 已经碰过 3 次以上（n>=3）：这次碰之前那次回落是不是这个价位以来最深的')
        dd=ds[ds.n>=3]
        print(dd.groupby(['大周期','deep']).agg(次数=('broke','size'),突破=('broke','mean'),后40根冲出ATR中位=('follow','median')).round(2).to_string())
        b=ds[ds.broke]
        print('-- 突破了的：5 根内又收回价位里面的比例（假突破）')
        print(b.groupby(['大周期',b.n.clip(upper=3)]).agg(次数=('false','size'),假突破=('false','mean')).round(2).to_string())
        t=b[b['到1.5R']==True]
        cols=['剩半仓R_挪成本','剩半仓R_挪0.382外','剩半仓R_两者取近']
        print('-- 突破后进、到 1.5 倍风险平了一半的：剩下半仓三种挪法的每笔平均（单位：倍风险），以及到 1.5 倍的比例')
        g=t.groupby(['大周期',t.n.clip(upper=3)])[cols].mean().round(3)
        g['次数']=t.groupby(['大周期',t.n.clip(upper=3)]).size()
        print(g.to_string())
        print('  到 1.5 倍风险的比例：',b.groupby('大周期')['到1.5R'].mean().round(2).to_dict())

hour=[(t,'ETF 1小时 2015-2021',etf_hour(t)) for t in ETF]+[(t,'币 1小时 2017-2026',coin_hour(t)) for t in ('BTC','ETH')]
H=collect(hour)
rep('1 小时线 · 全部',H)
for g,d in H.groupby('grp'): rep('1 小时线 · '+g,d)
day=[(t,'ETF 日线 2004-2021',etf_day(t)) for t in ETF]+[(t,'币 日线 2017-2026',coin_day(t)) for t in ('BTC','ETH')]
D=collect(day)
rep('日线 · 全部',D)
H.to_csv('/home/claude/stock_data/手册/292-输出/事件_1小时.csv',index=False)
D.to_csv('/home/claude/stock_data/手册/292-输出/事件_日线.csv',index=False)
