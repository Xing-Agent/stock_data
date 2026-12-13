# 299：试《298》待拍板——没仓位时「开盘后等半小时才走出方向，开盘头一段的突破 / 跌破多是假的」（Lin 12-13 回「OK」= 照倾向办）。
# 单进程，只用 pandas / numpy。数据：1 小时线 ETF 常规时段 2015–2021（QQQ SPY DIA IWM SMH，另看 TQQQ SOXL）。
# 1 小时线第一根是 9:30–10:30，分不出头半小时，所以这里比的是「开盘第一根 1 小时」和「第 2~4 根」，只是粗比。
# 日线（ATR、20 日均线、前高前低）由常规时段小时线合成，全部只用到昨天收盘（shift 1），不偷看。
#
# 两套定义并排：
#  Gemini 版（它在新对话里给的定义，改成 1 小时线）：
#    关键位 = 昨天高低、20 日高低、20 日均线、30 天内左右各 3 天的摆动高低点；开盘价离任一关键位 ≤ 0.35 个日 ATR 的日子才算；
#    信号 = 某根收盘越过关键位 0.05 个 ATR（之前那根收盘还没越过）；同一天同一关键位每个时段只取第一次；
#    第 2~4 根的信号只算「第一根没碰过这个关键位」的（它说的对比组 2）；
#    假 = 之后 3 根内（同一天）有收盘回到关键位另一边 0.03 个 ATR；真 = 没假、并且 3 根内最远走出 0.30 个 ATR；其余算「死鱼」。
#  我们原来的定义（《298》待拍板）：
#    关键位 = 昨天高低、20 日高低；开盘价离关键位 ≤ 0.5 个日 ATR；信号 = 收盘越过 0.25 个小时 ATR；假 = 之后 5 根内（可以跨天）收回。
import numpy as np, pandas as pd
E='/home/claude/stock_data/market_ext_1105/ETF和币_1120/'
H=pd.concat([pd.read_parquet(E+f'小时线_2015起/{y}.parquet',columns=['symbol','time_utc','session','open_adj','high_adj','low_adj','close_adj']) for y in range(2015,2022)])
H=H[H.session=='regular'].rename(columns={'open_adj':'o','high_adj':'h','low_adj':'l','close_adj':'c'})
H['et']=H.time_utc.dt.tz_convert('America/New_York'); H['day']=H.et.dt.date

def run(t):
    x=H[H.symbol==t].sort_values('time_utc').reset_index(drop=True)
    x['k']=x.groupby('day').cumcount()+1          # 第几根：1 = 9:30–10:30
    D=x.groupby('day').agg(o=('o','first'),h=('h','max'),l=('l','min'),c=('c','last'))
    pc=D.c.shift(1); tr=np.maximum(D.h-D.l,np.maximum(abs(D.h-pc),abs(D.l-pc)))
    D['atr']=tr.rolling(14).mean().shift(1)
    D['ph']=D.h.shift(1); D['pl']=D.l.shift(1)
    D['h20']=D.h.rolling(20).max().shift(1); D['l20']=D.l.rolling(20).min().shift(1)
    D['ma20']=D.c.rolling(20).mean().shift(1)
    hh=D.h.values; ll=D.l.values; n=len(D)
    sw=[[] for _ in range(n)]
    fr_h=[i for i in range(3,n-3) if hh[i]==hh[i-3:i+4].max()]
    fr_l=[i for i in range(3,n-3) if ll[i]==ll[i-3:i+4].min()]
    for j in range(n):   # 摆动点要右边 3 天走完才确认：i+3 <= j-1
        sw[j]=[hh[i] for i in fr_h if j-30<=i<=j-4]+[ll[i] for i in fr_l if j-30<=i<=j-4]
    # 小时 ATR（14 根，只用到上一根）
    pcc=x.c.shift(1); trh=np.maximum(x.h-x.l,np.maximum(abs(x.h-pcc),abs(x.l-pcc)))
    x['hatr']=trh.rolling(14).mean().shift(1)
    out=[]
    days=list(D.index); idx={d:i for i,d in enumerate(days)}
    g=dict(tuple(x.groupby('day')))
    C=x.c.values; HH=x.h.values; LL=x.l.values; K=x.k.values; DAY=x.day.values; HATR=x.hatr.values
    for d in days:
        r=D.loc[d]; a=r.atr
        if np.isnan(a) or np.isnan(r.h20): continue
        bars=g[d]; s=bars.index[0]; e=bars.index[-1]
        if len(bars)<6: continue
        for ver in ('G','O'):
            if ver=='G':
                lv=[r.ph,r.pl,r.h20,r.l20,r.ma20]+sw[idx[d]]; near=0.35; lv=[L for L in lv if abs(r.o-L)<=near*a]
            else:
                lv=[r.ph,r.pl,r.h20,r.l20]; lv=[L for L in lv if abs(r.o-L)<=0.5*a]
            for L in set(lv):
                for sgn in (1,-1):    # 1 往上突破，-1 往下跌破
                    touched1=False
                    for w,(k0,k1) in (('第1根',(1,1)),('第2~4根',(2,4))):
                        if ver=='G' and w=='第2~4根' and touched1: break
                        prev=r.o
                        for i in range(s,e+1):
                            k=K[i]
                            if k<k0: prev=C[i]; continue
                            if k>k1: break
                            if ver=='G':
                                buf=0.05*a; brk=sgn*(C[i]-L)>buf and sgn*(prev-L)<=buf
                                if k==1 and sgn*((HH[i] if sgn>0 else LL[i])-L)>0: touched1=True
                            else:
                                ha=HATR[i]
                                if np.isnan(ha): prev=C[i]; continue
                                buf=0.25*ha; brk=sgn*(C[i]-L)>buf and sgn*(prev-L)<=buf
                                if k==1 and sgn*((HH[i] if sgn>0 else LL[i])-L)>0: touched1=True
                            prev=C[i]
                            if not brk: continue
                            if ver=='G':
                                nx=range(i+1,min(e,i+3)+1)
                                fake=any(sgn*(C[m]-L)< -0.03*a for m in nx)
                                far=max([sgn*((HH[m] if sgn>0 else LL[m])-C[i]) for m in nx],default=0)
                                res='假' if fake else ('真' if far>=0.30*a else '死鱼')
                                if len(nx)==0: res='没得看'
                            else:
                                nx=range(i+1,min(len(x)-1,i+5)+1)
                                fake=any(sgn*(C[m]-L)<0 for m in nx)
                                res='假' if fake else '真'
                            out.append(dict(t=t,ver=ver,w=w,dir='往上' if sgn>0 else '往下',res=res,y=d.year))
                            break
    return out

rows=[]
for t in ['QQQ','SPY','DIA','IWM','SMH','TQQQ','SOXL']: rows+=run(t)
R=pd.DataFrame(rows); R.to_csv('/home/claude/stock_data/手册/299-输出/事件.csv',index=False)
def tab(df):
    z=df.groupby('w').res.value_counts().unstack(fill_value=0)
    z['次数']=z.sum(axis=1)
    for col in ['假','真','死鱼']:
        if col in z: z[col+'%']=(z[col]/z['次数']*100).round(0)
    return z
lines=[]
for ver,name in (('G','Gemini 版'),('O','我们原来的定义')):
    a=R[R.ver==ver]
    lines.append(f'==== {name} ====')
    lines.append('五只 ETF（QQQ SPY DIA IWM SMH）合计：\n'+tab(a[a.t.isin(['QQQ','SPY','DIA','IWM','SMH'])]).to_string())
    lines.append('TQQQ SOXL 合计：\n'+tab(a[a.t.isin(['TQQQ','SOXL'])]).to_string())
    for dr in ('往上','往下'):
        lines.append(f'五只 ETF {dr}：\n'+tab(a[a.t.isin(['QQQ','SPY','DIA','IWM','SMH'])&(a.dir==dr)]).to_string())
    for t in ['QQQ','SPY','DIA','IWM','SMH','TQQQ','SOXL']:
        z=tab(a[a.t==t]); lines.append(f'{t}: '+'; '.join(f"{w} 假 {z.loc[w,'假%']:.0f}%（{z.loc[w,'次数']}次）" for w in z.index))
    # 分年（五只合计），看是不是每年都这样
    b=a[a.t.isin(['QQQ','SPY','DIA','IWM','SMH'])]
    yy=b.groupby(['y','w']).res.apply(lambda s:(s=='假').mean()*100).unstack().round(0)
    lines.append('五只 ETF 分年假的比例%：\n'+yy.to_string())
open('/home/claude/stock_data/手册/299-输出/结果.txt','w',encoding='utf-8').write('\n\n'.join(lines))
print('\n\n'.join(lines))

# 补：Gemini 给的 1 小时近似——「这根 K 线盘中刺破关键位，收盘又收回来」（影线刺破收回）。
# 开盘离关键位 ≤ 0.35 个日 ATR（Gemini 版关键位）的日子，同一天同一关键位每个时段只看第一次刺破（盘中越过 0.05 个日 ATR）：
# 刺破那根收盘收回到关键位里面 = 盘中假动作；比第 1 根和第 2~4 根。
def pierce(t):
    x=H[H.symbol==t].sort_values('time_utc').reset_index(drop=True)
    x['k']=x.groupby('day').cumcount()+1
    D=x.groupby('day').agg(o=('o','first'),h=('h','max'),l=('l','min'),c=('c','last'))
    pc=D.c.shift(1); tr=np.maximum(D.h-D.l,np.maximum(abs(D.h-pc),abs(D.l-pc)))
    D['atr']=tr.rolling(14).mean().shift(1); D['ph']=D.h.shift(1); D['pl']=D.l.shift(1)
    D['h20']=D.h.rolling(20).max().shift(1); D['l20']=D.l.rolling(20).min().shift(1); D['ma20']=D.c.rolling(20).mean().shift(1)
    g=dict(tuple(x.groupby('day'))); out=[]
    for d,r in D.iterrows():
        a=r.atr
        if np.isnan(a) or np.isnan(r.h20) or d not in g: continue
        b=g[d]
        for L in set([L for L in [r.ph,r.pl,r.h20,r.l20,r.ma20] if abs(r.o-L)<=0.35*a]):
            for sgn in (1,-1):
                if sgn*(r.o-L)>0.05*a: continue      # 开盘已经在外面的不算
                hit1=False
                for w,(k0,k1) in (('第1根',(1,1)),('第2~4根',(2,4))):
                    if w=='第2~4根' and hit1: break
                    for _,q in b[(b.k>=k0)&(b.k<=k1)].iterrows():
                        ext=(q.h if sgn>0 else q.l)
                        if sgn*(ext-L)>0.05*a:
                            if w=='第1根': hit1=True
                            out.append(dict(t=t,w=w,收回=sgn*(q.c-L)<=0)); break
    return out
P=pd.DataFrame(sum([pierce(t) for t in ['QQQ','SPY','DIA','IWM','SMH','TQQQ','SOXL']],[]))
z=P.assign(五只=P.t.isin(['QQQ','SPY','DIA','IWM','SMH'])).groupby(['五只','w']).收回.agg(['mean','size'])
z['mean']=(z['mean']*100).round(0)
s='==== 补：盘中刺破、收盘收回（影线刺破收回）的比例 ====\n'+z.rename(columns={'mean':'收回%','size':'次数'}).to_string()
open('/home/claude/stock_data/手册/299-输出/结果.txt','a',encoding='utf-8').write('\n\n'+s); print(s)
