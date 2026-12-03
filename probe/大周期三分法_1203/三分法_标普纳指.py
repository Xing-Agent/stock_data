import pandas as pd,numpy as np,sys
def wk(f):
    d=pd.read_csv(f,parse_dates=['date']);d=d[(d.date>='1984-01-01')&(d.date<='2021-12-31')].dropna(subset=['high','low','close'])
    d=d.set_index('date');w=d.resample('W-FRI').agg({'high':'max','low':'min','close':'last','volume':'sum'}).dropna()
    return w
def run(name,f):
    w=wk(f);H,L,C=w.high.values,w.low.values,w.close.values;n=len(w)
    tr=np.maximum(H-L,np.maximum(abs(H-np.r_[C[0],C[:-1]]),abs(L-np.r_[C[0],C[:-1]])));atr=pd.Series(tr).rolling(14).mean().values
    sma40=pd.Series(C).rolling(40).mean().values;sma10=pd.Series(C).rolling(10).mean().values
    st=['']*n;whs=[];wls=[]
    for t in range(n):
        k=t-2
        if k>=2:
            if H[k]==H[k-2:k+3].max(): whs.append(H[k])
            if L[k]==L[k-2:k+3].min(): wls.append(L[k])
        if t<45 or len(whs)<2 or len(wls)<2: continue
        sl=sma40[t]/sma40[t-4]-1
        c1=C[t]<sma40[t] and sl<=0
        c2=C[t]<wls[-1]-0.25*atr[t]
        c3=whs[-1]<whs[-2] and wls[-1]<wls[-2]
        if int(c1)+int(c2)+int(c3)>=2: st[t]="下跌"
        elif sl>0.005 and C[t]>=sma40[t]-0.5*atr[t] and C[t]>=wls[-1] and C[t]<=0.95*H[max(0,t-25):t+1].max(): st[t]='涨势回调'
        else: st[t]='说不清' if C[t]<0.95*H[max(0,t-25):t+1].max() else '新高附近'
    w['st']=st
    # switches into 下跌
    prev='';out=[]
    for i,(dt,s) in enumerate(zip(w.index,st)):
        if s=='下跌' and prev!='下跌': out.append(dt.date())
        prev=s
    print(name,'进入下跌途中的周:',len(out));print(' ',[str(x) for x in out])
    return w
for nm,f in [('标普','标普500指数'),('纳指','纳斯达克综合指数')]:
    w=run(nm,f'/home/claude/stock_data/market_ext_1105/指数长历史_1123/{f}_日线.csv')
    for d in ['2000-03-24','2000-10-13','2007-10-12','2008-01-18','2011-08-12','2015-08-28','2016-02-12','2018-02-09','2018-12-21','2020-03-20','2020-02-28','2021-12-31']:
        x=w.loc[:d].iloc[-1];print('  ',d,x.st)
print('---- 按 Gemini 自己的验法：各状态之后 12 周内再跌 10% 以上的比例（周收盘起算，用未来 12 周最低价） ----')
for nm,f in [('标普','标普500指数'),('纳指','纳斯达克综合指数')]:
    import io,contextlib
    with contextlib.redirect_stdout(io.StringIO()): w=run(nm,f'/home/claude/stock_data/market_ext_1105/指数长历史_1123/{f}_日线.csv')
    fl=w.low[::-1].rolling(12,min_periods=12).min()[::-1].shift(-1)
    w['dd']=fl/w.close-1
    w['dd52']=w.close/w.high.rolling(52).max()-1
    for a,b in [('1986','2004'),('2005','2021')]:
        x=w.loc[a:b].dropna(subset=['dd'])
        print(nm,a,b,{s:(len(g),round((g.dd<=-0.10).mean()*100,1)) for s,g in x.groupby('st') if s})
    ent=[i for i in range(1,len(w)) if w.st.iloc[i]=='下跌' and w.st.iloc[i-1]!='下跌']
    print(nm,'进入「下跌」那周离52周高点:',[(str(w.index[i].date()),round(w.dd52.iloc[i]*100)) for i in ent if w.index[i].year>=1999])
