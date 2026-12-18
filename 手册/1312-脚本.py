# 1312：试《1311》待拍板第 1 条（Lin 12-18 回「👌」= 照倾向办）——
# Lin 原话（v1 第 647 轮）：开盘后看半小时——想往上走，先向下扫一下然后盘涨上去；想往下走，先往上冲一下然后拉根大阴线往下砸。
# 前提：开盘前价格顶在重要阻力上（4 小时布林上轨叠日线布林中轨），大周期在跌。
# 先问 Gemini（新开对话，归进 Gemini 的 Xing Project 笔记本，没告诉它我们的结果），照它的定义和我们的宽松定义各测一次。
# 单进程，pandas / numpy。美股现货 2022 以后不读。
# 数据 A：现货 5 分钟线 2016–2021（TQQQ、SOXL，QQQ 当参照），常规时段。拆股和两段来源的断点按隔夜跳 1.8 倍以上 / 0.55 以下自动往前复权。
# 数据 B：币安美股永续 5 分钟线（TQQQ 07-13 起、SOXL 05-29 起、QQQ 04-20 起，到 12-11）。日线、ATR 用常规时段拼；4 小时线用 24 小时的永续线。
import numpy as np, pandas as pd, os, glob
OUT='/home/claude/stock_data/手册/1312-输出/'; os.makedirs(OUT,exist_ok=True)
M='/home/claude/stock_data/market_ext_1105/'
SYM=['TQQQ','SOXL','QQQ']
log=[]
def say(*a):
    s=' '.join(str(x) for x in a); print(s); log.append(s)
rng=np.random.default_rng(7)
def ci(v):
    v=np.asarray(v,float); v=v[~np.isnan(v)]
    if len(v)<5: return (np.nan,np.nan)
    b=[rng.choice(v,len(v)).mean() for _ in range(2000)]
    return (np.percentile(b,2.5),np.percentile(b,97.5))

# ---------- 读数据，整理成「每天 78 根 5 分钟」+ 4 小时线 ----------
def load_spot(s):
    fs=sorted(glob.glob(M+'盘中线_2016_2021_1209/五分钟_*.parquet'))
    x=pd.concat([pd.read_parquet(f,filters=[('ticker','==',s)]) for f in fs])
    x=x[['date','time_et','open','high','low','close','volume']].rename(columns={'open':'o','high':'h','low':'l','close':'c','volume':'v'})
    x=x.sort_values(['date','time_et']).reset_index(drop=True)
    for k in 'ohlc': x[k]=x[k].astype(float)
    # 自动复权：隔夜 今开/昨收 > 1.8 或 < 0.55 当成拆股或来源断点，往前乘因子
    d=x.groupby('date').agg(o=('o','first'),c=('c','last'))
    r=d.o/d.c.shift(1); jumps=r[(r>1.8)|(r<0.55)]   # 只认像拆股的跳（2020-03-16 SOXL 低开三成是真跌，不算）
    for day,f in jumps.items():
        m=x.date<day
        for k in 'ohlc': x.loc[m,k]*=f
        say(f'  {s} 现货在 {day} 前复权，因子 {f:.4f}')
    return x

def load_perp(s):
    p=pd.read_csv(M+'币安美股永续_1212/'+s+'/5m.csv.gz',usecols=['open_time','open','high','low','close','volume'])
    p['et']=pd.to_datetime(p.open_time,unit='ms',utc=True).dt.tz_convert('America/New_York')
    p=p.rename(columns={'open':'o','high':'h','low':'l','close':'c','volume':'v'})
    START={'TQQQ':'2026-07-13','SOXL':'2026-05-29','QQQ':'2026-04-20'}
    t=p.et.dt.strftime('%H:%M'); wd=p.et.dt.weekday
    r=p[(wd<5)&(t>='09:30')&(t<'16:00')].copy()
    r['date']=r.et.dt.strftime('%Y-%m-%d'); r['time_et']=r.et.dt.strftime('%H:%M')
    r=r[r.date>=START[s]]
    # 4 小时线（24 小时，按美东时间 0/4/8/12/16/20 点切）
    h4=p.set_index('et')[['o','h','l','c']].resample('4h').agg({'o':'first','h':'max','l':'min','c':'last'}).dropna()
    return r[['date','time_et','o','h','l','c','v']].reset_index(drop=True), h4

def daily_table(x, h4=None):
    g=x.groupby('date')
    D=g.agg(o=('o','first'),h=('h','max'),l=('l','min'),c=('c','last'),n=('o','size'))
    pc=D.c.shift(1)
    tr=np.maximum(D.h-D.l,np.maximum((D.h-pc).abs(),(D.l-pc).abs()))
    D['atr']=tr.rolling(14).mean().shift(1)            # 截至昨收
    D['sma20']=D.c.rolling(20).mean().shift(1)         # 日线布林中轨（昨收为止）
    D['sma50']=D.c.rolling(50).mean().shift(1)
    D['sma20_5']=D.c.rolling(20).mean().shift(6)
    D['hi60']=D.h.rolling(60).max().shift(1)
    D['hi20']=D.h.rolling(20).max().shift(1)
    D['pc']=pc
    dl=D.c.diff(); up=dl.clip(lower=0).rolling(14).mean(); dn=(-dl.clip(upper=0)).rolling(14).mean()
    D['rsi']=(100-100/(1+up/dn)).shift(1)
    D['cprev']=pc
    # 4 小时布林上轨：开盘前最后一根收完的 4 小时线
    if h4 is None:   # 现货：常规时段切两段 09:30–13:30 / 13:30–16:00
        x2=x.copy(); x2['seg']=np.where(x2.time_et<'13:30',0,1)
        b=x2.groupby(['date','seg']).agg(c=('c','last')).reset_index()
        m=b.c.rolling(20).mean(); sd=b.c.rolling(20).std(ddof=0)
        b['up']=m+2*sd
        last=b[b.seg==1].set_index('date').up    # 每天第二段收完 = 下一天开盘前最后一根
        D['bb4u']=last.shift(1).reindex(D.index)
    else:
        m=h4.c.rolling(20).mean(); sd=h4.c.rolling(20).std(ddof=0); up=m+2*sd
        vals=[]
        for d in D.index:
            t0=pd.Timestamp(d+' 09:30',tz='America/New_York')
            u=up[up.index+pd.Timedelta(hours=4)<=t0]
            vals.append(u.iloc[-1] if len(u) else np.nan)
        D['bb4u']=vals
    return D

# ---------- 每天开盘头 30 分钟的样子 ----------
def first30(x, D):
    rows=[]
    for d,g in x.groupby('date'):
        if d not in D.index: continue
        if D.loc[d,'n']!=78: continue     # 半天市、缺线的不算
        f=g[g.time_et<'10:00']
        if len(f)!=6: continue
        rest=g[g.time_et>='10:00']
        O=f.o.iloc[0]; H=f.h.max(); L=f.l.min(); C30=f.c.iloc[-1]
        iH=int(np.argmax(f.h.values)); iL=int(np.argmin(f.l.values))
        body=(f.o-f.c).values; rngb=(f.h-f.l).values
        rows.append(dict(date=d,O=O,H30=H,L30=L,C30=C30,iH=iH,iL=iL,
            maxbody_dn=np.nanmax(body), maxbody_dn_ratio=np.nanmax(np.where(body>0, body/np.where(rngb>0,rngb,np.nan),0)),
            big_red=np.nanmax(np.where((body>0)&(rngb>0), body*(body/np.where(rngb>0,rngb,1)>=0.65),0)),
            maxbody_any=np.nanmax(body),
            Cend=g.c.iloc[-1], Hrest=rest.h.max(), Lrest=rest.l.min(),
            rest_h=rest.h.values, rest_l=rest.l.values))
    F=pd.DataFrame(rows).set_index('date')
    return F.join(D[['atr','sma20','sma50','sma20_5','hi60','hi20','rsi','pc','bb4u']])

def R_trade(row, side, stop):
    """10:00 收盘进场，止损 stop，拿到 16:00 收盘。同根先碰止损算止损。返回 R。"""
    e=row.C30; risk=(e-stop)*side
    if not risk>0: return np.nan
    for h,l in zip(row.rest_h,row.rest_l):
        if side==1 and l<=stop: return -1.0
        if side==-1 and h>=stop: return -1.0
    return (row.Cend-e)*side/risk

def label(F, mode):
    a=F.atr; O=F.O; rg=(F.H30-F.L30).replace(0,np.nan)
    if mode=='G':   # Gemini 原定义
        A=((F.iL<F.iH)|(F.iL<=2)) & ((O-F.L30)>=0.15*a) & (F.C30>O) & ((F.C30-F.L30)/rg>=0.70)
        B=((F.iH<F.iL)|(F.iH<=2)) & ((F.H30-O)>=0.15*a) & (F.big_red>=0.15*a) & (F.C30<O) & ((F.H30-F.C30)/rg>=0.70)
        R=(F.bb4u+F.sma20)/2
        res=((F.bb4u-F.sma20).abs()<=0.30*a) & (O>=R-0.5*a) & (O<=R+0.25*a)
        res5=((F.bb4u-F.sma20).abs()<=0.50*a) & (O>=R-0.5*a) & (O<=R+0.25*a)
        c1=(F.pc<F.sma20)&((F.sma20<F.sma50)|(F.sma20<F.sma20_5))
        c2=(F.pc<=F.hi60*0.90)
        c3=(F.rsi<50)
        down=(c1.astype(int)+c2.astype(int)+c3.astype(int))>=2
    else:           # 我们的宽松定义：照 Lin 的话，少几道门槛
        A=(F.iL<F.iH) & ((O-F.L30)>=0.10*a) & (F.C30>O)
        B=(F.iH<F.iL) & ((F.H30-O)>=0.10*a) & (F.maxbody_any>=0.10*a) & (F.C30<O)
        lv=pd.concat([F.bb4u,F.sma20,F.hi20],axis=1)
        near=((lv.sub(O,axis=0)).abs().le(0.5*a,axis=0)).any(axis=1)   # 开盘价离三条线任一条 0.5 个 ATR 以内
        res=near; res5=near
        down=(F.pc<F.sma50)
    return A.fillna(False),B.fillna(False),res.fillna(False),res5.fillna(False),down.fillna(False)

def summarize(F, name, mode):
    A,B,res,res5,down=label(F,mode)
    bg=res&down
    ret=(F.Cend-F.C30)/F.atr          # 10:00 到收盘，单位：日 ATR
    def line(tag,mask,side):
        n=int(mask.sum())
        if n==0: return f'{tag}: 0 次'
        r=ret[mask]*side
        win=(r>0).mean()
        if side==1: Rv=[R_trade(F.loc[d],1,F.loc[d,'L30']-0.05*F.loc[d,'atr']) for d in F.index[mask]]
        else: Rv=[R_trade(F.loc[d],-1,F.loc[d,'H30']+0.05*F.loc[d,'atr']) for d in F.index[mask]]
        lo,hi=ci(Rv); mR=np.nanmean(Rv)
        return f'{tag}: {n} 次，10:00→收盘 顺着说的方向走的 {win:.0%}，平均 {r.mean():+.2f} 个日 ATR；10:00 进、止损放头半小时高/低点外，平均 {mR:+.2f}R（{lo:+.2f}~{hi:+.2f}）'
    say(f'== {name} · {"Gemini 原定义" if mode=="G" else "我们的宽松定义"} ==')
    say(f'  交易日 {len(F)}；背景（顶在阻力 + 大周期跌）{int(bg.sum())} 天；只看大周期跌 {int(down.sum())} 天')
    say('  '+line('背景里 先冲后砸 → 看跌',bg&B,-1))
    say('  '+line('背景里 先下后涨 → 看涨',bg&A,1))
    say('  '+line('背景里 两样都没有（对照，看跌）',bg&~A&~B,-1))
    say('  '+line('只要大周期跌，先冲后砸 → 看跌',down&B,-1))
    say('  '+line('只要大周期跌，先下后涨 → 看涨',down&A,1))
    say('  '+line('不看背景，先冲后砸 → 看跌',B,-1))
    say('  '+line('不看背景，先下后涨 → 看涨',A,1))
    say('  '+line('所有日子（对照，看跌）',pd.Series(True,index=F.index),-1))
    if mode=='G':
        bg5=res5&down
        say('  '+line('阈值放宽到 0.5 ATR：背景里 先冲后砸 → 看跌',bg5&B,-1))
        say('  '+line('阈值放宽到 0.5 ATR：背景里 先下后涨 → 看涨',bg5&A,1))
    # 反过来读 Lin 的话：当天真涨 / 真跌的日子里，头半小时先反着扫一下的占多少（只能描述，不能拿来交易）
    dayup=F.Cend>F.O+0.3*F.atr; daydn=F.Cend<F.O-0.3*F.atr
    sweep_dn=(F.iL<F.iH)&((F.O-F.L30)>=0.10*F.atr)
    sweep_up=(F.iH<F.iL)&((F.H30-F.O)>=0.10*F.atr)
    for tag,m in [('背景里',bg),('大周期跌',down),('所有日子',pd.Series(True,index=F.index))]:
        nu=int((m&dayup).sum()); nd=int((m&daydn).sum())
        if nu and nd:
            say(f'  反着读（{tag}）：收盘比开盘涨 0.3 ATR 以上的 {nu} 天里，头半小时先往下扫 {(m&dayup&sweep_dn).sum()/nu:.0%}，先往上冲 {(m&dayup&sweep_up).sum()/nu:.0%}；'
                f'跌 0.3 ATR 以上的 {nd} 天里，先往上冲 {(m&daydn&sweep_up).sum()/nd:.0%}，先往下扫 {(m&daydn&sweep_dn).sum()/nd:.0%}')
    return dict(A=A,B=B,bg=bg,down=down)

ALL={}
say('# 数据 A：现货 5 分钟 2016–2021')
spot={}
for s in SYM:
    x=load_spot(s); D=daily_table(x); F=first30(x,D).dropna(subset=['atr','sma50','bb4u','hi60','rsi'])
    spot[s]=F
for s in SYM:
    for mode in ['G','L']:
        summarize(spot[s],'现货 '+s,mode)
say('-- TQQQ+SOXL 合在一起 --')
FF=pd.concat([spot['TQQQ'],spot['SOXL']])
FF.index=[f'{i}' for i in range(len(FF))]
for mode in ['G','L']:
    summarize(FF,'现货 TQQQ+SOXL',mode)

say('# 数据 B：币安美股永续 5 分钟（2026 年，到 12-11）')
pp={}
for s in SYM:
    x,h4=load_perp(s); D=daily_table(x,h4); F=first30(x,D).dropna(subset=['atr','sma50','bb4u','rsi'])
    F['hi60']=F.hi60.fillna(F.hi20)
    pp[s]=F
for s in SYM:
    for mode in ['G','L']:
        summarize(pp[s],'永续 '+s,mode)
PP=pd.concat([pp['TQQQ'],pp['SOXL']]); PP.index=[str(i) for i in range(len(PP))]
for mode in ['G','L']:
    summarize(PP,'永续 TQQQ+SOXL',mode)
open(OUT+'结果.txt','w').write('\n'.join(log)+'\n')
