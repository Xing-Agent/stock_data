import pandas as pd
O='/home/claude/stock_data/手册/284-输出/'
rows=[]
def summ(df,label,tier,grp):
    if len(df)==0: return
    rows.append(dict(档=tier,组=grp,类=label,笔数=len(df),
        到中轴=f"{df['mid'].mean():.0%}",到箱顶=f"{df['top'].mean():.0%}",站稳箱顶10天=f"{df['held'].mean():.0%}",
        跌破假跌破最低点=f"{df['stop'].mean():.0%}",先到箱顶再破低点=f"{df['top_before_stop'].mean():.0%}",
        先到中轴再破低点=f"{df['mid_before_stop'].mean():.0%}",半年后中位涨跌=f"{df['ret'].median():+.1%}"))
for t in ['3年_2.5倍','2年_2.5倍','4年_2.5倍','3年_2.0倍','3年_3.0倍']:
    ev=pd.read_csv(O+f'事件_{t}.csv'); bs=pd.read_csv(O+f'对照_{t}.csv')
    ev['y']=ev['date'].str[:4].astype(int); bs['y']=bs['date'].str[:4].astype(int)
    for k,nm in (('S','个股'),('E','ETF'),('C','币')):
        e=ev[ev.kind==k]
        if k=='C':
            summ(e,'事件',t,nm+' 全部'); continue
        b=bs[bs.kind==k]
        for lab,f in (('2007–2014',lambda z:z.y<=2014),('2015–2021',lambda z:z.y>=2015),('去掉 2008、2020',lambda z:~z.y.isin([2008,2020]))):
            summ(e[f(e)],'事件',t,nm+' '+lab); summ(b[f(b)],'对照',t,nm+' '+lab)
r=pd.DataFrame(rows); r.to_csv(O+'汇总.csv',index=False); print(r.to_string(index=False))
