# 试《1324》待拍板：美股节假日（提前收盘日、休市前后）波动是不是更窄、单边是不是更少
# 单进程 pandas。TQQQ、SOXL、QQQ 2016-2021 常规时段 5 分钟线 → 日线（美股 2022 以后不读）；BTC、ETH 用 Coinbase 日线。
# 用法：python3 手册/1326-脚本.py   输出到 手册/1326-输出/
import pandas as pd, numpy as np, glob, os, json
R='/home/claude/stock_data/'
M=R+'market_ext_1105/盘中线_2016_2021_1209/'
OUT=R+'手册/1326-输出/'; os.makedirs(OUT,exist_ok=True)

def load_us(s):
    fs=sorted(glob.glob(M+'五分钟_*.parquet'))
    x=pd.concat([pd.read_parquet(f,filters=[('ticker','==',s)]) for f in fs])
    x=x.sort_values(['date','time_et']).reset_index(drop=True)
    for k in ['open','high','low','close']: x[k]=x[k].astype(float)
    d=x.groupby('date').agg(o=('open','first'),h=('high','max'),l=('low','min'),c=('close','last'),
                            last_t=('time_et','last'),v=('volume','sum')).reset_index()
    am=x[x.time_et<'13:00'].groupby('date').agg(h13=('high','max'),l13=('low','min'),c13=('close','last'))
    d=d.merge(am,left_on='date',right_index=True,how='left')
    # 拆股、REST/flat 价格口径跳变：按开盘/前收的大跳折算之前的价
    r=d.o/d.c.shift(1); jumps=r[(r>1.8)|(r<0.55)]
    for i,f in jumps.items():
        for k in ['o','h','l','c','h13','l13','c13']: d.loc[:i-1,k]*=f
    d['date']=pd.to_datetime(d.date)
    d['half']=d.last_t<'15:00'          # 提前收盘日（最后一根在 13:00 前后）
    return d

def load_coin(s):
    x=pd.read_csv(R+f'market_tech_exam_1118/{s}_日线_Coinbase.csv')
    x.columns=[c.lower() for c in x.columns]
    dc=[c for c in x.columns if 'date' in c or 'time' in c][0]
    x['date']=pd.to_datetime(x[dc]).dt.tz_localize(None).dt.normalize()
    x=x.rename(columns={'open':'o','high':'h','low':'l','close':'c'})
    return x[['date','o','h','l','c']].sort_values('date').drop_duplicates('date').reset_index(drop=True)

def feats(d):
    pc=d.c.shift(1)
    tr=pd.concat([d.h-d.l,(d.h-pc).abs(),(d.l-pc).abs()],axis=1).max(axis=1)
    d['atr20']=tr.rolling(20).mean().shift(1)          # 只用前 20 天
    d['rng']=(d.h-d.l)/d.atr20                          # 当天振幅 / ATR
    d['trend']=(d.c-d.o).abs()/(d.h-d.l)                # 实体占振幅（越大越单边）
    d['big']=((d.c-d.o).abs()/d.atr20)>=1.0             # 开到收走了 1 个 ATR 以上 = 大单边
    d['gap']=(d.o-pc).abs()/d.atr20
    return d

def label_us(d):
    # 交易日历本身就有：前后两个交易日之间隔了 >1 个工作日 = 中间有休市
    nxt=d.date.shift(-1); prv=d.date.shift(1)
    bd_next=np.array([np.busday_count(a.date(),b.date()) if pd.notna(b) else 1 for a,b in zip(d.date,nxt)])
    bd_prev=np.array([np.busday_count(b.date(),a.date()) if pd.notna(b) else 1 for a,b in zip(d.date,prv)])
    d['pre_hol']=bd_next>1        # 休市前最后一个交易日（不算普通周末）
    d['post_hol']=bd_prev>1       # 休市后第一个交易日
    d['dec_end']=(d.date.dt.month==12)&(d.date.dt.day>=20)
    return d

def summ(df,mask,name):
    g=df[mask].dropna(subset=['rng','trend'])
    return dict(组=name,次数=len(g),振幅比ATR中位=round(g.rng.median(),2),振幅比ATR均值=round(g.rng.mean(),2),
                实体占振幅中位=round(g.trend.median(),2),大单边占比=f"{g.big.mean()*100:.0f}%" if len(g) else '-')

def summ13(df,mask,name):
    g=df[mask].dropna(subset=['atr20'])
    r13=(g.h13-g.l13)/g.atr20; t13=(g.c13-g.o).abs()/(g.h13-g.l13); b13=((g.c13-g.o).abs()/g.atr20)>=1.0
    return dict(组=name,次数=len(g),振幅比ATR中位=round(r13.median(),2),振幅比ATR均值=round(r13.mean(),2),
                实体占振幅中位=round(t13.median(),2),大单边占比=f"{b13.mean()*100:.0f}%")
rows=[]; base_rand=[]; lst=[]
rng=np.random.default_rng(1)
for s in ['TQQQ','SOXL','QQQ']:
    d=feats(label_us(load_us(s)))
    d=d[d.atr20.notna()]
    out=d[['date','half','pre_hol','post_hol','rng','trend','big','gap']]; out.to_csv(OUT+f'{s}_逐日.csv',index=False)
    normal=~(d.half|d.pre_hol|d.post_hol)
    for m,n in [(d.half,'提前收盘日'),(d.pre_hol&~d.half,'休市前一天（全天）'),(d.post_hol,'休市后第一天'),
                (d.half|d.pre_hol,'Lin 的前提：提前收盘日+休市前一天'),(d.dec_end&normal,'12月20日后的普通日'),(normal,'随便哪天（普通日）')]:
        r=summ(d,m,n); r['票']=s; rows.append(r)
    # 提前收盘日只开到 13:00，拿普通日 9:30-13:00 同一段比才公平
    for m,n in [(d.half,'提前收盘日（只到 13:00）'),(normal,'普通日只看 9:30-13:00')]:
        r=summ13(d,m,n); r['票']=s+'·同一段'; rows.append(r)
    for _,z in d[d.half].iterrows(): lst.append(dict(票=s,日期=z.date.date(),振幅比ATR=round(z.rng,2),实体占振幅=round(z.trend,2),开到收几个ATR=round((z.c-z.o)/z.atr20,2)))
    # 随便哪天：抽同样次数，看「提前收盘日」的中位数落在第几分位
    k=int(d.half.sum()); med=d[d.half].rng.median()
    sims=[d[normal].rng.sample(k,random_state=int(rng.integers(1e9))).median() for _ in range(2000)]
    base_rand.append(dict(票=s,提前收盘日次数=k,提前收盘日振幅中位=round(med,2),随机抽同样次数_比它还窄的比例=f"{np.mean(np.array(sims)<=med)*100:.1f}%"))
    k2=int((d.half|d.pre_hol).sum()); med2=d[d.half|d.pre_hol].big.mean()
    sims2=[d[normal].big.sample(k2,random_state=int(rng.integers(1e9))).mean() for _ in range(2000)]
    base_rand[-1].update({'前提组次数':k2,'前提组大单边占比':f"{med2*100:.0f}%",'随机抽_大单边比它还少的比例':f"{np.mean(np.array(sims2)<=med2)*100:.1f}%"})

# 币：用美股的节假日日历（同一天），看币在那几天是不是也窄
us_cal=label_us(load_us('QQQ'))
hol_days=set(us_cal.date[us_cal.half])|set(us_cal.date[us_cal.pre_hol]+pd.Timedelta(days=1))  # 提前收盘日 + 休市的第一天
xmas=set(pd.to_datetime([f'{y}-12-25' for y in range(2016,2026)]))
for s in ['BTC','ETH']:
    d=feats(load_coin(s)); d=d[d.atr20.notna()&(d.date>='2016-01-01')]
    full_hol=set()
    for y in range(2016,2026):
        for md in ['12-24','12-25','12-31','01-01','07-04','07-03']: full_hol.add(pd.Timestamp(f'{y}-{md}'))
    m_hol=d.date.isin(full_hol)
    m_us=d.date.isin(hol_days)
    for m,n in [(m_us,'美股提前收盘日+休市第一天（同日）'),(m_hol,'12-24/25/31、1-1、7-3/4'),(~m_hol&~m_us,'随便哪天')]:
        r=summ(d,m,n); r['票']=s; rows.append(r)

res=pd.DataFrame(rows)[['票','组','次数','振幅比ATR中位','振幅比ATR均值','实体占振幅中位','大单边占比']]
pd.DataFrame(lst).to_csv(OUT+'提前收盘日逐日.csv',index=False); print(pd.DataFrame(lst).to_string(index=False))
res.to_csv(OUT+'结果.csv',index=False); pd.DataFrame(base_rand).to_csv(OUT+'随机对照.csv',index=False)
print(res.to_string(index=False)); print(pd.DataFrame(base_rand).to_string(index=False))
