# 试《1322》待拍板：跌势里「反弹不过 0.382 做空」，下面有没有刚走出的双底 / 底背离，结果差多少
# 单进程 pandas。TQQQ、SOXL 2016-2021 常规时段 5 分钟线 → 合成 1 小时线（9:30 起每 60 分钟一根，最后一根 15:30-16:00）。
# 用法：python3 手册/1323-脚本.py '{"tag":"lin_us"}'（参数见最后）；BTC、ETH 加 "syms":["BTC","ETH"],"hold":120。
import pandas as pd, numpy as np, glob, sys, json
M='/home/claude/stock_data/market_ext_1105/盘中线_2016_2021_1209/'
def load(s):
    fs=sorted(glob.glob(M+'五分钟_*.parquet'))
    x=pd.concat([pd.read_parquet(f,filters=[('ticker','==',s)]) for f in fs])
    x=x[['date','time_et','open','high','low','close','volume']].rename(columns={'open':'o','high':'h','low':'l','close':'c','volume':'v','time_et':'t'})
    x=x.sort_values(['date','t']).reset_index(drop=True)
    for k in 'ohlc': x[k]=x[k].astype(float)
    d=x.groupby('date').agg(o=('o','first'),c=('c','last'))
    r=d.o/d.c.shift(1); jumps=r[(r>1.8)|(r<0.55)]
    for day,f in jumps.items():
        m=x.date<day
        for k in 'ohlc': x.loc[m,k]*=f
    mins=x.t.str[:2].astype(int)*60+x.t.str[3:5].astype(int)
    x['hb']=((mins-570)//60).clip(0,6)
    h=x.groupby(['date','hb']).agg(o=('o','first'),h=('h','max'),l=('l','min'),c=('c','last'),v=('v','sum')).reset_index()
    dd=x.groupby('date').agg(c=('c','last')).reset_index()
    return h,dd
CB='/home/claude/stock_data/market_ext_1105/币_15分钟线和资金费_1122/现货15分钟_Coinbase/'
def load_coin(s):
    import os
    fs=[CB+f'{s}_{y}.parquet' for y in range(2016,2027) if os.path.exists(CB+f'{s}_{y}.parquet')]
    x=pd.concat([pd.read_parquet(f) for f in fs]).sort_values('time_utc')
    x=x.drop_duplicates('time_utc').set_index('time_utc')
    h=x.resample('1h').agg({'open':'first','high':'max','low':'min','close':'last','volume':'sum'}).dropna().reset_index()
    h=h.rename(columns={'open':'o','high':'h','low':'l','close':'c','volume':'v'})
    h['date']=h.time_utc.dt.strftime('%Y-%m-%d'); h['hb']=h.time_utc.dt.hour
    dd=h.groupby('date').agg(c=('c','last')).reset_index()
    return h[['date','hb','o','h','l','c','v']],dd
def rsi(c,n=14):
    dl=c.diff(); up=dl.clip(lower=0); dn=(-dl).clip(lower=0)
    au=up.ewm(alpha=1/n,adjust=False).mean(); ad=dn.ewm(alpha=1/n,adjust=False).mean()
    return 100-100/(1+au/ad)
def prep(s):
    h,dd=load_coin(s) if s in ('BTC','ETH') else load(s)
    dd['sma50']=dd.c.rolling(50).mean(); dd['down']=(dd.c<dd.sma50)&(dd.sma50<dd.sma50.shift(20))
    # 大周期只用到前一天
    dd['down_prev']=dd.down.shift(1).fillna(False)
    h=h.merge(dd[['date','down_prev']],on='date',how='left')
    pc=h.c.shift(1); tr=pd.concat([h.h-h.l,(h.h-pc).abs(),(h.l-pc).abs()],axis=1).max(axis=1)
    h['atr']=tr.rolling(14).mean(); h['rsi']=rsi(h.c)
    return h.reset_index(drop=True)
def piv_lows(l,k=3):
    # 左右各 k 根都不比它低 → 摆动低点（右边要等 k 根才确认）
    a=l.values; n=len(a); out=[]
    for i in range(k,n-k):
        if a[i]==a[i-k:i+k+1].min(): out.append(i)
    return out
def events(h,P):
    H=h.h.values; L=h.l.values; C=h.c.values; A=h.atr.values; R=h.rsi.values; D=h.down_prev.values
    pl=piv_lows(h.l,P['k']); pls=set(pl)
    ev=[]; used=set(); n=len(h)
    for t in range(200,n-1):
        if P['need_down'] and not D[t]: continue
        a=A[t]
        if not a>0: continue
        # 最近的低点 L：t 前 win 根里最低
        w0=t-P['win']; seg=L[w0:t]; li=w0+int(np.argmin(seg)); lo=L[li]
        if t-li<3: continue
        hi_i=w0+int(np.argmax(H[w0:li+1])); hi=H[hi_i]
        rng=hi-lo
        if rng<P['min_rng_atr']*a or hi_i>=li: continue
        key=(hi_i,li)
        if key in used: continue
        b_i=li+1+int(np.argmax(H[li+1:t+1])); b=H[b_i]
        f382=lo+0.382*rng; f236=lo+0.236*rng
        if not (b>=f236 and b<f382): continue
        if t-b_i<1: continue
        if not (C[t]<=b-P['drop_atr']*a and C[t]>lo): continue
        # 触发：在 t 收盘做空
        used.add(key)
        entry=C[t]; stop=f382+0.1*a; tgt=lo
        res='timeout'; exit_p=C[min(t+P['hold'],n-1)]; bars=P['hold']
        for j in range(t+1,min(t+1+P['hold'],n)):
            hs=H[j]>=stop; lt=L[j]<=tgt
            if hs and lt: res='loss'; exit_p=stop; bars=j-t; break   # 同一根两边都碰：按先亏算（保守）
            if hs: res='loss'; exit_p=stop; bars=j-t; break
            if lt: res='win'; exit_p=tgt; bars=j-t; break
        rr=(entry-exit_p)/(stop-entry) if stop>entry else np.nan
        # 下面有没有双底：L 之前 [5, dbw] 根里有摆动低点 L0，|L0-L|<=tol*ATR，中间反弹 >= mid*ATR
        db=False; dv=False
        for p in pl:
            if p>=li-4 or p<li-P['dbw']: continue
            if abs(L[p]-lo)<=P['tol']*A[li] and H[p:li].max()-max(L[p],lo)>=P['mid']*A[li]:
                db=True
                if R[li]>R[p]+P['rsi_gap'] and lo<=L[p]+0.25*A[li]: dv=True
        # 单独看底背离（不论双底）：L 前 [5, dbw] 根里最低那个摆动低点
        prev=[p for p in pl if li-P['dbw']<=p<li-4]
        dv_any=False
        if prev:
            p=min(prev,key=lambda q:L[q])
            if lo<=L[p]+0.25*A[li] and R[li]>R[p]+P['rsi_gap']: dv_any=True
        ev.append(dict(t=t,date=h.date[t],hb=int(h.hb[t]),entry=entry,stop=stop,tgt=tgt,res=res,R=rr,bars=bars,db=db,dbdv=dv,dv=dv_any,rng_atr=rng/a))
    return pd.DataFrame(ev)
def summ(df,lab):
    if len(df)==0: return f'{lab}: 0 次'
    w=(df.res=='win').mean(); l=(df.res=='loss').mean(); to=(df.res=='timeout').mean()
    return f'{lab}: {len(df)} 次 | 到目标 {w:.0%} | 碰止损 {l:.0%} | 到时没分出 {to:.0%} | 平均每笔 {df.R.mean():+.2f} 倍风险'
if __name__=='__main__':
    P=dict(k=3,win=120,min_rng_atr=4,drop_atr=1.0,hold=35,dbw=60,tol=0.5,mid=1.0,rsi_gap=3,need_down=True)
    P.update(json.loads(sys.argv[1]) if len(sys.argv)>1 else {})
    out=[]
    alld=[]
    SY=P.get('syms',['TQQQ','SOXL'])
    for s in SY:
        h=prep(s); e=events(h,P); e['sym']=s; alld.append(e)
    e=pd.concat(alld,ignore_index=True)
    out.append('参数 '+json.dumps(P,ensure_ascii=False))
    for s in SY+['合计']:
        x=e if s=='合计' else e[e.sym==s]
        out.append(f'--- {s}')
        out.append(summ(x,'全部'))
        out.append(summ(x[x.db],'下面有双底'))
        out.append(summ(x[~x.db],'下面没有双底'))
        out.append(summ(x[x.dbdv],'双底 + 底背离'))
        out.append(summ(x[x.dv],'有底背离（不论双底）'))
        out.append(summ(x[~x.db & ~x.dv],'双底、底背离都没有'))
    print('\n'.join(out))
    e.to_csv('手册/1323-输出/逐笔_'+P.get('tag','base')+'.csv',index=False)
