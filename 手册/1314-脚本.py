# 1314：试《1313》待拍板第 1 条（Lin 12-19 回「ok」= 照倾向办）——
# Lin 原话（v1 第 659 轮）：「昨天晚上其实很经典，就是盘前的话它其实稍微下跌了一下，然后……盘涨，然后顺势暴拉……还是得看到时候盘涨阴跌吧。」
# 经验：美股开盘前那几个小时走成「盘涨」（低点一点点抬高）还是「阴跌」（高点一点点下移），看开盘后往哪走。
# 先问 Gemini（新开对话，没告诉它我们有什么），照它的定义和我们的定义各测一次。
# 现货 2016–2021 的分钟线只有常规时段（09:30–16:00），没有盘前，只能用币安美股永续（24 小时）——2026 年，到 12-11。
# 单进程，pandas / numpy。
import numpy as np, pandas as pd, os, sys
OUT='/home/claude/stock_data/手册/1314-输出/'; os.makedirs(OUT,exist_ok=True)
P='/home/claude/stock_data/market_ext_1105/币安美股永续_1212/'
MAIN=['TQQQ','SOXL']; REF=['QQQ']
# 补充池：成交多的美股和 ETF 永续（只当补充，看方向是不是一样）
EXTRA=['SPY','IWM','SMH','NVDA','TSLA','AAPL','MSFT','AMZN','META','GOOGL','AMD','AVGO','MU','PLTR','COIN','MSTR','NFLX','ORCL','TSM','HOOD']
START={'TQQQ':'2026-07-13','SOXL':'2026-05-29','QQQ':'2026-04-20'}
log=[]
def say(*a):
    s=' '.join(str(x) for x in a); print(s); log.append(s)
rng=np.random.default_rng(7)
def ci(v):
    v=np.asarray(v,float); v=v[~np.isnan(v)]
    if len(v)<5: return (np.nan,np.nan)
    b=[rng.choice(v,len(v)).mean() for _ in range(2000)]
    return (np.percentile(b,2.5),np.percentile(b,97.5))

def load(s):
    p=pd.read_csv(P+s+'/5m.csv.gz',usecols=['open_time','open','high','low','close','volume'])
    p['et']=pd.to_datetime(p.open_time,unit='ms',utc=True).dt.tz_convert('America/New_York')
    p=p.rename(columns={'open':'o','high':'h','low':'l','close':'c','volume':'v'})
    p['date']=p.et.dt.strftime('%Y-%m-%d'); p['t']=p.et.dt.strftime('%H:%M'); p['wd']=p.et.dt.weekday
    st=START.get(s)
    if st is None:   # 补充池：上线后先空 10 个交易日（刚上线成交薄）
        d0=sorted(p[(p.wd<5)].date.unique()); st=d0[min(10,len(d0)-1)]
    return p[p.date>=st].reset_index(drop=True)

def days(p):
    """每个工作日一行：盘前 04:00–09:30 的 15 分钟线、开盘价、10:30 收、16:00 收；日 ATR 用常规时段拼的日线、截到前一天。"""
    r=p[(p.wd<5)&(p.t>='09:30')&(p.t<'16:00')]
    g=r.groupby('date')
    D=g.agg(o=('o','first'),h=('h','max'),l=('l','min'),c=('c','last'),n=('o','size'))
    D=D[D.n>=70]   # 半天市不算
    pc=D.c.shift(1)
    tr=np.maximum(D.h-D.l,np.maximum((D.h-pc).abs(),(D.l-pc).abs()))
    D['atr']=tr.rolling(14).mean().shift(1)
    D['sma20']=D.c.rolling(20).mean().shift(1); D['sma50']=D.c.rolling(50).mean().shift(1)
    D['pc']=pc
    # 开盘后 1 小时（10:30 收）、开盘后半小时（10:00 收）
    D['c1000']=r[r.t=='09:55'].set_index('date').c.reindex(D.index)
    D['c1030']=r[r.t=='10:25'].set_index('date').c.reindex(D.index)
    # 盘前：04:00–09:30，15 分钟线 22 根；另取 07:00–09:30（10 根）当敏感性
    pm=p[(p.wd<5)&(p.t>='04:00')&(p.t<'09:30')].copy()
    pm['b']=pm.t.str[:3]+(pm.t.str[3:].astype(int)//15*15).astype(str).str.zfill(2)
    q=pm.groupby(['date','b']).agg(o=('o','first'),h=('h','max'),l=('l','min'),c=('c','last'),v=('v','sum')).reset_index()
    rows={}
    for d,x in q.groupby('date'):
        rows[d]=x.reset_index(drop=True)
    pre_v=p[(p.wd<5)&(p.t>='04:00')&(p.t<'09:30')].groupby('date').v.sum()
    D['pre_v']=pre_v.reindex(D.index); D['pre_v20']=D.pre_v.rolling(20).mean().shift(1)
    return D, rows

def seg_trend(x, k):
    """把盘前切成 k 段，看每段的低点、高点是不是一段比一段高（低）。返回 (低点抬高的段数, 高点下移的段数, 总共几步)。"""
    n=len(x); idx=np.array_split(np.arange(n),k)
    L=[x.l.values[i].min() for i in idx]; H=[x.h.values[i].max() for i in idx]
    up=sum(L[j+1]>L[j] for j in range(k-1)); dn=sum(H[j+1]<H[j] for j in range(k-1))
    hh=sum(H[j+1]>H[j] for j in range(k-1)); ll=sum(L[j+1]<L[j] for j in range(k-1))
    return up,dn,hh,ll,k-1

def label_ours(D, rows, win='04:00'):
    """我们的定义（照 Lin 的话）：盘前切 4 段（各约 80 分钟），低点 3 步里至少 2 步抬高、高点没有下移超过 1 步，而且 09:30 前最后一价比 04:00 开盘高 ≥ 0.1 个日 ATR → 盘涨；反过来 → 阴跌。"""
    lab={}
    for d in D.index:
        x=rows.get(d)
        if x is None or np.isnan(D.at[d,'atr']): continue
        x=x[x.b>=win].reset_index(drop=True)
        if len(x)<8: continue
        up,dn,hh,ll,st=seg_trend(x,4)
        drift=(x.c.iloc[-1]-x.o.iloc[0])/D.at[d,'atr']
        if up>=2 and ll<=1 and drift>=0.1: lab[d]='盘涨'
        elif dn>=2 and hh<=1 and drift<=-0.1: lab[d]='阴跌'
        else: lab[d]='都不是'
    return pd.Series(lab)

def outcome(D):
    o=pd.DataFrame(index=D.index)
    o['h1']=(D.c1030-D.o)/D.atr        # 开盘后 1 小时（09:30 开 → 10:30 收）
    o['day']=(D.c-D.o)/D.atr            # 当天（09:30 开 → 16:00 收）
    o['gap']=(D.o-D.pc)/D.atr           # 跳空（盘前已经发生的，只当描述）
    return o

def table(name, lab, o, extra_mask=None):
    df=o.join(lab.rename('lab'),how='inner').dropna(subset=['h1','day'])
    if extra_mask is not None: df=df[extra_mask.reindex(df.index).fillna(False)]
    say(f'  [{name}] 天数 {len(df)}')
    for k in ['盘涨','阴跌','都不是']:
        x=df[df.lab==k]
        if len(x)==0: say(f'    {k}: 0 天'); continue
        sgn=1 if k!='阴跌' else -1
        a,b=ci(sgn*x.day)
        say(f'    {k}: {len(x)} 天 | 开盘后 1 小时往上 {np.mean(x.h1>0):.0%} | 当天收盘比开盘高 {np.mean(x.day>0):.0%} | 顺着说的方向平均 {sgn*x.day.mean():+.2f} 个 ATR（{a:+.2f}~{b:+.2f}）| 平均跳空 {x.gap.mean():+.2f} ATR')
    say(f'    所有日子: 开盘后 1 小时往上 {np.mean(df.h1>0):.0%} | 当天收盘比开盘高 {np.mean(df.day>0):.0%}')
    return df

if __name__=='__main__':
    allr=[]
    for grp,syms in [('主测',MAIN),('参照',REF),('补充池',EXTRA)]:
        say(f'===== {grp} =====')
        pool=[]
        for s in syms:
            try: p=load(s)
            except Exception as e: say('  读不到',s,e); continue
            D,rows=days(p); o=outcome(D)
            for win in ['04:00','07:00']:
                lab=label_ours(D,rows,win)
                df=o.join(lab.rename('lab'),how='inner').dropna(subset=['h1','day']); df['sym']=s; df['win']=win; df['grp']=grp
                df['trend']=np.where(D.pc.reindex(df.index)>D.sma50.reindex(df.index),'50日线上','50日线下')
                pool.append(df)
            if grp!='补充池':
                say(f'-- {s}（{D.index[0]} ~ {D.index[-1]}）')
                table(s+' 04:00 起',label_ours(D,rows,'04:00'),o)
        allr+=pool
    R=pd.concat(allr); R.to_csv(OUT+'每天.csv')
    def summ(df,title):
        say(f'-- {title}：{len(df)} 天')
        for k in ['盘涨','阴跌','都不是']:
            x=df[df.lab==k];
            if len(x)==0: continue
            sgn=1 if k!='阴跌' else -1; a,b=ci(sgn*x.day)
            say(f'    {k}: {len(x)} | 1 小时往上 {np.mean(x.h1>0):.0%} | 当天往上 {np.mean(x.day>0):.0%} | 顺方向 {sgn*x.day.mean():+.2f} ATR（{a:+.2f}~{b:+.2f}）')
        say(f'    全部: 1 小时往上 {np.mean(df.h1>0):.0%} | 当天往上 {np.mean(df.day>0):.0%}')
    say('===== 合在一起 =====')
    for win in ['04:00','07:00']:
        summ(R[(R.grp=='主测')&(R.win==win)],f'TQQQ+SOXL 盘前从 {win} 起')
        summ(R[(R.grp=='补充池')&(R.win==win)],f'补充池 20 只 盘前从 {win} 起')
    for tr in ['50日线上','50日线下']:
        summ(R[(R.grp!='参照')&(R.win=='04:00')&(R.trend==tr)],f'主测+补充池 · 04:00 起 · 昨收在{tr}')
    # 分前后两段（按日期中位数切）
    x=R[(R.grp!='参照')&(R.win=='04:00')]; mid=sorted(x.index)[len(x)//2]
    summ(x[x.index<mid],f'主测+补充池 · 前半段（{mid} 前）'); summ(x[x.index>=mid],f'主测+补充池 · 后半段（{mid} 起）')
    open(OUT+'结果.txt','w').write('\n'.join(log)+'\n')

# ================= Gemini 的定义（12-19 新开对话问的，原话要点见《1314》第一节）=================
# 5 分钟线，盘前 07:00–09:25（29 根）；摆动低点左右各 2 根确认，最后一个只能到 09:15 那根；至少 2 个、一个比一个高；
# 净涨幅 (09:25 收 − 07:00 开)/日 ATR 在 0.15~0.80；盘前最大回撤 ≤ 0.25 ATR；收盘价对时间回归斜率 > 0 且 R² ≥ 0.65；
# 最大一根阳线实体 ≤ 净涨幅的 35%；≥ 75% 的收盘在盘前 VWAP（07:00 起累计）上方，08:55–09:25 的收盘都不破 VWAP；
# 盘前量 ≥ 过去 20 天同时段中位数的 0.8 倍。阴跌全部镜像。剔掉每月第三个周五（期权到期 / 四巫日）。
# 成败：09:30 开盘价进，看 10:00、11:30、15:55 收；对照：所有日子、同幅度但 R² 低的「暴力拉」日子。
def gem_days(p, D):
    pm=p[(p.wd<5)&(p.t>='07:00')&(p.t<'09:30')]
    vols=pm.groupby('date').v.sum(); vmed=vols.rolling(20).median().shift(1)
    r=p[(p.wd<5)&(p.t>='09:30')&(p.t<'16:00')]
    c1000=r[r.t=='09:55'].set_index('date').c; c1130=r[r.t=='11:25'].set_index('date').c; c1555=r[r.t=='15:55'].set_index('date').c
    out={}
    for d,x in pm.groupby('date'):
        if d not in D.index or np.isnan(D.at[d,'atr']) or len(x)<27: continue
        dd=pd.Timestamp(d)
        if dd.weekday()==4 and 15<=dd.day<=21: continue      # 每月第三个周五
        A=D.at[d,'atr']; x=x.reset_index(drop=True)
        o=x.o.values; h=x.h.values; l=x.l.values; c=x.c.values; v=x.v.values; t=x.t.values
        net=(c[-1]-o[0])/A
        tt=np.arange(len(c)); b,a0=np.polyfit(tt,c,1); pred=a0+b*tt; r2=1-((c-pred)**2).sum()/max(((c-c.mean())**2).sum(),1e-12)
        pv=np.cumsum((h+l+c)/3*v)/np.maximum(np.cumsum(v),1e-12)
        last=t>='08:55'
        rv=vols.get(d,np.nan)/vmed.get(d,np.nan)
        def swings(arr,lowside):
            s=[]
            for i in range(2,len(arr)-2):
                if t[i]>'09:15': break
                w=arr[i-2:i+3]
                if (lowside and arr[i]==w.min()) or ((not lowside) and arr[i]==w.max()): s.append(arr[i])
            return s
        lab='都不是'; rough=None
        # 盘涨
        SL=swings(l,True)
        runmax=np.maximum.accumulate(h); dd_up=((runmax-l)/A).max()
        bodies=np.clip(c-o,0,None)
        if 0.15<=net<=0.80:
            rough='同幅度往上·R²低' if r2<0.65 else None
            ok=(len(SL)>=2 and all(SL[k+1]>SL[k] for k in range(len(SL)-1)) and dd_up<=0.25 and b>0 and r2>=0.65
                and bodies.max()<=0.35*(c[-1]-o[0]) and np.mean(c>pv)>=0.75 and (c[last]>=pv[last]).all() and rv>=0.8)
            if ok: lab='盘涨'
        SH=swings(h,False)
        runmin=np.minimum.accumulate(l); dd_dn=((h-runmin)/A).max()
        bodd=np.clip(o-c,0,None)
        if -0.80<=net<=-0.15:
            rough='同幅度往下·R²低' if r2<0.65 else None
            ok=(len(SH)>=2 and all(SH[k+1]<SH[k] for k in range(len(SH)-1)) and dd_dn<=0.25 and b<0 and r2>=0.65
                and bodd.max()<=0.35*(o[0]-c[-1]) and np.mean(c<pv)>=0.75 and (c[last]<=pv[last]).all() and rv>=0.8)
            if ok: lab='阴跌'
        op=D.at[d,'o']
        out[d]={'lab':lab,'rough':rough,'r1000':(c1000.get(d,np.nan)-op)/A,'r1130':(c1130.get(d,np.nan)-op)/A,'r1555':(c1555.get(d,np.nan)-op)/A,
                'down':D.at[d,'pc']<D.at[d,'sma50'] if not np.isnan(D.at[d,'sma50']) else np.nan}
    return pd.DataFrame(out).T

def gem_summ(G,title):
    G=G.dropna(subset=['r1130'])
    say(f'-- {title}：{len(G)} 天')
    for k in ['盘涨','阴跌']:
        x=G[G.lab==k]; sgn=1 if k=='盘涨' else -1
        if len(x)==0: say(f'    {k}: 0 天'); continue
        a,b=ci(sgn*x.r1130.astype(float))
        say(f'    {k}: {len(x)} 天 | 顺方向的比例 到10:00 {np.mean(sgn*x.r1000.astype(float)>0):.0%}、到11:30 {np.mean(sgn*x.r1130.astype(float)>0):.0%}、到收盘 {np.mean(sgn*x.r1555.astype(float)>0):.0%} | 到11:30 顺方向平均 {sgn*x.r1130.astype(float).mean():+.2f} ATR（{a:+.2f}~{b:+.2f}）')
    for k in ['同幅度往上·R²低','同幅度往下·R²低']:
        x=G[(G.rough==k)]; sgn=1 if '上' in k else -1
        if len(x): say(f'    对照 {k}: {len(x)} 天 | 到11:30 顺方向 {np.mean(sgn*x.r1130.astype(float)>0):.0%}')
    say(f'    所有日子：到11:30 往上 {np.mean(G.r1130.astype(float)>0):.0%}、到收盘往上 {np.mean(G.r1555.astype(float)>0):.0%}')

if __name__=='__main__':
    say('===== Gemini 的定义 =====')
    allG=[]
    for grp,syms in [('主测',MAIN),('参照',REF),('补充池',EXTRA)]:
        for s in syms:
            try: p=load(s)
            except Exception: continue
            D,_=days(p); G=gem_days(p,D); G['sym']=s; G['grp']=grp; allG.append(G)
            if grp!='补充池': gem_summ(G,s)
    G=pd.concat(allG); G.to_csv(OUT+'每天_Gemini定义.csv')
    gem_summ(G[G.grp=='主测'],'TQQQ+SOXL 合在一起')
    gem_summ(G[G.grp=='补充池'],'补充池 20 只')
    gem_summ(G[G.grp!='参照'],'主测+补充池')
    gem_summ(G[(G.grp!='参照')&(G.down==True)],'主测+补充池 · 昨收在 50 日线下（Gemini 说阴跌在弱势里更准）')
    # Gemini 建议：用 QQQ 的盘前信号，做 TQQQ 开盘后
    q=G[G.sym=='QQQ'][['lab']]; tq=G[G.sym=='TQQQ'].drop(columns=['lab']).join(q,how='inner')
    gem_summ(tq,'QQQ 盘前出信号 → 看 TQQQ 开盘后')
    open(OUT+'结果.txt','w').write('\n'.join(log)+'\n')
