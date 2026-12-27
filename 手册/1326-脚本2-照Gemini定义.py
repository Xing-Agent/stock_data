# 《1326》第二部分：照 Gemini 给的定义再测一次
# 对照组 = 每个事件日前后 15 个交易日内的普通日（局部匹配）；提前收盘日只拿 9:30-13:00 同一段比；
# 指标：振幅/ATR、开到收/ATR、实体占比、小时线效率比 ER、振幅>1.5ATR 的占比；置换检验 5000 次看中位数差；分年看方向。
import pandas as pd, numpy as np, glob, os
R='/home/claude/stock_data/'; M=R+'market_ext_1105/盘中线_2016_2021_1209/'; OUT=R+'手册/1326-输出/'
rng=np.random.default_rng(7)
def load(s):
    fs=sorted(glob.glob(M+'五分钟_*.parquet'))
    x=pd.concat([pd.read_parquet(f,filters=[('ticker','==',s)]) for f in fs]).sort_values(['date','time_et']).reset_index(drop=True)
    for k in ['open','high','low','close']: x[k]=x[k].astype(float)
    d0=x.groupby('date').agg(o=('open','first'),c=('close','last'))
    r=d0.o/d0.c.shift(1); jumps=r[(r>1.8)|(r<0.55)]
    for day,f in jumps.items():
        m=x.date<day
        for k in ['open','high','low','close']: x.loc[m,k]*=f
    mins=x.time_et.str[:2].astype(int)*60+x.time_et.str[3:5].astype(int)
    x['hb']=(mins-570)//60
    return x
def day_stats(x,win13):
    y=x[x.time_et<'13:00'] if win13 else x
    d=y.groupby('date').agg(o=('open','first'),h=('high','max'),l=('low','min'),c=('close','last'))
    hh=y.groupby(['date','hb']).agg(o=('open','first'),c=('close','last'))
    hh['mv']=(hh.c-hh.o).abs()
    er=hh.groupby('date').mv.sum()
    d['er']=(d.c-d.o).abs()/er
    return d
def run(s):
    x=load(s)
    full=x.groupby('date').agg(o=('open','first'),h=('high','max'),l=('low','min'),c=('close','last'),last_t=('time_et','last'))
    pc=full.c.shift(1); tr=pd.concat([full.h-full.l,(full.h-pc).abs(),(full.l-pc).abs()],axis=1).max(axis=1)
    full['atr']=tr.rolling(20).mean().shift(1)
    dates=pd.to_datetime(full.index)
    bdn=[np.busday_count(a.date(),b.date()) for a,b in zip(dates[:-1],dates[1:])]+[1]
    bdp=[1]+bdn[:-1]
    full['half']=full.last_t<'15:00'; full['pre']=(np.array(bdn)>1)&~full.half; full['post']=np.array(bdp)>1
    full['normal']=~(full.half|full.pre|full.post)
    a=day_stats(x,False); b=day_stats(x,True)
    out=[]
    for grp,win13 in [('half',True),('pre',False),('post',False),('lin',False)]:
        D=(b if win13 else a).join(full[['atr','half','pre','post','normal']]).dropna(subset=['atr'])
        D['nr']=(D.h-D.l)/D.atr; D['nret']=(D.c-D.o).abs()/D.atr; D['body']=(D.c-D.o).abs()/(D.h-D.l); D['ext']=D.nr>1.5
        if grp=='lin': ev=D.half|D.pre
        else: ev=D[grp]
        D=D.reset_index(); idx=np.where(ev.values)[0]
        if grp=='lin':   # 提前收盘日用 13:00 前那段，其余用全天：换成各自口径不好混，这里全用全天，只当参考
            pass
        ctrl=set()
        for i in idx:
            for j in range(max(0,i-15),min(len(D),i+16)):
                if D.normal.iloc[j]: ctrl.add(j)
        E=D.iloc[idx]; C=D.iloc[sorted(ctrl)]
        def perm(col):
            e=E[col].values; c=C[col].values; obs=np.median(e)-np.median(c)
            allv=np.concatenate([e,c]); n=len(e); cnt=0
            for _ in range(5000):
                rng.shuffle(allv); cnt+= (np.median(allv[:n])-np.median(allv[n:]))<=obs
            return obs,cnt/5000
        o1,p1=perm('nr'); o2,p2=perm('body'); o3,p3=perm('er')
        yrs=E.assign(y=pd.to_datetime(E.date).dt.year).groupby('y').nr.median()
        cy=C.assign(y=pd.to_datetime(C.date).dt.year).groupby('y').nr.median()
        same=int((yrs<cy.reindex(yrs.index)).sum())
        # 去掉振幅最大的那一天再看一次
        e2=E.sort_values('nr').iloc[:-1]
        out.append(dict(票=s,组={'half':'提前收盘日（9:30-13:00 对同段）','pre':'休市前一天（全天、不含提前收盘）','post':'休市后第一天','lin':'Lin 的前提：提前收盘日+休市前一天（全天口径）'}[grp],
            次数=len(E),对照次数=len(C),
            振幅ATR中位_事件=round(E.nr.median(),2),振幅ATR中位_对照=round(C.nr.median(),2),
            变化=f"{(E.nr.median()/C.nr.median()-1)*100:+.0f}%",置换p_更窄=round(p1,3),
            振幅90分位_事件=round(E.nr.quantile(.9),2),振幅90分位_对照=round(C.nr.quantile(.9),2),
            实体占比中位_事件=round(E.body.median(),2),实体占比中位_对照=round(C.body.median(),2),p_实体更小=round(p2,3),
            ER中位_事件=round(E.er.median(),2),ER中位_对照=round(C.er.median(),2),p_ER更小=round(p3,3),
            超15ATR_事件=f"{E.ext.mean()*100:.0f}%",超15ATR_对照=f"{C.ext.mean()*100:.0f}%",
            更窄的年份=f"{same}/{len(yrs)}",去掉最大一天后振幅中位=round(e2.nr.median(),2)))
    return out
rows=[]
for s in ['QQQ','TQQQ','SOXL']: rows+=run(s)
res=pd.DataFrame(rows); res.to_csv(OUT+'结果2-照Gemini定义.csv',index=False)
pd.set_option('display.width',250); pd.set_option('display.max_columns',30)
print(res.T.to_string())
