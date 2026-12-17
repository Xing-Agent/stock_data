# 1308：试《1306》待拍板第 2 条（Lin 12-17 同意）——空单平了一半、剩一半止损在成本价；刺穿重要支撑后急拉，三个信号出来就把剩下的清掉，还是等成本价止损？
# 没有真实成交，所以假设：刺穿的支撑 S 就是第一目标，成本价 = S + k 个日 ATR（k = 0.5 / 1 / 1.5）。只算信号出来时价格还在成本价下面 0.1 个日 ATR 以上的。
# 比的是剩下那一半：「下一根开盘就清」对「成本价止损（跳空按开盘价）/ 再跌 1.5 个日 ATR 止盈 / 到时平」。正数 = 早清掉更好。除以日 ATR。
import importlib.util, numpy as np, pandas as pd, sys
sp=importlib.util.spec_from_file_location('m','/home/claude/stock_data/手册/1307-脚本.py'); m=importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
OUT=m.R+'手册/1308-输出/'; log=[]
def say(*a): s=' '.join(map(str,a)); print(s); log.append(s)
def rsi(c,n=14):
    d=c.diff(); u=d.clip(lower=0).ewm(alpha=1/n,adjust=False).mean(); v=(-d.clip(upper=0)).ewm(alpha=1/n,adjust=False).mean(); return 100-100/(1+u/v)
def prep(h):
    h=h.copy(); h['atr']=m.atr(h); h['ma']=h.C.rolling(20).mean(); sd=h.C.rolling(20).std(ddof=0); h['lb']=h.ma-2*sd; h['rsi']=rsi(h.C); h['vm']=h.V.rolling(20).mean(); return h
def step(p,kind): return (1 if p<20 else 5 if p<=100 else 10) if kind=='G' else (.5 if p<20 else 1 if p<60 else 2 if p<120 else 5)
def sig(h,kind,tf):
    """逐根返回：S（被刺穿的支撑，0=没有）、s2、s3"""
    O,H,L,C,V=(h[x].values for x in 'OHLCV'); ma,lb,rs,vm,a=(h[x].values for x in('ma','lb','rsi','vm','atr')); f=h.adj_factor.values; n=len(h)
    if kind=='G': look,back,rmax,vk=((160,4,25,1.8) if tf=='15m' else (140,3,28,1.5)); bk=.995 if tf=='15m' else 1.0
    else: look,back,rmax,vk,bk=((160,12,32,1.3,1.0) if tf=='15m' else (35,6,35,1.2,1.0))
    S=np.zeros(n);s2=np.zeros(n,bool);s3=np.zeros(n,bool)
    for i in range(look+back,n):
        s=L[i-look:i-back+1].min(); w=range(i-back+1,i+1)
        if C[i]>s and any(L[x]<s and (rs[x]<=rmax or L[x]<=lb[x]*bk) for x in w): S[i]=s
        if kind=='G':
            s2[i]=C[i]>O[i] and C[i-1]<O[i-1] and C[i-2]<O[i-2] and C[i]>=max(O[i-1],O[i-2]) and O[i]<=min(C[i-1],C[i-2])*1.001 and C[i]>ma[i] and (C[i-1]<=ma[i-1] if tf=='15m' else C[i]-O[i]>=1.2*a[i])
        else:
            dn=[x for x in range(i-1,max(i-8,0),-1) if C[x]<O[x]][:2]
            s2[i]=C[i]>O[i] and len(dn)==2 and C[i]>=max(O[x] for x in dn) and C[i]>ma[i] and C[i-1]<=ma[i-1]
        p=C[i]*f[i]; g=step(p,kind); prev=min(O[i],C[i-1])*f[i]; s3[i]=np.floor(p/g)>np.floor(prev/g) and V[i]>=vk*vm[i]
    return S,s2,s3
def hold(h,i,S,E,u,N):
    O,H,L,C=(h[x].values for x in 'OHLC'); T=S-1.5*u
    for x in range(i+1,i+1+N):
        if O[x]>=E: return O[x],'止损'
        if H[x]>=E: return E,'止损'
        if L[x]<=T: return min(T,O[x]),'目标'
    return C[i+N],'到时'
def run(h,S,flag,N,reg):
    O,C=h.O.values,h.C.values; u=h.datr.values; rg=h[reg].values; R=[];last=-99
    for i in np.flatnonzero(flag&(S>0)&rg):
        if i+N>=len(h) or not u[i]>0 or i-last<6: continue
        last=i; e=O[i+1]
        for k in(.5,1.,1.5):
            E=S[i]+k*u[i]
            if E-e<.1*u[i]: continue
            # 刺穿支撑以后、到信号为止，成本价已经碰过的不算（那时已经被止损了）
            q=next(x for x in range(i,max(i-15,0),-1) if h.L.values[x]<S[i])
            if h.H.values[q+1:i+1].max(initial=0)>=E: continue
            x,w=hold(h,i,S[i],E,u[i],N); R.append(dict(d=h.d.iloc[i],k=k,diff=(x-e)/u[i],w=w,gap=(E-e)/u[i],bounce=(e-S[i])/u[i]))
    return pd.DataFrame(R)
def rep(lab,x):
    for k in(.5,1.,1.5):
        z=x[x.k==k] if len(x) else x
        if len(z)<5: say(f'   {lab} 成本在支撑上 {k}ATR: 只有 {len(z)} 次'); continue
        fr=lambda w:(z.w==w).mean()*100
        say(f'   {lab} 成本在支撑上 {k}ATR: {len(z)}次 早清掉比死拿 {z["diff"].mean():+.3f}ATR({m.ci(z["diff"],z.d)}) 早清更好占{(z["diff"]>0).mean()*100:.0f}% | 死拿: 碰成本{fr("止损"):.0f}% 到再跌目标{fr("目标"):.0f}% 到时平{fr("到时"):.0f}% | 信号时离成本{z.gap.mean():.2f}')
def go(title,HS,kinds,tf,N,regs):
    say(f'\n######## {title}，死拿最多 {N} 根')
    for kind in kinds:
        sg=[(h,)+sig(h,kind,tf) for h in HS]
        for reg,rn in regs:
            say(f'\n== [{kind}] {rn}')
            for lab,fn in(('三个全中',lambda S,a,b:(a&(b|np.r_[False,b[:-1]]))|(b&np.r_[False,a[:-1]])),('只要1+2',lambda S,a,b:a),('只要1+3',lambda S,a,b:b),('对照：只有1（拉回支撑上面，没有2、3）',lambda S,a,b:~a&~b)):
                X=[run(h,S,fn(S,a,b),N,reg) for h,S,a,b in sg]; X=[x for x in X if len(x)]
                rep(lab,pd.concat(X,ignore_index=True) if X else pd.DataFrame(columns=['k']))
if __name__=='__main__':
    H={}
    for s in('TQQQ','SOXL','QQQ','SMH'):
        h=prep(m.ctx(m.getH(s),m.daily(s))); h['dn']=h.dn50; h['up']=~h.dn50&h.datr.notna(); h['all']=h.datr.notna(); H[s]=h
    RG=(('dn','日线在 50 日线下'),('up','日线在 50 日线上（逆势空）'))
    go('现货 1 小时 TQQQ+SOXL 2010–2021',[H['TQQQ'],H['SOXL']],('G','L'),'1h',35,RG)
    go('参照 QQQ+SMH 2010–2021',[H['QQQ'],H['SMH']],('L',),'1h',35,RG)
    say('\n—— 分段（TQQQ+SOXL，[L]，日线在 50 日线下，只要1+2）')
    for a,b in((2010,2015),(2016,2021)):
        X=[]
        for s in('TQQQ','SOXL'):
            S,s2,s3=sig(H[s],'L','1h'); x=run(H[s],S,s2,35,'dn'); X.append(x)
        x=pd.concat(X); rep(f'{a}–{b}',x[(x.d.dt.year>=a)&(x.d.dt.year<=b)])
    PS=[]
    for s in('TQQQ','SOXL'):
        h=m.perp(s,'15m'); D=h.groupby('d').agg(O=('O','first'),H=('H','max'),L=('L','min'),C=('C','last')).reset_index(); h=prep(m.ctx(h,D)); h['dn']=h.dn20; h['all']=h.datr.notna(); PS.append(h)
    go('永续 15 分钟 TQQQ+SOXL（2026-06 到 12-11，全天）',PS,('G','L'),'15m',192,(('dn','日线在 20 日线下'),('all','不分大势')))
    open(OUT+'结果.txt','w').write('\n'.join(log))
