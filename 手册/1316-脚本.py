# 1316：《1313》待拍板第 1 条的正确读法（Lin 12-19 更正）——
# Lin 原话：「不是盘前，开盘后三十分钟之后，一般再看它盘涨还是盘跌，这是重要的方向。盘前不确定，盘前和开盘后可能基本都反过来的。
#   比如说，如果是盘前它跌了，然后开盘后拉起来了，然后又盘涨，那就要涨。反过来，如果盘前是涨的，开盘后啪一下就给打回来了，又开始阴跌，那就要跌了。」
# （Lin 说的「盘后」= 开盘后。）先问 Gemini（新开对话），照它的定义和我们的定义各测一次。
# 数据 A：现货 5 分钟线 2016–2021（TQQQ、SOXL，QQQ 参照），只有常规时段 → 「盘前涨跌」用高开低开代替。
# 数据 B：币安美股永续 5 分钟线 2026（24 小时）→ 盘前可以直接看（04:00–09:30），也算高开低开。
# 单进程，pandas / numpy。
import numpy as np, pandas as pd, os, glob, sys
OUT='/home/claude/stock_data/手册/1316-输出/'; os.makedirs(OUT,exist_ok=True)
M='/home/claude/stock_data/market_ext_1105/'
log=[]
def say(*a):
    s=' '.join(str(x) for x in a); print(s); log.append(s)
rng=np.random.default_rng(7)
def ci(v):
    v=np.asarray(v,float); v=v[~np.isnan(v)]
    if len(v)<5: return (np.nan,np.nan)
    b=[rng.choice(v,len(v)).mean() for _ in range(2000)]
    return (np.percentile(b,2.5),np.percentile(b,97.5))

def load_spot(s):
    fs=sorted(glob.glob(M+'盘中线_2016_2021_1209/五分钟_*.parquet'))
    x=pd.concat([pd.read_parquet(f,filters=[('ticker','==',s)]) for f in fs])
    x=x[['date','time_et','open','high','low','close','volume']].rename(columns={'open':'o','high':'h','low':'l','close':'c','volume':'v','time_et':'t'})
    x=x.sort_values(['date','t']).reset_index(drop=True)
    for k in 'ohlc': x[k]=x[k].astype(float)
    d=x.groupby('date').agg(o=('o','first'),c=('c','last'))
    r=d.o/d.c.shift(1); jumps=r[(r>1.8)|(r<0.55)]
    for day,f in jumps.items():
        m=x.date<day
        for k in 'ohlc': x.loc[m,k]*=f
    x['pm_drift']=np.nan
    return x

def load_perp(s, start):
    p=pd.read_csv(M+'币安美股永续_1212/'+s+'/5m.csv.gz',usecols=['open_time','open','high','low','close','volume'])
    p['et']=pd.to_datetime(p.open_time,unit='ms',utc=True).dt.tz_convert('America/New_York')
    p=p.rename(columns={'open':'o','high':'h','low':'l','close':'c','volume':'v'})
    p['date']=p.et.dt.strftime('%Y-%m-%d'); p['t']=p.et.dt.strftime('%H:%M'); wd=p.et.dt.weekday
    p=p[(wd<5)&(p.date>=start)]
    pm=p[(p.t>='04:00')&(p.t<'09:30')].groupby('date').agg(po=('o','first'),pc=('c','last'))
    r=p[(p.t>='09:30')&(p.t<'16:00')].copy()
    r=r.merge(pm,left_on='date',right_index=True,how='left')
    r['pm_raw']=r.pc-r.po
    return r[['date','t','o','h','l','c','v','pm_raw']].reset_index(drop=True)

def build(x):
    """每天一行：开盘、10:00 收、观察段、收盘；日 ATR 截到昨天。"""
    g=x.groupby('date')
    D=g.agg(o=('o','first'),h=('h','max'),l=('l','min'),c=('c','last'),n=('o','size'))
    D=D[D.n>=70]
    pc=D.c.shift(1)
    tr=np.maximum(D.h-D.l,np.maximum((D.h-pc).abs(),(D.l-pc).abs()))
    D['atr']=tr.rolling(14).mean().shift(1); D['pc']=pc
    D['sma50']=D.c.rolling(50).mean().shift(1)
    if 'pm_raw' in x.columns: D['pm_raw']=g.pm_raw.first().reindex(D.index)
    return D

def grind(seg_bars, k):
    """把一段 5 分钟线切成 k 份，看低点是不是一份比一份高（盘涨）、高点是不是一份比一份低（阴跌）。"""
    idx=np.array_split(np.arange(len(seg_bars)),k)
    L=[seg_bars.l.values[i].min() for i in idx]; H=[seg_bars.h.values[i].max() for i in idx]
    up=all(L[j+1]>L[j] for j in range(k-1)); dn=all(H[j+1]<H[j] for j in range(k-1))
    return up,dn

WINS={'10:00–11:00':('10:00','11:00',3),'10:00–10:30':('10:00','10:30',2),'10:00–11:30':('10:00','11:30',3)}

def label_days(x, D, win):
    a,b,k=WINS[win]
    rows=[]
    for d,y in x.groupby('date'):
        if d not in D.index or np.isnan(D.at[d,'atr']) or np.isnan(D.at[d,'pc']): continue
        A=D.at[d,'atr']; op=D.at[d,'o']
        c1000=y[y.t=='09:55'].c
        seg=y[(y.t>=a)&(y.t<b)]
        endc=y[y.t<b].c.iloc[-1] if len(seg) else np.nan
        if len(c1000)==0 or len(seg)<3*k: continue
        c1000=c1000.iloc[0]
        gap=(op-D.at[d,'pc'])/A
        first=(c1000-op)/A
        drift=(seg.c.iloc[-1]-c1000)/A
        up,dn=grind(seg,k)
        lab='盘涨' if (up and drift>=0.1) else '阴跌' if (dn and drift<=-0.1) else '都不是'
        pm=(D.at[d,'pm_raw']/A) if 'pm_raw' in D.columns else np.nan
        rest=(D.at[d,'c']-endc)/A
        # R：观察段结束那一刻进，止损放观察段最低（做多）/最高（做空）外 0.05 ATR，拿到收盘
        if lab=='盘涨':
            risk=(endc-seg.l.min())/A+0.05; after=y[y.t>=b]; hit=(after.l.min()-0)<seg.l.min()-0.05*A
            Rv=(-1.0 if hit else rest/risk) if risk>0 else np.nan
        elif lab=='阴跌':
            risk=(seg.h.max()-endc)/A+0.05; after=y[y.t>=b]; hit=after.h.max()>seg.h.max()+0.05*A
            Rv=(-1.0 if hit else -rest/risk) if risk>0 else np.nan
        else: Rv=np.nan
        rows.append({'date':d,'gap':gap,'pm':pm,'first':first,'lab':lab,'rest':rest,'R':Rv,
                     'trend':'50日线上' if D.at[d,'pc']>D.at[d,'sma50'] else '50日线下' if not np.isnan(D.at[d,'sma50']) else np.nan})
    return pd.DataFrame(rows).set_index('date')

def kind(T, use_pm=False):
    """Lin 的两种：盘前跌（或低开）→ 开盘后拉起来 → 盘涨；盘前涨（或高开）→ 开盘后打回来 → 阴跌。"""
    pre=T.pm if use_pm else T.gap
    k=np.where((pre<=-0.1)&(T['first']>=0.1)&(T.lab=='盘涨'),'反过来+盘涨',
      np.where((pre>=0.1)&(T['first']<=-0.1)&(T.lab=='阴跌'),'反过来+阴跌',
      np.where(T.lab=='盘涨','只是盘涨',np.where(T.lab=='阴跌','只是阴跌','都不是'))))
    return pd.Series(k,index=T.index)

def summ(T, title, use_pm=False):
    T=T.dropna(subset=['rest']).copy(); T['k']=kind(T,use_pm)
    say(f'-- {title}：{len(T)} 天；所有日子 观察段结束到收盘 往上 {np.mean(T.rest>0):.0%}')
    for k in ['反过来+盘涨','只是盘涨','反过来+阴跌','只是阴跌','都不是']:
        x=T[T.k==k]
        if len(x)==0: say(f'    {k}: 0 天'); continue
        sgn=-1 if '阴跌' in k else 1
        a,b=ci(sgn*x.rest)
        rr=x.R.dropna()
        say(f'    {k}: {len(x)} 天 | 到收盘顺着走 {np.mean(sgn*x.rest>0):.0%} | 顺方向平均 {sgn*x.rest.mean():+.2f} ATR（{a:+.2f}~{b:+.2f}）'+(f' | 带止损平均 {rr.mean():+.2f}R（止损被扫 {np.mean(rr==-1):.0%}）' if len(rr) and k!='都不是' else ''))
    return T

if __name__=='__main__':
    allS=[]
    for s in ['TQQQ','SOXL','QQQ']:
        x=load_spot(s); D=build(x)
        for w in WINS:
            T=label_days(x,D,w); T['sym']=s; T['win']=w; allS.append(T)
    S=pd.concat(allS); S.to_csv(OUT+'每天_现货.csv')
    say('===== 现货 5 分钟线 2016–2021（盘前用高开低开代替，≥0.1 个日 ATR）=====')
    for w in WINS:
        say(f'## 观察段 {w}')
        X=S[(S.win==w)&(S.sym!='QQQ')]
        summ(X,f'TQQQ+SOXL {w}')
        if w=='10:00–11:00':
            summ(X[X.index<'2019-01-01'],'  2016–2018'); summ(X[X.index>='2019-01-01'],'  2019–2021')
            summ(X[X.trend=='50日线上'],'  昨收在 50 日线上'); summ(X[X.trend=='50日线下'],'  昨收在 50 日线下')
            for s in ['TQQQ','SOXL','QQQ']: summ(S[(S.win==w)&(S.sym==s)],f'  {s} 单独')
    say('===== 永续 5 分钟线 2026（盘前：04:00–09:30 实际走法；另看高开低开）=====')
    allP=[]
    for s,st in [('TQQQ','2026-07-13'),('SOXL','2026-05-29'),('QQQ','2026-04-20')]:
        x=load_perp(s,st); D=build(x)
        T=label_days(x,D,'10:00–11:00'); T['sym']=s; allP.append(T)
    Pp=pd.concat(allP); Pp.to_csv(OUT+'每天_永续.csv')
    X=Pp[Pp.sym!='QQQ']
    summ(X,'永续 TQQQ+SOXL · 盘前看 04:00–09:30 实际走法',use_pm=True)
    summ(X,'永续 TQQQ+SOXL · 盘前看高开低开',use_pm=False)
    summ(Pp[Pp.sym=='QQQ'],'永续 QQQ · 盘前看实际走法',use_pm=True)
    open(OUT+'结果.txt','w').write('\n'.join(log)+'\n')

# ================= Gemini 的定义（12-19 新开对话问的，要点见《1316》第一节）=================
# 日 ATR 用 20 天、截到昨天。盘前：(开盘 − 昨收)/ATR，跌 ≤ −0.25、涨 ≥ +0.25，绝对值 ≤ 1.5。
# 头半小时反过来（以多为例）：(10:00 收 − 开盘)/ATR ≥ 0.20，另外三条里至少两条：收复缺口 ≥ 40%；10:00 收在头半小时区间上面 35% 里（CLV ≥ 0.65）；10:00 收在当天 VWAP 上面。
# 盘涨（10:00–11:00，12 根 5 分钟）：收盘对时间回归往上、R² ≥ 0.45；三段（各 20 分钟）低点一段比一段高；这一小时最低不破头半小时最低；
#   ≥ 80% 的收盘在当天 VWAP 上面；最大一根实体 < 0.30 ATR；这一小时涨 0.10~0.80 ATR。阴跌全部反过来。
# 成败：11:00 开盘价进，看 12:30、14:00、15:55 收；带止损版：做多跌破头半小时最低就走（做空反过来）。
# 对照：所有日子；只看盘涨（不管盘前）；只看反过来（不管后面）；顺着走没反过来 + 盘涨。
def gem(x, s):
    g=x.groupby('date'); D=g.agg(o=('o','first'),h=('h','max'),l=('l','min'),c=('c','last'),n=('o','size')); D=D[D.n>=70]
    pc=D.c.shift(1); tr=np.maximum(D.h-D.l,np.maximum((D.h-pc).abs(),(D.l-pc).abs()))
    D['atr']=tr.rolling(20).mean().shift(1); D['pc']=pc
    rows=[]
    for d,y in x.groupby('date'):
        if d not in D.index or np.isnan(D.at[d,'atr']) or np.isnan(D.at[d,'pc']): continue
        y=y.reset_index(drop=True); A=D.at[d,'atr']; op=D.at[d,'o']
        f=y[y.t<'10:00']; w=y[(y.t>='10:00')&(y.t<'11:00')]
        if len(f)<6 or len(w)<12: continue
        tp=(y.h+y.l+y.c)/3; vw=(tp*y.v).cumsum()/y.v.cumsum().replace(0,np.nan)
        c10=f.c.iloc[-1]; vw10=vw[f.index[-1]]
        gap=(op-D.at[d,'pc'])/A
        r30=(c10-op)/A; rng30=f.h.max()-f.l.min(); clv=(c10-f.l.min())/rng30 if rng30>0 else 0.5
        # 反过来
        revL=(-1.5<=gap<=-0.25) and r30>=0.20 and sum([(c10-op)>=0.4*(D.at[d,'pc']-op), clv>=0.65, c10>vw10])>=2
        revS=(0.25<=gap<=1.5) and r30<=-0.20 and sum([(op-c10)>=0.4*(op-D.at[d,'pc']), clv<=0.35, c10<vw10])>=2
        # 盘涨 / 阴跌
        cc=w.c.values; tt=np.arange(12); b,a0=np.polyfit(tt,cc,1); pred=a0+b*tt
        r2=1-((cc-pred)**2).sum()/max(((cc-cc.mean())**2).sum(),1e-12)
        L=[w.l.values[i:i+4].min() for i in (0,4,8)]; H=[w.h.values[i:i+4].max() for i in (0,4,8)]
        body=(w.c-w.o).abs().max()/A; dr=(cc[-1]-c10)/A; vww=vw[w.index].values
        up=(b>0 and r2>=0.45 and L[0]<L[1]<L[2] and w.l.min()>f.l.min() and np.mean(cc>vww)>=0.8 and body<0.30 and 0.10<=dr<=0.80)
        dn=(b<0 and r2>=0.45 and H[0]>H[1]>H[2] and w.h.max()<f.h.max() and np.mean(cc<vww)>=0.8 and body<0.30 and -0.80<=dr<=-0.10)
        aft=y[y.t>='11:00']
        if len(aft)<10: continue
        e=aft.o.iloc[0]
        def at(tm):
            z=y[y.t<tm]; return (z.c.iloc[-1]-e)/A
        r1230,r1400,r1555=at('12:30'),at('14:00'),(y.c.iloc[-1]-e)/A
        used=(y[y.t<'11:00'].h.max()-y[y.t<'11:00'].l.min())/A
        # 带止损：做多破头半小时最低、做空破头半小时最高
        stL=f.l.min(); stS=f.h.max()
        RL=((stL-e) if (aft.l<stL).any() else (y.c.iloc[-1]-e))/max(e-stL,0.05*A)
        RS=((e-stS) if (aft.h>stS).any() else (e-y.c.iloc[-1]))/max(stS-e,0.05*A)
        rows.append(dict(date=d,sym=s,gap=gap,revL=revL,revS=revS,up=up,dn=dn,r1230=r1230,r1400=r1400,r1555=r1555,used=used,RL=RL,RS=RS,
                         contL=(0.25<=gap<=1.5 and r30>=0.20),contS=(-1.5<=gap<=-0.25 and r30<=-0.20)))
    return pd.DataFrame(rows).set_index('date')

def gsum(G, title):
    say(f'-- {title}：{len(G)} 天；所有日子 11:00→收盘 往上 {np.mean(G.r1555>0):.0%}，平均 {G.r1555.mean():+.3f} ATR')
    def line(name, m, sgn, Rcol):
        x=G[m]
        if len(x)==0: say(f'    {name}: 0 天'); return
        a,b=ci(sgn*x.r1555); R=x[Rcol]
        say(f'    {name}: {len(x)} 天 | 顺着走 到12:30 {np.mean(sgn*x.r1230>0):.0%}、到14:00 {np.mean(sgn*x.r1400>0):.0%}、到收盘 {np.mean(sgn*x.r1555>0):.0%} | 到收盘平均 {sgn*x.r1555.mean():+.2f} ATR（{a:+.2f}~{b:+.2f}）| 带止损 {R.mean():+.2f}R')
    line('Lin 那种：盘前跌→拉起来→盘涨（做多）', G.revL&G.up, 1,'RL')
    line('对照：只看盘涨', G.up, 1,'RL')
    line('对照：只看盘前跌→拉起来', G.revL, 1,'RL')
    line('对照：盘前涨→接着涨→盘涨', G.contL&G.up, 1,'RL')
    line('Lin 那种：盘前涨→打回来→阴跌（做空）', G.revS&G.dn, -1,'RS')
    line('对照：只看阴跌', G.dn, -1,'RS')
    line('对照：只看盘前涨→打回来', G.revS, -1,'RS')
    line('对照：盘前跌→接着跌→阴跌', G.contS&G.dn, -1,'RS')
    x=G[(G.revL&G.up)|(G.revS&G.dn)|G.up|G.dn]
    for lo,hi in [(0,0.8),(0.8,9)]:
        m=(G.used>=lo)&(G.used<hi)
        line(f'  只看盘涨 · 到 11:00 已走 {lo}~{hi} ATR', G.up&m, 1,'RL'); line(f'  只看阴跌 · 到 11:00 已走 {lo}~{hi} ATR', G.dn&m, -1,'RS')

if __name__=='__main__' and 'gem' in sys.argv:
    say('===== Gemini 的定义：现货 2016–2021 =====')
    A=[]
    for s in ['TQQQ','SOXL','QQQ']:
        x=load_spot(s); G=gem(x,s); A.append(G)
    G=pd.concat(A); G.to_csv(OUT+'每天_Gemini定义_现货.csv')
    for s in ['TQQQ','SOXL','QQQ']: gsum(G[G.sym==s], s)
    X=G[G.sym!='QQQ']; gsum(X[X.index<'2019-01-01'],'TQQQ+SOXL 2016–2018'); gsum(X[X.index>='2019-01-01'],'TQQQ+SOXL 2019–2021')
    say('===== Gemini 的定义：永续 2026 =====')
    A=[]
    for s,st in [('TQQQ','2026-07-13'),('SOXL','2026-05-29'),('QQQ','2026-04-20')]:
        x=load_perp(s,st); A.append(gem(x,s))
    P=pd.concat(A); gsum(P[P.sym!='QQQ'],'永续 TQQQ+SOXL'); gsum(P[P.sym=='QQQ'],'永续 QQQ')
    open(OUT+'结果_Gemini定义.txt','w').write('\n'.join(log)+'\n')
