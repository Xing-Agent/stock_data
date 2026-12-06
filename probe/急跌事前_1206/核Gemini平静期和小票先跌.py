import pandas as pd,numpy as np
d=pd.read_csv('/home/claude/stock_data/market_ext_1105/指数长历史_1123/标普500指数_日线.csv',parse_dates=['date']).set_index('date')['close']
d=d['1960':'2021']
rv=np.log(d).diff().rolling(20).std()*np.sqrt(252)
low=(rv<0.074)
run=low.groupby((~low).cumsum()).cumsum()
flag=run>=15
print('全部日子里「20日波动<7.4％且连续≥15天」的占比: %.1f%%'%(flag.mean()*100))
for a,b in [('1987-06-01','1987-10-16'),('2017-11-01','2018-02-02'),('2019-11-01','2020-02-21'),('1998-04-01','1998-07-17'),('2015-05-01','2015-08-18'),('2018-08-01','2018-10-03'),('2011-05-01','2011-07-22'),('2010-03-01','2010-05-05')]:
    x=flag[a:b];r=rv[a:b]
    print(a,b,'亮了的天数',int(x.sum()),'最近一次亮',x[x].index.max().date() if x.any() else '-', '期间20日波动最低 %.1f%%'%(r.min()*100))
# 1990-2021 by year share
f=flag['1990':'2021'];print('1990-2021 占比 %.1f%%'%(f.mean()*100))
print(f.groupby(f.index.year).mean().round(2).to_dict())
# IWM/SPY 60d low
i=pd.read_csv('/home/claude/stock_data/market_ext_1105/ETF和币_1120/日线/IWM_日线.csv',parse_dates=['date']).set_index('date')
s=pd.read_csv('/home/claude/stock_data/market_ext_1105/ETF和币_1120/日线/SPY_日线.csv',parse_dates=['date']).set_index('date')
col=[c for c in ['adjusted_close','close_adj','close'] if c in i.columns][0]
r=(i[col]/s[col]).dropna()['2004':'2021']
nl=r<=r.rolling(60).min()
print('IWM/SPY 创60日新低的日子占比 %.1f%%'%(nl.mean()*100))
for a,b in [('2011-06-01','2011-07-22'),('2015-05-01','2015-08-18'),('2018-07-01','2018-10-03'),('2017-12-01','2018-02-02'),('2019-12-01','2020-02-21'),('2010-03-01','2010-05-05')]:
    x=nl[a:b];print('IWM/SPY',a,b,'新低天数',int(x.sum()),'日期样例',[str(t.date()) for t in x[x].index[:3]],'最后',x[x].index.max().date() if x.any() else '-')
