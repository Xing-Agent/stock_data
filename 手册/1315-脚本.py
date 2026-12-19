# 1315：试《1313》待拍板第 2 条（Lin 12-19 回「ok」= 照倾向办）——
# Lin 的做法（v1 第 657 轮）：拿着空单，「看它底部它假跌破收回了，我就先撤了大部分」。
# 经验：拿着空单时，下面的支撑被刺破又收回（假跌破收回），先平掉大部分，不等原止损或原目标。
# 先问 Gemini（新开对话，没告诉它我们有什么），照它的定义和我们的定义各测一次。
# 单进程，pandas / numpy。美股现货 2022 以后不读。
# 数据 A：现货 5 分钟线 2016–2021（TQQQ、SOXL，QQQ 当参照），常规时段，拼成 1 小时线（09:30 起每小时一根，15:30–16:00 半根）。
# 数据 B：币安美股永续 1 小时线（24 小时，2026 年到 12-10）。
import numpy as np, pandas as pd, os, glob
OUT='/home/claude/stock_data/手册/1315-输出/'; os.makedirs(OUT,exist_ok=True)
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
    x=x[['date','time_et','open','high','low','close','volume']].rename(columns={'open':'o','high':'h','low':'l','close':'c','volume':'v'})
    x=x.sort_values(['date','time_et']).reset_index(drop=True)
    for k in 'ohlc': x[k]=x[k].astype(float)
    d=x.groupby('date').agg(o=('o','first'),c=('c','last'))
    r=d.o/d.c.shift(1); jumps=r[(r>1.8)|(r<0.55)]
    for day,f in jumps.items():
        m=x.date<day
        for k in 'ohlc': x.loc[m,k]*=f
    hh=x.time_et.str[:2].astype(int); mm=x.time_et.str[3:].astype(int)
    x['hb']=((hh*60+mm-570)//60)        # 09:30 起每 60 分钟一根
    H=x.groupby(['date','hb']).agg(o=('o','first'),h=('h','max'),l=('l','min'),c=('c','last'),v=('v','sum')).reset_index()
    D=x.groupby('date').agg(c=('c','last'),h=('h','max'),l=('l','min'))
    return H, D

def load_perp(s, start):
    p=pd.read_csv(M+'币安美股永续_1212/'+s+'/1h.csv.gz',usecols=['open_time','open','high','low','close','volume'])
    p['et']=pd.to_datetime(p.open_time,unit='ms',utc=True).dt.tz_convert('America/New_York')
    p=p.rename(columns={'open':'o','high':'h','low':'l','close':'c','volume':'v'})
    p['date']=p.et.dt.strftime('%Y-%m-%d'); p=p[p.date>=start].reset_index(drop=True)
    # 日线：常规时段拼
    t=p.et.dt.strftime('%H:%M'); r=p[(p.et.dt.weekday<5)&(t>='09:00')&(t<'16:00')]   # 1h 线 09:00 那根含开盘前半小时，近似
    D=r.groupby('date').agg(c=('c','last'),h=('h','max'),l=('l','min'))
    return p[['date','o','h','l','c','v']], D

def prep(H, D):
    H=H.reset_index(drop=True).copy()
    pc=H.c.shift(1)
    tr=np.maximum(H.h-H.l,np.maximum((H.h-pc).abs(),(H.l-pc).abs()))
    H['atr']=tr.rolling(14).mean()
    H['low20']=H.l.rolling(20).min().shift(1)
    H['vol20']=H.v.rolling(20).mean().shift(1)
    sma50=D.c.rolling(50).mean().shift(1); dprev=D.c.shift(1)
    H['down']=(dprev<sma50).reindex(H.date).values     # 昨收在日线 50 日线下（大周期在跌）
    return H

def run(H, variants, max_bars=35, R_mult=2.0, need_down=True):
    """空单：1 小时收盘跌破前 20 根最低价进场；止损 = 前 5 根最高 + 0.1 个 1 小时 ATR；目标 = 2 倍风险；最多拿 35 根。
       一次只拿一笔，平了才找下一笔。每笔对每种出场各算一次（同一批进场，成对比较）。"""
    h=H.h.values; l=H.l.values; c=H.c.values; atr=H.atr.values; low20=H.low20.values; down=H.down.values; v=H.v.values; vol20=H.vol20.values
    out=[]; i=25; n=len(H)
    while i<n-1:
        if not (c[i]<low20[i]) or np.isnan(atr[i]) or (need_down and not down[i]): i+=1; continue
        e=c[i]; st=max(h[i-4:i+1])+0.1*atr[i]; R=st-e
        if R<=0 or R>4*atr[i]: i+=1; continue
        tg=e-R_mult*R
        res={'date':H.date.iloc[i],'i':i}
        end_base=None
        for name,fn,frac in variants:
            pos=1.0; pnl=0.0; j=i+1; done=False; trig=None; minlow=l[i]
            while j<n and j<=i+max_bars:
                if h[j]>=st: pnl+=pos*(e-st); pos=0; done=True; ex='止损'; break
                if l[j]<=tg: pnl+=pos*(e-tg); pos=0; done=True; ex='目标'; break
                if fn is not None and trig is None and pos>0:
                    if fn(j,i,e,R,minlow,h,l,c,atr,v,vol20):
                        trig=j; pnl+=frac*(c[j]-0)*0+frac*(e-c[j]); pos-=frac
                        if pos<=1e-9: done=True; ex='假跌破收回平'; break
                minlow=min(minlow,l[j]); j+=1
            if not done:
                jj=min(j,n-1,i+max_bars); pnl+=pos*(e-c[jj]); ex='到时间' if trig is None else '部分平+到时间'
            res[name]=pnl/R; res[name+'_出场']=ex; res[name+'_触发']=trig is not None
            if fn is None: end_base=j
        out.append(res); i=(end_base if end_base else i+1)+1
    return pd.DataFrame(out)

# 我们的定义（照 Lin 的话）：拿着空单，下面最近的低点（进场以来创下的最低点，或进场前 10 根的最低点里更低的那个）被刺破至少 0.1 个 ATR、这根收盘回到那个低点上面 → 平。
def ours(only_profit):
    def f(j,i,e,R,minlow,h,l,c,atr,v,vol20):
        S=min(minlow, l[max(0,j-10):j].min())
        if only_profit and (e-S)<0.5*R: return False     # 只在已经往下走了半个 R 以上（跌到「目标附近的支撑」）才算
        return (l[j]<S-0.1*atr[j]) and (c[j]>S)
    return f

VARS=[('原样',None,1.0),
      ('我们·全平',ours(False),1.0),('我们·平75%',ours(False),0.75),
      ('我们·赚半R以上才算·全平',ours(True),1.0),('我们·赚半R以上才算·平75%',ours(True),0.75)]

def report(T, title, names):
    say(f'-- {title}：{len(T)} 笔')
    if len(T)==0: return
    base=T['原样']
    say(f'    原样（只按止损 / 目标 / 到时间）：平均 {base.mean():+.3f}R，赚的占 {np.mean(base>0):.0%}')
    for nm in names:
        if nm=='原样': continue
        d=T[nm]-base; a,b=ci(d); k=T[nm+'_触发'].sum()
        trg=T[T[nm+'_触发']]
        extra=''
        if len(trg):
            extra=f'｜触发的 {len(trg)} 笔：原样拿着最后 止损 {np.mean(trg["原样_出场"]=="止损"):.0%}、目标 {np.mean(trg["原样_出场"]=="目标"):.0%}、到时间 {np.mean(trg["原样_出场"]=="到时间"):.0%}；这几笔原样平均 {trg["原样"].mean():+.2f}R，改了 {trg[nm].mean():+.2f}R'
        say(f'    {nm}：平均 {T[nm].mean():+.3f}R，比原样 {d.mean():+.3f}R（{a:+.3f}~{b:+.3f}）{extra}')

if __name__=='__main__':
    import sys
    extra_vars=[]
    if os.path.exists(OUT+'gemini_def.py'):
        exec(open(OUT+'gemini_def.py').read())   # 定义 GVARS
        extra_vars=GVARS
    V=VARS+extra_vars; names=[v[0] for v in V]
    allT=[]
    for s in ['TQQQ','SOXL','QQQ']:
        H,D=load_spot(s); H=prep(H,D)
        T=run(H,V); T['sym']=s; T['src']='现货'; allT.append(T)
    S=pd.concat(allT)
    S['段']=np.where(S.date<'2019-01-01','2016–2018','2019–2021')
    say('===== 现货 1 小时线 2016–2021（大周期在跌：昨收在 50 日线下）=====')
    report(S[S.sym!='QQQ'],'TQQQ+SOXL 合在一起',names)
    for seg in ['2016–2018','2019–2021']:
        report(S[(S.sym!='QQQ')&(S.段==seg)],f'TQQQ+SOXL {seg}',names)
    for s in ['TQQQ','SOXL','QQQ']:
        report(S[S.sym==s],f'{s} 单独',names)
    # 不看大周期
    allT=[]
    for s in ['TQQQ','SOXL']:
        H,D=load_spot(s); H=prep(H,D)
        T=run(H,V,need_down=False); T['sym']=s; allT.append(T)
    report(pd.concat(allT),'TQQQ+SOXL 不看大周期（所有跌破都空）',names)
    say('===== 永续 1 小时线 2026（24 小时）=====')
    allP=[]
    for s,st in [('TQQQ','2026-07-13'),('SOXL','2026-05-29'),('QQQ','2026-04-20')]:
        H,D=load_perp(s,st); H=prep(H,D)
        T=run(H,V,max_bars=120,need_down=False); T['sym']=s; allP.append(T)   # 24 小时线：35 根常规时段 ≈ 5 天 ≈ 120 根
    Pp=pd.concat(allP)
    report(Pp[Pp.sym!='QQQ'],'永续 TQQQ+SOXL（不看大周期，样本太少）',names)
    S.to_csv(OUT+'每笔_现货.csv',index=False); Pp.to_csv(OUT+'每笔_永续.csv',index=False)
    open(OUT+'结果.txt','w').write('\n'.join(log)+'\n')

# ================= Gemini 的设计（12-19 新开对话问的，要点见《1315》第一节）=================
# 进场：1 小时收盘在 EMA20 下、EMA20 往下（比 3 根前低），而且收盘跌破前 10 根最低（结构破位）→ 下一根开盘空。
# 止损 = 前 10 根最高 + 0.25 ATR；目标 = 2R；最多拿 35 根（约 5 个交易日）。
# 支撑 = 分形低点（左右各 3 根，第 m+3 根收完才生效），50 根以内、后来没被收盘跌破、在上一根收盘下面最近的那个。
# 假跌破收回：某根最低价在 支撑−1.0 ATR 到 支撑−0.05 ATR 之间，这一根或下一根收盘回到支撑上方、收在本根上半截 → 再下一根开盘平。
# 平 100%，或平 75% 剩下的止损挪到进场价。另测：只在浮盈到过 0.8R 以后才算；同时段量 ≥ 过去 20 天同一小时均量的 1.5 倍。
# 安慰剂：同一批单子，在单子拿着的时间里随便挑一根开盘全平，看「早点平」本身值多少。
def prep_g(H):
    H=H.copy()
    H['ema20']=H.c.ewm(span=20,adjust=False).mean()
    H['hi10']=H.h.rolling(10).max(); H['lo10p']=H.l.rolling(10).min().shift(1)
    if 'hb' in H.columns:
        H['tod']=H.groupby('hb').v.transform(lambda s: s.rolling(20).mean().shift(1))
    else:
        H['tod']=H.v.rolling(20*7).mean().shift(1)
    return H

def run_g(H, max_bars=35, need_down=None, seed=0):
    o=H.o.values; h=H.h.values; l=H.l.values; c=H.c.values; atr=H.atr.values; ema=H.ema20.values
    hi10=H.hi10.values; lo10p=H.lo10p.values; v=H.v.values; tod=H.tod.values; down=H.down.values
    n=len(H); rr=np.random.default_rng(seed)
    # 分形低点：m 处是左右各 3 根里最低
    fr=np.zeros(n,bool)
    for m in range(3,n-3):
        if l[m]==l[m-3:m+4].min(): fr[m]=True
    out=[]; i=30
    while i<n-2:
        if not (c[i]<ema[i] and ema[i]<ema[i-3] and c[i]<lo10p[i]) or np.isnan(atr[i]) or (need_down is not None and down[i]!=need_down):
            i+=1; continue
        e=o[i+1]; st=hi10[i]+0.25*atr[i]; R=st-e
        if R<=0 or R>4*atr[i]: i+=1; continue
        tg=e-2*R; i0=i+1
        def sim(rule, frac, be, prof, vol, rand_exit=None):
            pos=1.0; pnl=0.0; stp=st; mfe=0.0; pend=None; t0=None; j=i0; ex=None
            while j<n and j<=i0+max_bars:
                if pend is not None and j==pend:          # 平仓（开盘价）
                    q=frac if rule else 1.0
                    pnl+=q*(e-o[j]); pos-=q
                    if pos<=1e-9: return pnl/R, '假跌破收回平' if rule else '随便平', True
                    if be: stp=min(stp,e)
                    pend=-1
                if h[j]>=stp: pnl+=pos*(e-stp); return pnl/R, '止损', pend is not None
                if l[j]<=tg: pnl+=pos*(e-tg); return pnl/R, '目标', pend is not None
                mfe=max(mfe,(e-l[j])/R)
                if rand_exit is not None and j==rand_exit and pend is None: pend=j+1
                if rule and pend is None:
                    # 支撑：j 之前已生效、50 根内、没被收盘跌破、在上一根收盘下方最近的分形低点
                    if t0 is None:
                        S=np.nan
                        for m in range(max(0,j-50),j-3):
                            if fr[m] and l[m]<c[j-1] and (c[m:j]>=l[m]).all():
                                if np.isnan(S) or l[m]>S: S=l[m]
                        if not np.isnan(S) and S-1.0*atr[j]<=l[j]<=S-0.05*atr[j]:
                            if (not prof or mfe>=0.8) and (not vol or (tod[j]>0 and v[j]/tod[j]>=1.5 if not np.isnan(tod[j]) else False)):
                                t0=j; S0=S
                    if t0 is not None and pend is None and j<=t0+1:
                        if c[j]>=S0 and (h[j]>l[j]) and (c[j]-l[j])/(h[j]-l[j])>=0.5: pend=j+1
                    if t0 is not None and pend is None and j>t0+1: t0=None
                j+=1
            jj=min(j-1,n-1); pnl+=pos*(e-c[jj]); return pnl/R,'到时间', pend is not None
        res={'date':H.date.iloc[i]}
        b,bx,_=sim(False,0,False,False,False); res['原样']=b; res['原样_出场']=bx
        for nm,frac,be,prof,vol in [('G·平100%',1.0,False,False,False),('G·平75%剩下挪保本',0.75,True,False,False),
                                    ('G·浮盈到过0.8R才算·平75%挪保本',0.75,True,True,False),('G·加量1.5倍·平75%挪保本',0.75,True,False,True)]:
            r_,x_,t_=sim(True,frac,be,prof,vol); res[nm]=r_; res[nm+'_出场']=x_; res[nm+'_触发']=t_
        # 安慰剂：随便挑一根平（20 次取平均）
        L=max(1,min(max_bars,n-1-i0)); rs=[sim(False,0,False,False,False,rand_exit=i0+int(rr.integers(0,L)))[0] for _ in range(20)]
        res['随便挑一根全平']=np.mean(rs); res['随便挑一根全平_触发']=True; res['随便挑一根全平_出场']='随便平'
        out.append(res)
        # 下一笔：等这一笔原样平了以后
        j=i0; 
        while j<n and j<=i0+max_bars and not (h[j]>=st or l[j]<=tg): j+=1
        i=j+1
    return pd.DataFrame(out)

GN=['原样','G·平100%','G·平75%剩下挪保本','G·浮盈到过0.8R才算·平75%挪保本','G·加量1.5倍·平75%挪保本','随便挑一根全平']
if __name__=='__main__':
    say('===== Gemini 的设计：现货 1 小时线 2016–2021 =====')
    allT=[]
    for s in ['TQQQ','SOXL','QQQ']:
        H,D=load_spot(s); H=prep(H,D); H=prep_g(H)
        T=run_g(H); T['sym']=s; allT.append(T)
    G=pd.concat(allT); G['段']=np.where(G.date<'2019-01-01','2016–2018','2019–2021')
    report(G[G.sym!='QQQ'],'TQQQ+SOXL（Gemini 的进场，不看大周期）',GN)
    for seg in ['2016–2018','2019–2021']: report(G[(G.sym!='QQQ')&(G.段==seg)],f'TQQQ+SOXL {seg}',GN)
    report(G[G.sym=='QQQ'],'QQQ',GN)
    say('===== Gemini 的设计：永续 1 小时线 2026 =====')
    allP=[]
    for s,st in [('TQQQ','2026-07-13'),('SOXL','2026-05-29')]:
        H,D=load_perp(s,st); H=prep(H,D); H=prep_g(H)
        T=run_g(H,max_bars=120); T['sym']=s; allP.append(T)
    report(pd.concat(allP),'永续 TQQQ+SOXL',GN)
    G.to_csv(OUT+'每笔_Gemini设计_现货.csv',index=False)
    open(OUT+'结果.txt','w').write('\n'.join(log)+'\n')
