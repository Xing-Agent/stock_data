# 1304：试《1300》待拍板第 4 条（Lin 12-15 同意先拿历史试）——
# 「强的那只冲高带不动弱的；等强的掉头，弱的跌得更多；做空时空弱的那只更好」（TQQQ 对 SOXL）。
# 先问 Gemini（新开对话，没告诉它我们有什么结果），照它的定义测一次（G），再照 Lin 的场景用我们的定义测一次（L）。
# 数据 A：币安美股永续 5 分钟（两只都有的那段：2026-07-13 到 12-11，只用美东常规时段）。
# 数据 B：现货 1 小时 2015–2021（复权价，只用常规时段）。美股 2022 以后的现货不读。没扣手续费。单进程。
import numpy as np, pandas as pd, os
R='/home/claude/stock_data/'; OUT=R+'手册/1304-输出/'; os.makedirs(OUT,exist_ok=True)
P=R+'market_ext_1105/币安美股永续_1212/'; E=R+'market_ext_1105/ETF和币_1120/小时线_2015起/'
log=[]
def say(*a):
    s=' '.join(str(x) for x in a); print(s); log.append(s)
T=lambda s: pd.Timestamp(s).time()

def load_A():
    o={}
    for s in ['TQQQ','SOXL','QQQ']:
        x=pd.read_csv(P+s+'/5m.csv.gz',usecols=['open_time','open','high','low','close','volume'])
        x['et']=pd.to_datetime(x.open_time,unit='ms',utc=True).dt.tz_convert('America/New_York')
        t=x.et.dt.time; x=x[(x.et.dt.weekday<5)&(t>=T('09:30'))&(t<T('16:00'))]
        o[s]=x.rename(columns=dict(open='o',high='h',low='l',close='c',volume='v')).set_index('et')[['o','h','l','c','v']]
    return o
def load_B():
    H=pd.concat([pd.read_parquet(E+f'{y}.parquet') for y in range(2015,2022)])
    H=H[H.symbol.isin(['TQQQ','SOXL','QQQ'])&(H.session=='regular')]
    H['et']=H.time_utc.dt.tz_convert('America/New_York')
    return {s:g.sort_values('et').set_index('et')[['open_adj','high_adj','low_adj','close_adj','volume']].set_axis(['o','h','l','c','v'],axis=1) for s,g in H.groupby('symbol')}
def tr(x):
    pc=x.c.shift(1); return np.maximum(x.h-x.l,np.maximum((x.h-pc).abs(),(x.l-pc).abs()))
def prep(o,start=None):
    idx=o['TQQQ'].index.intersection(o['SOXL'].index).intersection(o['QQQ'].index); r={}
    for s,x in o.items():
        x=x.loc[idx].copy(); x['atr']=tr(x).ewm(alpha=1/14,adjust=False,min_periods=14).mean().shift(1)  # 只用前一根为止
        x['vma']=x.v.rolling(20).mean().shift(1); x['d']=x.index.date
        D=x.groupby('d').agg(o=('o','first'),h=('h','max'),l=('l','min'),c=('c','last')); D['atrD']=tr(D).rolling(14).mean(); D['ema']=D.c.ewm(span=20,adjust=False).mean()
        x['pdl']=x.d.map(D.l.shift(1)); x['pdc']=x.d.map(D.c.shift(1)); x['atrD']=x.d.map(D.atrD.shift(1)); x['dn']=x.d.map((D.c<D.ema).shift(1,fill_value=False))
        if start: x=x[x.index>=pd.Timestamp(start,tz='America/New_York')]
        r[s]=x
    return r
def short(x,i,stop,K):
    """i+1 根开盘做空，拿 K 根，不跨到数据外。返回 (R, 按自己ATR的收盘收益, 最大顺向ATR, 收盘更低?)"""
    if i+K>=len(x): return None
    a=x.atr.iat[i]; e=x.o.iat[i+1]; risk=stop-e
    if not (risk>0 and a>0): return None
    w=x.iloc[i+1:i+1+K]; rr=(e-w.c.iat[-1])/risk
    if (w.h>=stop).any(): rr=-1.0
    return rr,(e-w.c.iat[-1])/a,(e-w.l.min())/a,w.c.iat[-1]<e,risk/a

def gem(r,N,K,wide,vol):
    rows=[]; base=[]; dd=r['TQQQ'].d.values
    for wk,st in (('SOXL','TQQQ'),('TQQQ','SOXL')):
        W,S=r[wk],r[st]; last=-99; lastb=-99
        bx={s:(r[s].h.shift(1).rolling(N).max().values,r[s].l.shift(1).rolling(N).min().values) for s in (wk,st)}
        cw,aw,cs,as_=W.c.values,W.atr.values,S.c.values,S.atr.values
        for t in range(N+25,len(W)-K-1):
            if N==12 and dd[t-3]!=dd[t+K]: continue       # 5 分钟线：整笔在同一天里
            # 消融对照：弱的一跌破就空
            j=t
            if cw[j]<bx[wk][1][j]-0.1*aw[j] and (bx[wk][0][j]-bx[wk][1][j])<=wide*aw[j] and cs[j]>=bx[st][1][j] and t-lastb>=K:
                z=short(W,t,max(W.h.iat[t],bx[wk][1][j])+0.2*aw[t],K)
                if z: base.append((dd[t],wk)+z); lastb=t
            if t-last<K: continue
            hit=None
            for b in (t-1,t-2,t-3):
                L=bx[wk][1][b]
                if cw[b]<L-0.1*aw[b] and (bx[wk][0][b]-L)<=wide*aw[b] and cw[t]<L: hit=b;break
            if hit is None: continue
            Hs,Ls=bx[st][0][hit],bx[st][1][hit]
            if (Hs-Ls)>wide*as_[hit] or (cs[hit:t+1]<Ls).any(): continue
            rush=[q for q in (t-1,t-2) if S.h.iat[q]>min(Hs,Ls+0.7*(Hs-Ls))]
            if not rush or not(cs[t]<S.o.iat[t] and cs[t]<Hs and cw[t]<W.o.iat[t]): continue
            if vol and not (S.v.iat[rush[0]]<=1.2*S.vma.iat[rush[0]] and S.v.iat[t]>S.vma.iat[t]): continue
            zw=short(W,t,max(W.h.iat[t],bx[wk][1][hit])+0.2*aw[t],K); zs=short(S,t,S.h.iat[t]+0.2*as_[t],K)
            if zw and zs: rows.append((dd[t],wk,bool(r['QQQ'].dn.iat[t]))+zw+zs); last=t
    c=['R','atr收','atr最大','更低','险']
    return pd.DataFrame(rows,columns=['d','弱','跌势']+['w'+k for k in c]+['s'+k for k in c]),pd.DataFrame(base,columns=['d','弱']+c)

def ci(v,d,n=2000):
    v=np.asarray(v,float); w=pd.to_datetime(pd.Series(list(d))).dt.to_period('W').astype(str).values
    g=[v[w==k] for k in np.unique(w)]
    if len(g)<8: return '周数太少'
    s=np.array([x.sum() for x in g]); m=np.array([len(x) for x in g]); p=np.random.default_rng(1).integers(0,len(g),(n,len(g)))
    q=np.percentile(s[p].sum(1)/m[p].sum(1),[2.5,97.5]); return f'{q[0]:+.2f}~{q[1]:+.2f}'
def rep_g(df,b,tag):
    say(f'\n[G {tag}] 信号 {len(df)} 次，{df.d.nunique()} 天；弱的是 SOXL {int((df.弱=="SOXL").sum())} 次')
    if len(df)<5: return
    for lab,z in [('全部',df),('弱=SOXL',df[df.弱=='SOXL']),('弱=TQQQ',df[df.弱=='TQQQ']),('QQQ在日线EMA20下',df[df.跌势]),('QQQ在上',df[~df.跌势])]:
        if len(z)<5: say(f'  {lab}: 只有 {len(z)} 次'); continue
        say(f'  {lab} {len(z)}次: 空弱 {z.wR.mean():+.2f}R(赚{(z.wR>0).mean()*100:.0f}%, {ci(z.wR,z.d)}) 空强 {z.sR.mean():+.2f}R(赚{(z.sR>0).mean()*100:.0f}%) 弱减强 {(z.wR-z.sR).mean():+.2f}R({ci(z.wR-z.sR,z.d)}) | 收盘更低 弱{z.w更低.mean()*100:.0f}% 强{z.s更低.mean()*100:.0f}% | 按ATR收 弱{z.watr收.mean():+.2f} 强{z.satr收.mean():+.2f} 差{ci(z.watr收-z.satr收,z.d)} | 最大顺向 弱{z.watr最大.mean():.2f} 强{z.satr最大.mean():.2f}')
    say(f'  对照 弱的一跌破就空: {len(b)}次 {b.R.mean():+.2f}R 赚{(b.R>0).mean()*100:.0f}% {ci(b.R,b.d)}')

def lin(r,per_day):
    """Lin 场景：一天里第一次出现「一只收在前一天低点下面，另一只还在自己前一天低点上面」。
    先看强的之后的最大冲高能不能把弱的带回它的前一天低点上面；再等强的冲高（从分开那刻算，冲高 ≥0.15 个日ATR）后掉头
    （从冲高的最高点回落 ≥0.10 个日ATR、收盘确认），两只同时空到当天收盘 / 第二天收盘，按各自的日 ATR 算。"""
    rows=[];allday=[]
    ds=sorted(set(r['TQQQ'].d)); g={s:dict(tuple(x.groupby('d'))) for s,x in r.items()}
    for k,d in enumerate(ds[:-1]):
        a,b=g['TQQQ'][d],g['SOXL'][d]; nx={s:g[s][ds[k+1]].c.iat[-1] for s in ('TQQQ','SOXL')}
        if len(a)<per_day-1 or np.isnan(a.atrD.iat[0]) or np.isnan(a.pdl.iat[0]): continue
        n=len(a); X={'TQQQ':a,'SOXL':b}
        f=lambda s,i,e:(X[s].c.iat[i]-e)/X[s].atrD.iat[0]
        for i in range(n-1): allday.append((d,i)+tuple(f(s,i,X[s].c.iat[-1]) for s in X)+tuple(f(s,i,nx[s]) for s in X))
        ev=None
        for i in range(n-2):
            ba,bb=a.c.iat[i]<a.pdl.iat[0],b.c.iat[i]<b.pdl.iat[0]
            if ba!=bb: ev=(i,'TQQQ' if ba else 'SOXL');break
            if ba and bb: break
        if ev is None: continue
        i,wk=ev; st='SOXL' if wk=='TQQQ' else 'TQQQ'; W,S=X[wk],X[st]
        q=dict(d=d,i=i,弱=wk,跌势=bool(g['QQQ'][d].dn.iat[0]),分开_弱=f(wk,i,W.c.iat[-1]),分开_强=f(st,i,S.c.iat[-1]),分开_弱2=f(wk,i,nx[wk]),分开_强2=f(st,i,nx[st]),
               强收盘也破=S.c.iat[-1]<S.pdl.iat[0],弱收盘还在下=W.c.iat[-1]<W.pdl.iat[0])
        A=S.atrD.iat[0]; c0=S.c.iat[i]; top=c0; up=False
        for j in range(i+1,n):
            top=max(top,S.h.iat[j])
            if top-c0>=0.15*A and not up: up=True; q['冲高']=True
            if up and top-S.c.iat[j]>=0.10*A and S.c.iat[j]<S.o.iat[j] and j<n-1:
                q.update(j=j,掉头时弱还在下=W.c.iat[j]<W.pdl.iat[0],掉头_弱=f(wk,j,W.c.iat[-1]),掉头_强=f(st,j,S.c.iat[-1]),掉头_弱2=f(wk,j,nx[wk]),掉头_强2=f(st,j,nx[st]));break
        if q.get('冲高'): q['强冲高后弱收回过']=(W.c.iloc[i+1:(q.get('j',n-1))+1]>W.pdl.iat[0]).any()
        rows.append(q)
    return pd.DataFrame(rows),pd.DataFrame(allday,columns=['d','i','TQQQ','SOXL','TQQQ2','SOXL2'])
def rep_l(z,al,tag):
    say(f'\n[L {tag}] 分开的日子 {len(z)} 天（弱=SOXL {int((z.弱=="SOXL").sum())}）/ 全部 {al.d.nunique()} 天')
    up=z[z.冲高==True]; say(f'  强的之后有像样冲高 {len(up)} 天；到它掉头为止，弱的收回过自己前低上面 {up.强冲高后弱收回过.astype(float).mean()*100:.0f}%')
    bm=al.groupby('i')[['TQQQ','SOXL','TQQQ2','SOXL2']].mean()
    def line(lab,y,c,i):
        if len(y)<5: say(f'  {lab}: 只有 {len(y)} 天'); return
        for suf,nm in (('','到当天收盘'),('2','到第二天收盘')):
            w,s=y[c+'_弱'+suf].astype(float),y[c+'_强'+suf].astype(float)
            bw=np.mean([bm.at[int(a),k+suf] for a,k in zip(y[i],y.弱)]); bs=np.mean([bm.at[int(a),('SOXL' if k=='TQQQ' else 'TQQQ')+suf] for a,k in zip(y[i],y.弱)])
            say(f'  {lab} {len(y)}天 {nm}: 空弱 {w.mean():+.3f} 个日ATR(跌的{(w>0).mean()*100:.0f}%, {ci(w,y.d)}) 空强 {s.mean():+.3f}(跌的{(s>0).mean()*100:.0f}%) 弱减强 {(w-s).mean():+.3f}({ci(w-s,y.d)}) 弱跌得更多的占{(w>s).mean()*100:.0f}% | 平常日同一时刻: 弱{bw:+.3f} 强{bs:+.3f}')
    line('一分开就空',z,'分开','i')
    if 'j' not in z: return
    y=z[z.j.notna()]; line('等强的冲高掉头再空',y,'掉头','j')
    y2=y[y.掉头时弱还在下==True]; line('  其中掉头时弱的还在前低下面(Lin的前提)',y2,'掉头','j')
    for lab,q in [('    大势跌(QQQ前一天收在日线EMA20下)',y2[y2.跌势]),('    大势不跌',y2[~y2.跌势]),('    弱=SOXL',y2[y2.弱=='SOXL']),('    弱=TQQQ',y2[y2.弱=='TQQQ'])]: line(lab,q,'掉头','j')

for nm,o,start,N,Ks,pd_ in [('A 永续5分钟 2026-07~12',load_A(),'2026-07-13',12,(6,12),78),('B 现货1小时 2015-2021',load_B(),None,6,(3,),7)]:
    r=prep(o,start); say(f'\n######## {nm}：{r["TQQQ"].d.nunique()} 个交易日 {r["TQQQ"].index[0]} ~ {r["TQQQ"].index[-1]}')
    for K in Ks:
        for wide,vol,lab in [(2.5,True,'原样'),(2.5,False,'去掉成交量'),(5,False,'箱子放宽到5个ATR、去掉成交量')]:
            df,b=gem(r,N,K,wide,vol); rep_g(df,b,f'{nm[0]} 拿{K}根 {lab}')
            if lab!='原样': df.to_csv(OUT+f'G_{nm[0]}_K{K}_宽{wide}.csv',index=False)
    z,al=lin(r,pd_); z.to_csv(OUT+f'L_{nm[0]}.csv',index=False); rep_l(z,al,nm)
open(OUT+'结果.txt','w').write('\n'.join(log))

# ---- 补：对照「大势在跌的平常日，同一时刻」和两只波动差多少 ----
r=prep(load_B()); z,al=lin(r,7); dn=r['QQQ'].groupby('d').dn.first()
y=z[z.j.notna()&(z.掉头时弱还在下==True)]
say('\n[补] 现货 2015–2021，按各自日 ATR，做空到当天收盘')
for lab,f in (('大势跌',True),('大势不跌',False)):
    q=y[y.跌势==f]; a=al[al.d.map(dn)==f]; bm=a.groupby('i')[['TQQQ','SOXL']].mean()
    up=a.copy(); up['t']=(up.TQQQ>0)|(up.SOXL>0)
    w=np.mean([bm.at[int(i),k] for i,k in zip(q.j,q.弱)]); s=np.mean([bm.at[int(i),'SOXL' if k=='TQQQ' else 'TQQQ'] for i,k in zip(q.j,q.弱)])
    # 两只都已经在前一天低点下面的日子，同一时刻
    both=[]
    for d,g1 in r['TQQQ'].groupby('d'):
        g2=r['SOXL'][r['SOXL'].d==d]
        if bool(dn[d])!=f or len(g1)<6 or np.isnan(g1.atrD.iat[0]): continue
        for i in range(len(g1)-1):
            if g1.c.iat[i]<g1.pdl.iat[0] and g2.c.iat[i]<g2.pdl.iat[0]:
                both.append((d,(g1.c.iat[i]-g1.c.iat[-1])/g1.atrD.iat[0],(g2.c.iat[i]-g2.c.iat[-1])/g2.atrD.iat[0])); break
    b=pd.DataFrame(both,columns=['d','T','S'])
    say(f'  {lab}：等掉头再空 {len(q)} 天 弱{q.掉头_弱.mean():+.3f} 强{q.掉头_强.mean():+.3f}；同样大势的全部日子同一时刻 弱{w:+.3f} 强{s:+.3f}（{a.d.nunique()} 天）；两只都收破前低那一刻就空 {len(b)} 天 TQQQ{b["T"].mean():+.3f}({ci(b["T"],b.d)}) SOXL{b.S.mean():+.3f}({ci(b.S,b.d)})')
for nm,rr in (('现货2015–2021',r),('永续2026-07~12',prep(load_A(),'2026-07-13'))):
    m={s:(rr[s].atrD/rr[s].pdc).groupby(rr[s].d).first().median()*100 for s in ('TQQQ','SOXL')}
    say(f'  {nm} 日 ATR 占价格（中位）：TQQQ {m["TQQQ"]:.1f}%，SOXL {m["SOXL"]:.1f}%，SOXL 是 {m["SOXL"]/m["TQQQ"]:.2f} 倍')
open(OUT+'结果.txt','w').write('\n'.join(log))
