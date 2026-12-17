# 1307：试《1306》待拍板第 1 条（Lin 12-17 同意）——「大周期在跌、宽箱体里，往上的假突破针越长，后面跌得越狠」。
# 两套定义：G = Gemini 的；L = 我们的（放宽，样本够用）。现货 TQQQ、SOXL，QQQ、SMH 当参照，2010–2021；永续 1 小时线（2026 年半年）另算。
# 信号用收完的 K 线，下一根开盘进。量「后面跌多少」都除以日 ATR。单进程。
import numpy as np, pandas as pd, sys
R='/home/claude/stock_data/'; E=R+'market_ext_1105/ETF和币_1120/'; OUT=R+'手册/1307-输出/'; log=[]
def say(*a):
    s=' '.join(map(str,a)); print(s); log.append(s)
def atr(d,n=14):
    pc=d.C.shift(1); return np.maximum(d.H-d.L,np.maximum((d.H-pc).abs(),(d.L-pc).abs())).rolling(n).mean()
def daily(s,y1=2021):
    d=pd.read_csv(E+f'日线/{s}_日线.csv',parse_dates=['date']); d=d[d.date.dt.year<=y1]
    return d.rename(columns=dict(open_adj='O',high_adj='H',low_adj='L',close_adj='C',volume_adj='V'))[['date','O','H','L','C','V']].reset_index(drop=True)
def hourly(s):
    H=pd.concat([pd.read_parquet(E+('小时线_2004_2014/' if y<2015 else '小时线_2015起/')+f'{y}.parquet') for y in range(2010,2022)])
    return H
_H=None
def getH(s):
    global _H
    if _H is None:
        _H=hourly(s); _H=_H[_H.symbol.isin(['TQQQ','SOXL','QQQ','SMH'])&(_H.session=='regular')]
    g=_H[_H.symbol==s].sort_values('time_utc').rename(columns=dict(open_adj='O',high_adj='H',low_adj='L',close_adj='C',volume_adj='V'))
    g['d']=pd.to_datetime(g.time_utc.dt.tz_convert('America/New_York').dt.date); return g[['d','O','H','L','C','V','adj_factor']].reset_index(drop=True)
def perp(s,tf='1h'):
    g=pd.read_csv(R+f'market_ext_1105/币安美股永续_1212/{s}/{tf}.csv.gz'); g=g.rename(columns=dict(open='O',high='H',low='L',close='C',volume='V'))
    g['d']=pd.to_datetime(g.open_time,unit='ms').dt.floor('D'); g['adj_factor']=1.0; return g[['d','O','H','L','C','V','adj_factor','open_time']]
def ctx(h,D):
    """把前一天的日线状态并到小时线（不偷看当天）"""
    D=D.copy(); D['datr']=atr(D); s50=D.C.rolling(50).mean(); e20=D.C.ewm(span=20,adjust=False).mean()
    D['dn50']=D.C<s50; D['dn20']=D.C<e20
    k=D[['datr','dn50','dn20']].shift(1); k['dn50']=k.dn50.eq(True); k['dn20']=k.dn20.eq(True); k['d']=D.date if 'date' in D else D.d
    return h.merge(k,on='d',how='left')
def events(h,kind,win,excl,wmin,tmin,pmin,pmax,back,wickrng,wickatr,vol,reg,unit):
    """返回每次假突破：信号根 j（收回确认），刺破高点 top，针长两种量法"""
    H,L,O,C,V=(h[x].values for x in 'HLOCV'); n=len(h); u=h[unit].values; a=h.atr.values; va=h.V.rolling(20).mean().values; rg=h[reg].values
    ev=[];last=-99
    for i in range(win+excl,n-2):
        if not rg[i] or not a[i]>0 or not u[i]>0 or i-last<excl: continue
        w=slice(i-excl-win,i-excl); bh=H[w].max(); bl=L[w].min()
        if kind=='G':
            if (bh-bl)/bl<wmin: continue
            def tch(m):
                k=np.flatnonzero(m); c=0;p=-99
                for x in k:
                    if x-p>=5: c+=1;p=x
                return c
            if tch(H[w]>=bh*.98)<2 or tch(L[w]<=bl*1.02)<2: continue
        else:
            if bh-bl<wmin*u[i]: continue
        if H[i-excl:i].max()>bh+pmin*a[i]: continue      # 只取第一次刺破
        if not(bh+pmin*a[i]<=H[i]<=bh+pmax*a[i]): continue
        j=next((k for k in range(i,min(i+back,n-1)) if C[k]<bh),None)
        if j is None: continue
        top=H[i:j+1].max(); p=i+int(np.argmax(H[i:j+1])); wk=H[p]-max(O[p],C[p])
        if wickrng and (wk/(H[p]-L[p]+1e-12)<wickrng or wk<wickatr*a[i]): continue
        if vol and V[i]<vol*va[i-1]: continue
        last=i; ev.append(dict(i=i,j=j,bh=bh,bl=bl,top=top,wick=wk/a[i],over=(top-bh)/u[i],pull=(top-C[j])/u[i],u=u[i],a=a[i]))
    return ev
def outcome(h,ev,N):
    H,L,O,C=(h[x].values for x in 'HLOC'); n=len(h); out=[]
    for e in ev:
        k=e['j']+1
        if k+N>n: continue
        en=O[k]; st=e['top']+.1*e['a']; seg=slice(k,k+N); r=st-en
        if r<=0: continue
        hi,lo=H[seg],L[seg]; t=e['bl']+.2*e['a']; m=(e['bh']+e['bl'])/2
        si=next((x for x in range(N) if hi[x]>=st),N); bi=next((x for x in range(N) if lo[x]<=t),N); mi=next((x for x in range(N) if lo[x]<=m),N)
        # 2R 目标、止损、到时平；同一根先算止损；跳空穿止损按开盘价
        res=None
        for x in range(N):
            if O[k+x]>=st and x: res=-(O[k+x]-en)/r;break
            if hi[x]>=st: res=-1.;break
            if lo[x]<=en-2*r: res=2.;break
        if res is None: res=(en-C[k+N-1])/r
        out.append({**e,'d':h.d.iloc[k],'risk':r/e['u'],'end':(en-C[k+N-1])/e['u'],'mfe':(en-lo.min())/e['u'],'mae':(hi.max()-en)/e['u'],'box':bi<si,'mid':mi<si,'stop':si<N,'R':res,'room':(en-e['bl'])/e['u']})
    return pd.DataFrame(out)
def base(h,reg,unit,N,win,excl,wmin,kind):
    """对照：同样大势、同样宽箱体里，随便一根收盘后空"""
    H,L,O,C=(h[x].values for x in 'HLOC'); u=h[unit].values; rg=h[reg].values; v=[]
    for i in range(win+excl,len(h)-N-1):
        if rg[i] and u[i]>0:
            bh=H[i-excl-win:i-excl].max(); bl=L[i-excl-win:i-excl].min()
            if ((bh-bl)/bl>=wmin if kind=='G' else bh-bl>=wmin*u[i]) and bl<C[i]<bh: v.append(((O[i+1]-C[i+N])/u[i],(O[i+1]-L[i+1:i+1+N].min())/u[i]))
    return np.array(v).reshape(-1,2)
def ci(v,d,n=2000):
    v=np.asarray(v,float); m=pd.to_datetime(pd.Series(list(d))).dt.to_period('M').astype(str).values; g=[v[m==k] for k in np.unique(m)]
    if len(g)<8: return '太少'
    S=np.array([x.sum() for x in g]);Nn=np.array([len(x) for x in g]);p=np.random.default_rng(1).integers(0,len(g),(n,len(g)));q=np.percentile(S[p].sum(1)/Nn[p].sum(1),[2.5,97.5]);return f'{q[0]:+.2f}~{q[1]:+.2f}'
def show(lab,x,B=None):
    if len(x)==0: say(f'  {lab}: 0 次'); return
    s=f'  {lab}: {len(x)}次/{x.d.nunique()}天 到期跌幅{x.end.mean():+.2f}({ci(x.end,x.d)}) 最多跌{x.mfe.mean():.2f} 最多涨{x.mae.mean():.2f} 跌/涨{x.mfe.mean()/x.mae.mean():.2f} 先到箱中{x.mid.mean()*100:.0f}% 先到箱底{x.box.mean()*100:.0f}% 打止损{x.stop.mean()*100:.0f}% 止损宽{x.risk.mean():.2f} 离箱底{x.room.mean():.2f} 每笔{x.R.mean():+.2f}R({ci(x.R,x.d)})'
    if B is not None and len(B): s+=f' | 随便空 到期{B[:,0].mean():+.2f} 最多跌{B[:,1].mean():.2f}'
    say(s)
def tiers(lab,x,B):
    show(lab+' 全部',x,B)
    if len(x)<24: return
    for key,nm in (('over','刺出箱顶多少'),('wick','上影线多长'),('pull','从针尖到收回收盘')):
        q=x[key].quantile([1/3,2/3]).values
        for t,mk in (('短',x[key]<=q[0]),('中',(x[key]>q[0])&(x[key]<=q[1])),('长',x[key]>q[1])): show(f'{lab} 按{nm}·{t}(均{x[key][mk].mean():.2f})',x[mk])
        rk=lambda a,b:pd.Series(a).rank().corr(pd.Series(b).rank())
        say(f'    排序相关（越正=针越长跌越多）：到期跌幅 {rk(x[key].values,x.end.values):+.2f}，最多跌 {rk(x[key].values,x.mfe.values):+.2f}，最多涨 {rk(x[key].values,x.mae.values):+.2f}，R {rk(x[key].values,x.R.values):+.2f}')
def prep(s,tf):
    D=daily(s)
    if tf=='1d':
        h=D.rename(columns={'date':'d'}); h['atr']=atr(h); h['datr']=h.atr; s50=h.C.rolling(50).mean(); s200=h.C.rolling(200).mean()
        h['regG']=(h.C<s200)&(s50<s200)&(s50<s50.shift(10)); h['regL']=h.C<s50; h['dn50']=h.regL
    else:
        h=ctx(getH(s),D); h['atr']=atr(h); e50=h.C.ewm(span=50,adjust=False).mean(); e200=h.C.ewm(span=200,adjust=False).mean()
        h['regG']=h.dn50&(e50<e200); h['regL']=h.dn50
    for c in('regG','regL'): h[c]=h[c].fillna(False).astype(bool)
    return h
if __name__=='__main__':
    GP={'1d':dict(win=40,excl=5,wmin=.15,tmin=2,pmin=.25,pmax=2.0,back=2,wickrng=.45,wickatr=.5,vol=1.3),'1h':dict(win=60,excl=5,wmin=.08,tmin=2,pmin=.30,pmax=2.5,back=3,wickrng=.5,wickatr=.6,vol=1.5)}
    LP={'1d':dict(win=20,excl=3,wmin=3.0,tmin=0,pmin=.02,pmax=9,back=2,wickrng=0,wickatr=0,vol=0),'1h':dict(win=35,excl=3,wmin=2.0,tmin=0,pmin=.05,pmax=99,back=3,wickrng=0,wickatr=0,vol=0)}
    for grp,syms in (('TQQQ+SOXL',['TQQQ','SOXL']),('参照 QQQ+SMH',['QQQ','SMH'])):
        for tf,Ns in (('1d',(5,10,20)),('1h',(15,30))):
            P={s:prep(s,tf) for s in syms}
            for nm,par,reg in (('G',GP[tf],'regG'),('L',LP[tf],'regL')):
                for N in Ns:
                    X=[];B=[]
                    for s in syms:
                        h=P[s]; q=dict(par)
                        if nm=='G' and grp[0]=='参': q['wmin']/=2.5
                        ev=events(h,nm,reg=reg,unit='datr',**q); o=outcome(h,ev,N)
                        if len(o): o['s']=s; X.append(o)
                        B.append(base(h,reg,'datr',N,q['win'],q['excl'],q['wmin'],nm))
                    x=pd.concat(X,ignore_index=True) if X else pd.DataFrame(); b=np.vstack(B)
                    say(f'\n#### {grp} {tf} [{nm}] 往后 {N} 根')
                    if nm=='L' and N in(10,30):
                        tiers('',x,b); x.to_csv(OUT+f'L_{syms[0]}_{tf}_{N}.csv',index=False)
                        for a0,a1 in((2010,2015),(2016,2021)):
                            z=x[(x.d.dt.year>=a0)&(x.d.dt.year<=a1)]; q=x.over.quantile([1/3,2/3]).values
                            for t,mk in(('短',z.over<=q[0]),('长',z.over>q[1])): show(f'{a0}–{a1} 刺出·{t}',z[mk])
                    else: show('全部',x,b)
                    if nm=='L' and len(x)>24 and N not in(10,30):
                        q=x.over.quantile([1/3,2/3]).values
                        for t,mk in(('短',x.over<=q[0]),('中',(x.over>q[0])&(x.over<=q[1])),('长',x.over>q[1])): show(f'刺出·{t}',x[mk])
                # 大势在涨时同样做
                if nm=='L':
                    X=[]
                    for s in syms:
                        h=P[s].copy(); h['up']=~h.regL & h.datr.notna(); o=outcome(h,events(h,nm,reg='up',unit='datr',**par),Ns[1]); X.append(o)
                    say('  —— 大势在涨时同样做'); tiers('涨',pd.concat(X,ignore_index=True),None)
    # 永续
    say('\n######## 永续 TQQQ+SOXL 1 小时线（2026-06 到 12-11，全天）[L]，看 48 根')
    X=[]
    for s in('TQQQ','SOXL'):
        h=perp(s); D=h.groupby('d').agg(O=('O','first'),H=('H','max'),L=('L','min'),C=('C','last')).reset_index()
        h=ctx(h,D); h['atr']=atr(h); h['r']=h.dn20.eq(True); q=dict(LP['1h']); q.update(win=96,excl=6,back=4)
        o=outcome(h,events(h,'L',reg='r',unit='datr',**q),48); o['s']=s; X.append(o)
    tiers('永续',pd.concat(X,ignore_index=True),None)
    open(OUT+'结果.txt','w').write('\n'.join(log))
