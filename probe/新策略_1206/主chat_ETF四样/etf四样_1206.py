# -*- coding: utf-8 -*-
"""795 主 chat：四样 ETF 轻活。规则照《824》。只读到 2021-12-31。引擎外脚本。
下单那一刻知道什么：所有信号都只用到信号日 t 收盘为止的数据（利差用到 t-1），t+1 开盘成交；
月末月初是按日历的收盘单（过滤条件用前一天收盘）。"""
import pandas as pd, numpy as np, json, gzip, os, sys
R='/home/claude/stock_data/'; END='2021-12-31'; SLIP=0.0005
rng=np.random.default_rng(1206)
def load(t):
    for d in ['market_ext_1105/ETF和币_1120/日线/','market_ext_1105/指数ETF长历史_1120/']:
        p=R+d+f'{t}_日线.csv'
        if os.path.exists(p):
            df=pd.read_csv(p,parse_dates=['date']).set_index('date').sort_index()
            df=df[df.index<=END]
            k=df['adjusted_close']/df['close']
            df['O']=df['open']*k; df['H']=df['high']*k; df['L']=df['low']*k; df['C']=df['adjusted_close']; df['V']=df['volume_adj']
            return df[['O','H','L','C','V']]
    raise SystemExit('缺 '+t)
def tbill():
    j=json.load(gzip.open(R+'market_macro_1105/DTB3/daily.json.gz'))
    d=pd.DataFrame(j['data'])
    s=pd.Series(pd.to_numeric(d['close'],errors='coerce').values,index=pd.to_datetime(d['date'])).dropna()
    return s[s.index<=END]/100/252
PER={'2005–2014':('2005-01-01','2014-12-31'),'2015–2021':('2015-01-01','2021-12-31')}
def stats(eq):
    eq=eq.dropna(); yrs=(eq.index[-1]-eq.index[0]).days/365.25
    cagr=(eq.iloc[-1]/eq.iloc[0])**(1/yrs)-1; dd=(eq/eq.cummax()-1).min()
    y=eq.resample('YE').last().pct_change().dropna()
    y0=eq.resample('YE').last().iloc[0]/eq.iloc[0]-1
    worst=min([y0]+list(y.values))
    return dict(年化=round(cagr*100,1),最深亏=round(dd*100,1),最差一年=round(worst*100,1))
def tstats(r):
    r=np.array(r)
    if len(r)==0: return dict(笔数=0)
    w=r[r>0].sum(); l=-r[r<=0].sum()
    return dict(笔数=len(r),胜率=round((r>0).mean()*100,1),利润因子=round(w/l,2) if l>0 else None,每笔平均=round(r.mean()*100,2))
OUT={}
TB=tbill()
SPY=load('SPY'); CAL=SPY.index
tb=TB.reindex(CAL).ffill().fillna(0)

# ---------- A 行业轮动 ----------
SEC=['XLK','XLF','XLV','XLE','XLI','XLY','XLP','XLU','XLB','XLRE','XLC']
S={t:load(t) for t in SEC}
C=pd.DataFrame({t:S[t]['C'] for t in SEC}).reindex(CAL); O=pd.DataFrame({t:S[t]['O'] for t in SEC}).reindex(CAL)
def rot(topn=3,step=21,use_filter=True,randpick=False,start='2004-06-01'):
    r63=C/C.shift(63)-1; r126=C/C.shift(126)-1; ma=C.rolling(200).mean()
    days=CAL[CAL>=start]; eq=1.0; hold={}; out=[]; nreb=0; per=[]
    w={}; last=None
    ret_oc=C/O-1; ret_co=O/C.shift(1)-1  # 当日开到收；昨收到今开
    i0=CAL.get_loc(days[0]); cnt=0
    pend=None; eqs=[]
    for i in range(i0,len(CAL)):
        d=CAL[i]
        # 隔夜段（昨收->今开）用旧持仓
        g=sum(wt*(ret_co[t].iloc[i] if pd.notna(ret_co[t].iloc[i]) else 0) for t,wt in w.items())
        cashw=1-sum(w.values()); eq*=1+g
        if pend is not None:
            turn=sum(abs(pend.get(t,0)-w.get(t,0)) for t in set(pend)|set(w)); eq*=1-turn*SLIP; w=pend; pend=None; nreb+=1
            per.append(eq)
        g=sum(wt*(ret_oc[t].iloc[i] if pd.notna(ret_oc[t].iloc[i]) else 0) for t,wt in w.items())
        cashw=1-sum(w.values()); eq*=1+g+cashw*tb.iloc[i]
        eqs.append(eq)
        if cnt%step==0:
            ok=[t for t in SEC if pd.notna(r126[t].iloc[i]) and pd.notna(ma[t].iloc[i])]
            if len(ok)>=topn:
                if randpick: pick=list(rng.choice(ok,topn,replace=False))
                else:
                    rk=(r63.iloc[i][ok].rank(ascending=False)+r126.iloc[i][ok].rank(ascending=False))/2
                    pick=list(rk.sort_values().index[:topn])
                pend={t:1/topn for t in pick if (not use_filter) or C[t].iloc[i]>ma[t].iloc[i]}
        cnt+=1
    return pd.Series(eqs,index=CAL[i0:]),per
A={}
for name,(a,b) in PER.items():
    A[name]={}
    for topn in (2,3,4):
        for step in (21,):
            eq,per=rot(topn,step); e=eq[a:b]; st=stats(e)
            pr=pd.Series(per).pct_change().dropna()
            A[name][f'前{topn}名']=st
    for step in (15,21,30):
        eq,_=rot(3,step); A[name][f'前3名·每{step}天调']=stats(eq[a:b])
    eq,_=rot(3,21,use_filter=False); A[name]['前3名·不加200日线']=stats(eq[a:b])
    base=stats(rot(3,21)[0][a:b])['年化']
    rs=[stats(rot(3,21,randpick=True)[0][a:b])['年化'] for _ in range(200)]
    A[name]['随机挑3个行业(同样加200日线)·200次']=dict(年化中位=round(float(np.median(rs)),1),默认排在分位=round(float((np.array(rs)<base).mean()*100),1))
OUT['A 行业ETF轮动']=A

# ---------- B 月末月初 ----------
def tom(t,buy_k=2,sell_k=3,filt=True,rand=False):
    df=load(t); c=df['C']; ma=c.rolling(200).mean(); idx=df.index
    ym=pd.Series(idx.to_period('M'),index=idx); res=[]; pos=pd.Series(0.0,index=idx)
    months=ym.unique()
    for m in range(len(months)-1):
        dm=idx[ym==months[m]]; dn=idx[ym==months[m+1]]
        if len(dm)<buy_k+2 or len(dn)<sell_k: continue
        if rand:
            allp=idx[(ym==months[m])|(ym==months[m+1])]; L=buy_k+sell_k-1
            s=rng.integers(1,len(allp)-L); bi=idx.get_loc(allp[s]); si=bi+L
        else:
            bi=idx.get_loc(dm[-buy_k]); si=idx.get_loc(dn[sell_k-1])
        if filt and not (c.iloc[bi-1]>ma.iloc[bi-1]): continue
        r=c.iloc[si]/c.iloc[bi]*(1-SLIP)**2-1; res.append((idx[bi],r)); pos.iloc[bi+1:si+1]=1
    ret=c.pct_change().fillna(0); tbx=TB.reindex(idx).ffill().fillna(0)
    eq=(1+pos*ret+(1-pos)*tbx).cumprod()
    return res,eq,pos
B={}
for name,(a,b) in PER.items():
    B[name]={}
    for t in ('SPY','QQQ'):
        for bk,sk in ((2,3),(1,3),(3,3),(2,2),(2,4)):
            res,eq,pos=tom(t,bk,sk); rr=[r for d,r in res if a<=str(d.date())<=b]
            d=tstats(rr); d.update(stats(eq[a:b])); d['在场天数占比']=round(float(pos[a:b].mean()*100),1)
            B[name][f'{t}·倒数第{bk}天买·第{sk}天卖']=d
        res,eq,pos=tom(t,2,3,filt=False); rr=[r for d,r in res if a<=str(d.date())<=b]
        d=tstats(rr); d.update(stats(eq[a:b])); B[name][f'{t}·默认·不加200日线']=d
        base=np.mean([r for d,r in tom(t)[0] if a<=str(d.date())<=b])
        sims=[]
        for _ in range(500):
            x=[r for d,r in tom(t,rand=True)[0] if a<=str(d.date())<=b]; sims.append(np.mean(x))
        B[name][f'{t}·同样长度随机挑日子·500次']=dict(每笔平均中位=round(float(np.median(sims))*100,2),默认排在分位=round(float((np.array(sims)<base).mean()*100),1))
OUT['B 月末月初']=B

# ---------- C ETF 配对（只做多超跌腿） ----------
def pair(a_,b_,z0=-2.0,maxd=15,win=20):
    A_=load(a_); B_=load(b_); idx=A_.index.intersection(B_.index); A_=A_.loc[idx]; B_=B_.loc[idx]
    ratio=A_['C']/B_['C']; z=(ratio-ratio.rolling(win).mean())/ratio.rolling(win).std()
    tr=[]; i=win+1; n=len(idx); pos=pd.Series(0.0,index=idx)
    while i<n-1:
        if z.iloc[i]<z0:
            e=i+1; j=e
            while j<n-1 and (j-e)<maxd and not (z.iloc[j]>=0): j+=1
            x=min(j+1,n-1)  # 次日开盘走
            r=A_['O'].iloc[x]/A_['O'].iloc[e]*(1-SLIP)**2-1; tr.append((idx[e],r,x-e)); pos.iloc[e:x]=1; i=x
        else: i+=1
    return tr,A_,pos
def randtr(A_,tr,a,b,n=1000):
    idx=A_.index; lo=idx.searchsorted(pd.Timestamp(a)); hi=idx.searchsorted(pd.Timestamp(b))-1
    hs=[h for d,r,h in tr if a<=str(d.date())<=b]
    if not hs: return None
    o=A_['O'].values; sims=[]
    for _ in range(n):
        rr=[]
        for h in hs:
            s=rng.integers(lo,max(lo+1,hi-h)); rr.append(o[min(s+max(h,1),len(o)-1)]/o[s]*(1-SLIP)**2-1)
        sims.append(np.mean(rr))
    return np.array(sims)
Cc={}
for name,(a,b) in PER.items():
    Cc[name]={}
    for pa,pb in (('IWM','SPY'),('SPY','IWM'),('SMH','QQQ'),('QQQ','SMH')):
        for z0 in (-1.5,-2.0,-2.5):
            tr,A_,pos=pair(pa,pb,z0); rr=[r for d,r,h in tr if a<=str(d.date())<=b]
            d=tstats(rr)
            if rr:
                d['平均拿几天']=round(float(np.mean([h for dd,r,h in tr if a<=str(dd.date())<=b])),1)
                d['最差一笔']=round(min(rr)*100,1)
                tbx=TB.reindex(A_.index).ffill().fillna(0); ret=A_['O'].shift(-1)/A_['O']-1
                eq=(1+(pos*ret).fillna(0)+(1-pos)*tbx).cumprod(); d.update(stats(eq[a:b]))
                if z0==-2.0:
                    s=randtr(A_,tr,a,b); d['和同样长度随机买比·分位']=round(float((s<np.mean(rr)).mean()*100),1)
            Cc[name][f'{pa}相对{pb}跌过头·Z<{z0}']=d
OUT['C ETF配对只做多超跌腿']=Cc

# ---------- D 1倍反向ETF ----------
def baa():
    s=pd.read_csv(R+'market_macro_1105/领先信号_1128/信用利差/BAA10Y_FRED.csv',parse_dates=['date']).set_index('date')['value_pct']
    s=pd.to_numeric(s,errors='coerce').dropna(); return s[s.index<=END]
BA=baa()
def inv(idx_t,inv_t,sp=0.8,maxd=20,use_spread=True,ema_n=20):
    X=load(idx_t); I=load(inv_t); idx=X.index.intersection(I.index); X=X.loc[idx]; I=I.loc[idx]
    c=X['C']; ma=c.rolling(200).mean(); ema=c.ewm(span=ema_n,adjust=False).mean(); v50=X['V'].rolling(50).mean()
    b=BA.reindex(idx).ffill().shift(1); wide=(b-b.rolling(252).min())>=sp
    tr=[]; i=260; n=len(idx)
    while i<n-1:
        ok=c.iloc[i]<ma.iloc[i] and ma.iloc[i]<=ma.iloc[i-10] and (wide.iloc[i] if use_spread else True)
        if ok:
            w=X['L'].iloc[i-8:i+1]; k=int(np.argmin(w.values)); up=8-k  # 最近 8 天的低点在几天前
            reb=3<=up<=8
            vol=X['V'].iloc[i-up+1:i+1].mean()<v50.iloc[i] if up>0 else False
            touch=X['H'].iloc[i]>=ema.iloc[i]*0.99 and ema.iloc[i]<ema.iloc[i-5]
            red=X['C'].iloc[i]<X['O'].iloc[i]
            if reb and vol and touch and red:
                e=i+1; j=e
                while j<n-1:
                    if (j-e+1)>=maxd: break
                    if c.iloc[j]>ma.iloc[j]*1.015: break
                    if c.iloc[j]>ema.iloc[j] and c.iloc[j-1]>ema.iloc[j-1]: break
                    j+=1
                x=min(j+1,n-1)
                r=I['O'].iloc[x]/I['O'].iloc[e]*(1-SLIP)**2-1
                ri=-(X['O'].iloc[x]/X['O'].iloc[e]-1)
                tr.append((idx[e],r,x-e,ri)); i=x; continue
        i+=1
    return tr
D={}
for name,(a,b) in PER.items():
    D[name]={}
    for it,vt in (('SPY','SH'),('QQQ','PSQ')):
        for sp in (0.6,0.8,1.0):
            tr=inv(it,vt,sp); rr=[r for d,r,h,ri in tr if a<=str(d.date())<=b]
            d=tstats(rr)
            if rr:
                d['平均拿几天']=round(float(np.mean([h for dd,r,h,ri in tr if a<=str(dd.date())<=b])),1); d['最差一笔']=round(min(rr)*100,1)
                d['合计(按25%仓位折到账户)']=round((np.prod([1+0.25*x for x in rr])-1)*100,1)
                d['各年笔数']=pd.Series([dd.year for dd,r,h,ri in tr if a<=str(dd.date())<=b]).value_counts().sort_index().to_dict()
                d['同期指数跌幅取负的每笔平均']=round(float(np.mean([ri for dd,r,h,ri in tr if a<=str(dd.date())<=b]))*100,2)
            D[name][f'{vt}·利差高出{sp}']=d
        for md in (15,25):
            tr=inv(it,vt,0.8,md); rr=[r for d,r,h,ri in tr if a<=str(d.date())<=b]; D[name][f'{vt}·利差0.8·最长{md}天']=tstats(rr)
        tr=inv(it,vt,use_spread=False); rr=[r for d,r,h,ri in tr if a<=str(d.date())<=b]
        d=tstats(rr)
        if rr:
            d['合计(按25%仓位折到账户)']=round((np.prod([1+0.25*x for x in rr])-1)*100,1); d['各年笔数']=pd.Series([dd.year for dd,r,h,ri in tr if a<=str(dd.date())<=b]).value_counts().sort_index().to_dict()
        D[name][f'{vt}·不看利差']=d
OUT['D 1倍反向ETF']=D
# 反向ETF损耗：SH 持有 N 天 对比 指数同期涨跌取负
X=load('SPY'); I=load('SH'); idx=X.index.intersection(I.index)
loss={}
for N in (20,40,60,120,250):
    a_=I['C'].loc[idx].pct_change(N); b_=-(X['C'].loc[idx].pct_change(N))
    d=(a_-b_).dropna(); loss[f'拿{N}天'] = dict(中位差=round(float(d.median()*100),2),最差一成=round(float(d.quantile(0.1)*100),2))
OUT['D2 SH比「指数涨跌取负」少多少（2006-06~2021）']=loss
json.dump(OUT,open('/home/claude/stock_data/probe/新策略_1206/主chat_ETF四样/out_795.json','w'),ensure_ascii=False,indent=1,default=str)
def show(o,ind=0):
    for k,v in o.items():
        if isinstance(v,dict) and any(isinstance(x,dict) for x in v.values()): print(' '*ind+str(k)); show(v,ind+2)
        else: print(' '*ind+f'{k}: {v}')
show(OUT)
