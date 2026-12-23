# 1321 第二段：2026 年 4~12 月，币安美股永续（QQQ、TQQQ，24 小时）对 BTC、ETH。
# 永续 1 小时线按整点切，美股 09:30 开盘落在一根中间，所以「开盘」用 10:00（美东）的价；收盘用 16:00。
import pandas as pd, numpy as np, pyarrow.parquet as pq, importlib.util
spec=importlib.util.spec_from_file_location('m','手册/1321-脚本.py'); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
ET='America/New_York'; P='market_ext_1105/币安美股永续_1212/'
def perp(sym):
    d=pd.read_csv(P+sym+'/1h.csv.gz'); t=pd.to_datetime(d.open_time,unit='ms',utc=True)+pd.Timedelta(hours=1)
    s=pd.Series(d.close.values,index=t); return s[~s.index.duplicated()].sort_index()
def coin(sym):
    s=m.load_coin(sym,[2026])
    f=f'market_ext_1105/币_永续补_1209/{sym}USDT_永续15分钟_Binance_补1122起.csv'
    try:
        c=pd.read_csv(f); t=pd.to_datetime(c.time_utc)+pd.Timedelta(minutes=15)
        s2=pd.Series(c.close.values,index=t); s=pd.concat([s,s2[s2.index>s.index[-1]]])
    except FileNotFoundError: pass
    return s.sort_index()
qqq,tq=perp('QQQ'),perp('TQQQ'); btc,eth=coin('BTC'),coin('ETH')
hol={'2026-05-25','2026-06-19','2026-07-03','2026-09-07','2026-11-26'}
days=[d for d in pd.bdate_range('2026-04-08','2026-12-10') if d.strftime('%Y-%m-%d') not in hol]
rows=[]
for i in range(1,len(days)):
    p,d=days[i-1],days[i]
    t_pc=pd.Timestamp(p.strftime('%Y-%m-%d')+' 16:00',tz=ET).tz_convert('UTC')
    t_o=pd.Timestamp(d.strftime('%Y-%m-%d')+' 10:00',tz=ET).tz_convert('UTC')
    t_1=t_o+pd.Timedelta(hours=1); t_c=pd.Timestamp(d.strftime('%Y-%m-%d')+' 16:00',tz=ET).tz_convert('UTC')
    t_bj8=pd.Timestamp(d.strftime('%Y-%m-%d'),tz='UTC')
    r=dict(day=d)
    for nm,s in [('QQQ',qqq),('TQQQ',tq)]:
        r[nm+'_on']=m.px(s,t_o)/m.px(s,t_pc)-1; r[nm+'_h1']=m.px(s,t_1)/m.px(s,t_o)-1; r[nm+'_intra']=m.px(s,t_c)/m.px(s,t_o)-1
    for nm,s in [('BTC',btc),('ETH',eth)]:
        r[nm+'_G']=m.px(s,t_o)/m.px(s,t_pc)-1; r[nm+'_L']=m.px(s,t_bj8+pd.Timedelta(hours=12))/m.px(s,t_bj8)-1
        r[nm+'_sameintra']=m.px(s,t_c)/m.px(s,t_o)-1
    rows.append(r)
d=pd.DataFrame(rows); d=d[d.day<='2026-12-08']
d.to_csv('手册/1321-输出/永续2026_每天.csv',index=False)
out=[]
for sig in ['BTC_G','BTC_L','ETH_G','QQQ_on']:
    for tgt in ['QQQ_on','QQQ_h1','QQQ_intra','TQQQ_h1','TQQQ_intra']:
        if sig==tgt: continue
        r=m.hit(d[sig],d[tgt]); r.update(信号=sig,目标=tgt); out.append(r)
o=pd.DataFrame(out); o.to_csv('手册/1321-输出/永续2026_同向率.csv',index=False); print(o.to_string())
reg=[]
for tgt in ['QQQ_h1','QQQ_intra']:
    for sig in ['BTC_G','BTC_L','ETH_G']:
        b,t,n=m.ols_t(d[tgt].values,d[['QQQ_on',sig]].values); reg.append(dict(目标=tgt,信号=sig,n=n,币的系数=round(b,4),t=round(t,2)))
print(pd.DataFrame(reg).to_string()); pd.DataFrame(reg).to_csv('手册/1321-输出/永续2026_回归.csv',index=False)
print('盘中同一段相关 BTC~QQQ', round(d.BTC_sameintra.corr(d.QQQ_intra),3), '样本天数',len(d))
