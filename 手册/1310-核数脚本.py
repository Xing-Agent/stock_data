import pandas as pd,numpy as np,glob
D={}
for n in('标普500指数','纳斯达克综合指数','道琼斯工业指数'):
    f=glob.glob(f'market_ext_1105/指数长历史_1123/{n}*日线.csv')[0];x=pd.read_csv(f,parse_dates=['date']).set_index('date');x=x[x.index<'2022'];D[n]=x;print(n,x.index[0].date(),x.index[-1].date(),list(x.columns))
def dd(c,a,b,lab):
    s=c[a:b];p=s.idxmax();t=s[p:].idxmin();r=c[t:];r=r[r>=c[p]];print(lab,'顶',p.date(),round(c[p],2),'底',t.date(),round(c[t],2),f'{c[t]/c[p]-1:.1%}',(t-p).days,'天; 回本',r.index[0].date() if len(r) else None,f'{(r.index[0]-p).days/365.25:.1f}年' if len(r) else '')
S=D['标普500指数'].close;N=D['纳斯达克综合指数'].close;J=D['道琼斯工业指数'].close
for c,l in((S,'标普'),(N,'纳指')):
    for a,b,k in(('1972-10','1975','73-74'),('1987-06','1988-03','87'),('1998-06','1998-12','98'),('2000-01','2003-03','00-02'),('2007-07','2009-04','07-09'),('2011-04','2011-12','2011'),('2018-08','2019-01','18Q4'),('2020-01','2020-04','2020')):
        dd(c,a,b,l+k)
for n,c in(('标普',S),('道',J),('纳',N)): print('1987-10-19',n,c.pct_change()['1987-10-19'])
print('标普 2008-10 单日最大跌',S.pct_change()['2008'].nsmallest(3).round(4).to_dict());print('2020',S.pct_change()['2020'].nsmallest(3).round(4).to_dict())
# 熊市清单
def bears(c,th=.2):
    out=[];pk=c.iloc[0];pd_=c.index[0];lo=pk;ld=pd_;inb=False
    for d,v in c.items():
        if not inb:
            if v>=pk: pk=v;pd_=d;lo=v;ld=d
            elif v<lo: lo=v;ld=d
            if lo<=pk*(1-th): inb=True
        else:
            if v<lo: lo=v;ld=d
            if v>=pk: out.append((pd_,ld,lo/pk-1,d));pk=v;pd_=d;lo=v;ld=d;inb=False
    if inb: out.append((pd_,ld,lo/pk-1,None))
    return out
for st in('1928','1950'):
    B=bears(S[st:]);print('标普',st,'起从历史新高跌超20%到收复',len(B))
    for p,t,m,r in B: print('  ',p.date(),t.date(),f'{m:.1%}',f'{(t-p).days/30.4:.0f}个月到底',f'{(r-p).days/365.25:.1f}年回本' if r is not None else '')
# 纳指 2000-02 熊市里的大反弹
s=N['2000-03-10':'2002-10-09'];lo=s.iloc[0];ld=s.index[0];hi=lo;res=[];up=False
for d,v in s.items():
    if not up:
        if v<lo: lo=v;ld=d
        if v>=lo*1.2: up=True;hi=v;hd=d
    else:
        if v>hi: hi=v;hd=d
        if v<=hi*.8: res.append((ld.date(),hd.date(),f'{hi/lo-1:.0%}'));up=False;lo=v;ld=d
print('纳指熊市反弹≥20%',res)
# 12月、圣诞行情
m=S.resample('ME').last().pct_change().dropna()
for st in('1950',): 
    g=m[st:'2021'];print(st,'各月平均%',(g.groupby(g.index.month).mean()*100).round(2).to_dict(),'上涨占比',(g.groupby(g.index.month).apply(lambda x:(x>0).mean())).round(2).to_dict())
r=[]
for y in range(1950,2021):
    i=S[:f'{y}-12-31'].index;e=S[f'{y+1}-01-01':].index[1];r.append(S[e]/S[i[-6]]-1)
r=np.array(r);print('圣诞行情(年末5+次年2天)',len(r),r.mean(),(r>0).mean(),'12-2018',S['2018-12-24']/S['2018-11-30']-1,S['2018-12-31']/S['2018-11-30']-1)
# 回调10%后
print('=======')
def aft(d,ns=(21,63,252)):
    i=S.index.searchsorted(pd.Timestamp(d)); b=S.iloc[i-1] ; 
    w=S.iloc[i-1:i+63]; return [f'{S.iloc[i-1+n]/b-1:+.1%}' if i-1+n<len(S) else None for n in ns]+[f'3个月内最深{w.min()/b-1:.1%}']
for lab,L in {'首次降息':['1989-06-06','1995-07-06','1998-09-29','2001-01-03','2007-09-18','2019-07-31'],'首次加息':['1994-02-04','1999-06-30','2004-06-30','2015-12-16'],'战争冲突':['1941-12-08','1950-06-26','1962-10-22','1990-08-02','2001-09-17','2003-03-20'],'大选日次日':[f'{y}-11-{d:02d}' for y,d in ((1980,5),(1984,7),(1988,9),(1992,4),(1996,6),(2000,8),(2004,3),(2008,5),(2012,7),(2016,9),(2020,4))]}.items():
    print(lab);[print('  ',d,aft(d)) for d in L]
print('2011-08-08',S.pct_change()['2011-08-08'])
for a,b in(('1995-12-15','1996-01-05'),('2013-09-30','2013-10-16'),('2018-12-21','2019-01-25')): print('关门',a,b,f'{S[a:b].iloc[-1]/S[a:b].iloc[0]-1:+.1%}')
el=[]
for y in range(1952,2021,4): el.append((y,S[f'{y}'].iloc[-1]/S[f'{y-1}'].iloc[-1]-1))
print('大选年',len(el),np.mean([x for _,x in el]),sum(x>0 for _,x in el),[ (y,round(x*100)) for y,x in el if x<0])
V=pd.read_csv('probe/macro_1105/raw/fred_VIXCLS_fredgraph_20261106.csv');V.columns=['d','v'];V.d=pd.to_datetime(V.d);V=pd.to_numeric(V.set_index('d').v,errors='coerce').dropna()['1990':'2021-12-31'];
s=S.reindex(V.index).dropna();V=V.reindex(s.index)
f=s.shift(-63)/s-1;g=s.shift(-252)/s-1
print('VIX>30',(V>30).sum(),'占',(V>30).mean(),'之后3月',f[V>30].mean(),(f[V>30]>0).mean(),'12月',g[V>30].mean(),(g[V>30].dropna()>0).mean(),'平时12月',g.mean(),(g.dropna()>0).mean());print('峰',V.nlargest(4).to_dict())
ep=[];last=None
for d,v in V.items():
    if v>30 and (last is None or (d-last).days>90): ep.append(d.date())
    if v>30:last=d
print('首次破30 段',len(ep),[(str(d),f'{f[str(d)]:+.0%}') for d in ep])
# 英伟达
import os
for p in glob.glob('market_ext_1105/NVDA/*')[:6]+glob.glob('**/NVDA_日线*',recursive=False): print(p)
