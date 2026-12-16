# 1305：试《1303》待拍板第 1 条（Lin 12-16 同意）——「大势在跌、当天已破前一天低点，等反抽掉头再空」。
# 先问 Gemini（新开对话，没告诉它我们的结果）。三样：G = Gemini 的定义；L = 我们的定义；P = 《1304》那一格原样搬到没看过的年份和别的配对。
# 数据：现货 1 小时 2005–2021（拆股复权、常规时段、去掉半天的日子）。两段分开看：2005–2014（上次没看过）/ 2015–2021。
# 几只同一天一起触发，先按天平均再算（一天只算一次）。单进程。
import numpy as np, pandas as pd, os, itertools
R='/home/claude/stock_data/'; E=R+'market_ext_1105/ETF和币_1120/'; OUT=R+'手册/1305-输出/'; log=[]
def say(*a):
    s=' '.join(map(str,a)); print(s); log.append(s)
ALL=['QQQ','SPY','SMH','IWM','TQQQ','SOXL']; ONE=ALL[:4]; LEV=ALL[4:]
H=pd.concat([pd.read_parquet(E+('小时线_2004_2014/' if y<2015 else '小时线_2015起/')+f'{y}.parquet') for y in range(2004,2022)])
H=H[H.symbol.isin(ALL)&(H.session=='regular')]; H['et']=H.time_utc.dt.tz_convert('America/New_York'); H['d']=H.et.dt.date
DAY={}; INT={}
for s,g in H.groupby('symbol'):
    g=g.sort_values('et').rename(columns=dict(open_adj='O',high_adj='H',low_adj='L',close_adj='C',volume_adj='V'))
    D=g.groupby('d').agg(h=('H','max'),l=('L','min'),c=('C','last'),n=('C','size')); pc=D.c.shift(1)
    tr=np.maximum(D.h-D.l,np.maximum((D.h-pc).abs(),(D.l-pc).abs())); sma=D.c.rolling(20).mean(); ema=D.c.ewm(span=20,adjust=False).mean()
    D=D.assign(atr=tr.rolling(14).mean().shift(1),pdl=D.l.shift(1),pc=pc,smaD=((D.c<sma)&(sma<sma.shift(5))).shift(1,fill_value=False),smaU=((D.c>sma)&(sma>sma.shift(5))).shift(1,fill_value=False),emaD=(D.c<ema).shift(1,fill_value=False))
    DAY[s]=D; INT[s]={d:x[['O','H','L','C','V']].values for d,x in g.groupby('d') if len(x)==7}

def out(a,i,atr,stop):
    """第 i 根收盘空。返回（不设止损到收盘，日ATR；带止损，日ATR；带止损，R）"""
    e=a[i,3]; raw=(e-a[-1,3])/atr; risk=stop-e
    if risk<=0: return raw,np.nan,np.nan
    hit=(a[i+1:,1]>=stop).any(); v=-risk if hit else e-a[-1,3]
    return raw,v/atr,v/risk
def G(a,pdl,atr,th):
    k=next((i for i in range(4) if a[i,2]<pdl),None)
    if k is None: return None,None
    lo=a[k,2]; hb=-1e9; A=out(a,k,atr,max(a[k,1],pdl)+.15*atr); ok=False
    for i in range(k+1,5):
        # 先判掉头：反抽必须在更早的 K 线里已经够大
        rng=a[i,1]-a[i,2]; up=a[i,1]-max(a[i,0],a[i,3])
        if ok and hb-lo<=1.2*atr and (a[i,3]<a[i-1,2] or (a[i,3]<a[i,0] and up>.5*rng)): return A,(i,)+out(a,i,atr,max(hb,a[i,1])+.15*atr)
        if a[i,2]<lo and not ok: lo=a[i,2]; hb=-1e9
        else: hb=max(hb,a[i,1])
        if hb-lo>=th*atr: ok=True
    return A,None
def Lx(a,pdl,atr,th,below=True):
    k=next((i for i in range(5) if a[i,3]<pdl),None)
    if k is None: return None,None
    A=out(a,k,atr,max(a[k,1],pdl)+.15*atr); lo=a[k,3]; top=lo
    for i in range(k+1,6):
        if a[i,3]<lo and top-lo<th*atr: lo=a[i,3]; top=lo; continue
        top=max(top,a[i,1])
        if top-lo>=th*atr and top-a[i,3]>=.10*atr and a[i,3]<a[i,0]:
            if below and a[i,3]>=pdl: return A,None
            return A,(i,)+out(a,i,atr,top+.15*atr)
    return A,None
def ci(v,d,n=2000):
    v=np.asarray(v,float); m=pd.to_datetime(pd.Series(list(d))).dt.to_period('M').astype(str).values
    g=[v[m==k] for k in np.unique(m)]
    if len(g)<8: return '太少'
    S=np.array([x.sum() for x in g]); N=np.array([len(x) for x in g]); p=np.random.default_rng(1).integers(0,len(g),(n,len(g)))
    q=np.percentile(S[p].sum(1)/N[p].sum(1),[2.5,97.5]); return f'{q[0]:+.2f}~{q[1]:+.2f}'
SEG=[('2005–2014',2005,2014),('2015–2021',2015,2021)]
def run(fn,th,syms,reg):
    sig=[];brk=[];base=[]
    for s in syms:
        D=DAY[s]
        for d,a in INT[s].items():
            r=D.loc[d]
            if d.year<2005 or not r.atr>0 or not r[reg]: continue
            for i in range(1,6): base.append((d,s,i,(a[i,3]-a[-1,3])/r.atr))
            A,B=fn(a,r.pdl,r.atr,th)
            if A: brk.append((d,s)+A)
            if B: sig.append((d,s)+B+(r.atr/r.pc,))
    return pd.DataFrame(sig,columns=['d','s','i','raw','st','R','ap']),pd.DataFrame(brk,columns=['d','s','raw','st','R']),pd.DataFrame(base,columns=['d','s','i','raw'])
def rep(lab,sig,brk,base):
    for nm,y0,y1 in SEG:
        f=lambda x:x[[y0<=d.year<=y1 for d in x.d]]
        a,b,c=f(sig),f(brk),f(base)
        if len(a)<8: say(f'  {lab} {nm}: 只有 {len(a)} 次'); continue
        g=a.groupby('d')[['raw','st','R']].mean(); h=b.groupby('d')[['raw','st','R']].mean(); bm=c.groupby(['s','i']).raw.mean()
        t=np.mean([bm[(s,i)] for s,i in zip(a.s,a.i)]); cost=(0.0004/a.ap).mean()
        say(f'  {lab} {nm}: {len(a)}次/{len(g)}天 到收盘跌 {(g.raw>0).mean()*100:.0f}% 平均{g.raw.mean():+.3f}ATR({ci(g.raw,g.index)}) 带止损{g.st.mean():+.3f}ATR {g.R.mean():+.2f}R({ci(g.R.fillna(0),g.index)}) 手续费约{cost:.3f}ATR | 一破就空 {len(h)}天 跌{(h.raw>0).mean()*100:.0f}% {h.raw.mean():+.3f}ATR({ci(h.raw,h.index)}) {h.R.mean():+.2f}R | 同大势同时刻随便空 {t:+.3f}ATR')
if __name__=='__main__':
    for gn,syms in (('四只一倍(QQQ SPY SMH IWM)',ONE),('杠杆两只',LEV)):
        say(f'\n######## {gn}')
        for tag,fn,ths,regs in (('G',G,(.25,.35,.45,.55),('smaD','smaU')),('L',Lx,(.10,.15,.25,.35),('emaD','smaD','smaU'))):
            for reg in regs:
                for th in (ths if reg==regs[0] else ((.35,) if tag=='G' else (.15,))):
                    x=run(fn,th,syms,reg); rep(f'[{tag} 大势={dict(smaD="20日线下且均线向下",smaU="20日线上且均线向上",emaD="EMA20下")[reg]} 反抽{th}]',*x)
                    if th in(.35,.15) and reg==regs[0]: x[0].to_csv(OUT+f'{tag}_{"一倍" if syms is ONE else "杠杆"}_{th}.csv',index=False)
    say('\n各只单看（主设定）')
    for s in ALL:
        rep(f'[G {s}]',*run(G,.35,[s],'smaD')); rep(f'[L {s}]',*run(Lx,.15,[s],'emaD'))
    # ---- P：《1304》那一格原样 ----
    say('\n######## P 《1304》那一格原样：一只先收破前低、另一只没破；强的冲高0.15、回落0.10掉头，弱的还在前低下；QQQ 前一天收在 EMA20 下；两只同时空到收盘')
    Q=DAY['QQQ']; rows=[]
    for a,b in list(itertools.combinations(ONE,2))+[('TQQQ','SOXL')]:
        for d in INT[a]:
            if d not in INT[b] or d.year<2005 or not Q.loc[d].emaD: continue
            X={s:INT[s][d] for s in (a,b)}; r={s:DAY[s].loc[d] for s in (a,b)}
            if not all(r[s].atr>0 for s in r): continue
            ev=None
            for i in range(5):
                p=X[a][i,3]<r[a].pdl; q=X[b][i,3]<r[b].pdl
                if p!=q: ev=(i,a if p else b); break
                if p and q: break
            if not ev: continue
            i,w=ev; s=b if w==a else a; A=r[s].atr; c0=top=X[s][i,3]; up=False
            for j in range(i+1,6):
                top=max(top,X[s][j,1]); up=up or top-c0>=.15*A
                if up and top-X[s][j,3]>=.10*A and X[s][j,3]<X[s][j,0]:
                    if X[w][j,3]<r[w].pdl: rows.append((d,f'{a}-{b}',w,(X[w][j,3]-X[w][-1,3])/r[w].atr,(X[s][j,3]-X[s][-1,3])/A))
                    break
    P=pd.DataFrame(rows,columns=['d','对','弱','空弱','空强']); P.to_csv(OUT+'P_配对.csv',index=False)
    for nm,y0,y1 in SEG:
        z=P[[y0<=d.year<=y1 for d in P.d]]
        for lab,x in [('TQQQ-SOXL',z[z.对=='TQQQ-SOXL']),('QQQ-SMH',z[z.对=='QQQ-SMH']),('一倍四只所有配对',z[z.对!='TQQQ-SOXL'])]:
            g=x.groupby('d')[['空弱','空强']].mean()
            if len(g)<5: say(f'  {lab} {nm}: 只有 {len(g)} 天'); continue
            say(f'  {lab} {nm}: {len(g)}天 空弱 跌{(g.空弱>0).mean()*100:.0f}% {g.空弱.mean():+.3f}ATR({ci(g.空弱,g.index)}) 空强 跌{(g.空强>0).mean()*100:.0f}% {g.空强.mean():+.3f}({ci(g.空强,g.index)}) 弱减强{(g.空弱-g.空强).mean():+.3f}({ci(g.空弱-g.空强,g.index)})')
    open(OUT+'结果.txt','w').write('\n'.join(log))
