# 1301：试《1300》待拍板第 1 条（Lin 12-15 回「ok」= 照倾向办）——
# 「关键位置在美股开盘前（盘前 / 永续的休市时段）被刺破，不追；尤其周一；等 9:30 开盘再过 30 分钟看反应再定方向。」
# 先问 Gemini（新开对话，放在 Gemini 的 Xing Project 笔记本里，没告诉它我们的结果），照它的定义和我们的宽松定义各测一次。
# 单进程，只用 pandas / numpy。
# 数据 A：币安美股永续 5 分钟线（TQQQ 2026-06-29 起、SOXL 05-15 起、QQQ 04-06 起，到 2026-12-11；上线头两周不算）。
# 数据 B：现货 ETF 1 小时线 2015–2021（含盘前盘后，复权价）。美股 2022 以后不读。
# 只做「支撑被向下刺破」和「阻力被向上刺破」两边对称；结果按 R（一笔的风险）记，没扣手续费。
import numpy as np, pandas as pd, os
OUT='/home/claude/stock_data/手册/1301-输出/'; os.makedirs(OUT,exist_ok=True)
P='/home/claude/stock_data/market_ext_1105/币安美股永续_1212/'
E='/home/claude/stock_data/market_ext_1105/ETF和币_1120/小时线_2015起/'
SYM=['TQQQ','SOXL','QQQ']
log=[]
def say(*a):
    s=' '.join(str(x) for x in a); print(s); log.append(s)
T=lambda s: pd.Timestamp(s).time()

def sim(bars, side, entry, stop, tgt_R=2.0):
    """side=+1 做多 / -1 做空。bars: 进场之后到收盘的 K 线（h,l,c）。同一根里止损和目标都碰到，算止损。返回 R。"""
    risk=(entry-stop)*side
    if not risk>0 or len(bars)==0: return np.nan
    tgt=entry+side*tgt_R*risk
    for h,l in zip(bars.h.values,bars.l.values):
        if side==1:
            if l<=stop: return -1.0
            if h>=tgt: return tgt_R
        else:
            if h>=stop: return -1.0
            if l<=tgt: return tgt_R
    return (bars.c.values[-1]-entry)*side/risk

# ---------------- 数据 A：永续 5 分钟 ----------------
START={'TQQQ':'2026-07-13','SOXL':'2026-05-29','QQQ':'2026-04-20'}
def loadA(s):
    x=pd.read_csv(P+s+'/5m.csv.gz',usecols=['open_time','open','high','low','close'])
    x['et']=pd.to_datetime(x.open_time,unit='ms',utc=True).dt.tz_convert('America/New_York')
    return x.rename(columns={'open':'o','high':'h','low':'l','close':'c'})[['et','o','h','l','c']].reset_index(drop=True)

def regular_mask(et):
    t=et.dt.time
    return (et.dt.weekday<5)&(t>=T('09:30'))&(t<T('16:00'))

def atr_daily(x):
    r=x[regular_mask(x.et)]
    D=r.groupby(r.et.dt.date).agg(h=('h','max'),l=('l','min'),c=('c','last'))
    pc=D.c.shift(1); tr=np.maximum(D.h-D.l,np.maximum(abs(D.h-pc),abs(D.l-pc)))
    D['atr']=tr.rolling(14,min_periods=10).mean()
    return D

def atr_1h(x):
    h=x.set_index('et').resample('1h').agg({'h':'max','l':'min','c':'last'}).dropna()
    pc=h.c.shift(1); tr=np.maximum(h.h-h.l,np.maximum(abs(h.h-pc),abs(h.l-pc)))
    return tr.rolling(14,min_periods=10).mean()

def platforms(x, t_end, a1h):
    """Gemini 口径 B：t_end 以前 5 个自然交易日的 5 分钟摆动点（左右各 6 根没越过；右边 6 根要在 t_end 以前收完才算确认），
    价差在 ±0.15×ATR1H 以内、相隔 ≥12 根的摆动点 ≥2 个 → 平台。返回 (支撑列表, 阻力列表)。"""
    w=x[(x.et>=t_end-pd.Timedelta(days=7))&(x.et<t_end)].reset_index(drop=True)
    if len(w)<200: return [],[]
    lo=w.l.values; hi=w.h.values; n=len(w)
    sl=[i for i in range(6,n-6) if lo[i]<=lo[i-6:i].min() and lo[i]<=lo[i+1:i+7].min()]
    sh=[i for i in range(6,n-6) if hi[i]>=hi[i-6:i].max() and hi[i]>=hi[i+1:i+7].max()]
    def cluster(idx,vals):
        out=[]
        for i in idx:
            near=[j for j in idx if abs(vals[j]-vals[i])<=0.15*a1h and abs(j-i)>=12]
            if near: out.append(vals[i])
        return sorted(set(np.round(out,4)))
    return cluster(sl,lo),cluster(sh,hi)

def classify_and_trade(A, side_brk, L, a1h, ext_pre, t_confirm_idx, bars_after):
    """side_brk=-1：支撑被向下刺破；+1：阻力被向上刺破。A：从开盘起的当天常规时段 K 线。
    t_confirm_idx：确认那根的序号（开盘后第 6 根 = 10:00 收线）。ext_pre：刺破以来的极值（向下刺破时是最低价）。返回 dict。"""
    C=A.c.iloc[t_confirm_idx]; OR=A.iloc[:t_confirm_idx+1]
    s=-side_brk   # 收回的话往哪边做（向下刺破支撑 → 收回做多）
    back = (C-L)*s > 0.05*a1h          # 回到位置里面
    brk  = (L-C)*s > 0.10*a1h          # 还在外面
    r=dict(C10=C)
    rest=bars_after
    if back:
        r['状态']='收回'
        ext=min(ext_pre,OR.l.min()) if s==1 else max(ext_pre,OR.h.max())
        r['等确认后顺着收回做']=sim(rest,s,C,ext-s*0.15*a1h)
    elif brk:
        r['状态']='真破'
        ext=max(L,OR.h.max()) if s==1 else min(L,OR.l.min())
        r['等确认后顺着破位做']=sim(rest,-s,C,ext+s*0.15*a1h)
    else:
        r['状态']='贴线'
    return r

def run_A():
    rows=[]
    for s in SYM:
        x=loadA(s); x=x[x.et>=pd.Timestamp(START[s],tz='America/New_York')-pd.Timedelta(days=10)].reset_index(drop=True)
        D=atr_daily(x); a1=atr_1h(x)
        days=sorted(set(x[regular_mask(x.et)].et.dt.date))
        for k in range(1,len(days)):
            d=days[k]; pdx=days[k-1]
            if pd.Timestamp(d)<pd.Timestamp(START[s]): continue
            atrD=D.atr.get(pdx,np.nan)
            if np.isnan(atrD): continue
            open_t=pd.Timestamp(f'{d} 09:30',tz='America/New_York')
            prev_close_t=pd.Timestamp(f'{pdx} 16:00',tz='America/New_York')
            a1h=a1.asof(prev_close_t)
            if np.isnan(a1h): continue
            PDH,PDL=D.h[pdx],D.l[pdx]
            W=x[(x.et>=prev_close_t)&(x.et<open_t)].reset_index(drop=True)          # 休市 / 盘前窗口
            A=x[(x.et>=open_t)&(x.et<pd.Timestamp(f'{d} 16:00',tz='America/New_York'))].reset_index(drop=True)
            if len(A)<70 or len(W)<20: continue
            mon = pd.Timestamp(d).weekday()==0
            levels=[('前一天低点',PDL,-1),('前一天高点',PDH,+1)]
            sup,res=platforms(x,prev_close_t,a1h)
            c0=W.o.iloc[0]
            below=[v for v in sup if v<c0]; above=[v for v in res if v>c0]
            if below: levels.append(('测过的平台底',max(below),-1))
            if above: levels.append(('测过的平台顶',min(above),+1))
            if mon:
                bx=x[(x.et>=pd.Timestamp(f'{pdx} 16:00',tz='America/New_York'))&(x.et<pd.Timestamp(f'{d} 09:30',tz='America/New_York')-pd.Timedelta(hours=15,minutes=30))]
                if len(bx)>100 and bx.h.max()-bx.l.min()<=0.8*atrD:
                    levels+= [('周末箱底',bx.l.min(),-1),('周末箱顶',bx.h.max(),+1)]
            for name,L,sd in levels:
                # 窗口开始时要在位置里面
                if (c0-L)*(-sd)<=0: continue
                # —— 盘前 / 休市刺破 ——（周末箱只看周日 18:00 以后）
                WW=W if not name.startswith('周末') else W[W.et>=pd.Timestamp(f'{d} 09:30',tz='America/New_York')-pd.Timedelta(hours=15,minutes=30)].reset_index(drop=True)
                over=(WW.h-L) if sd==1 else (L-WW.l)
                hit=np.where(over.values>=0.05*a1h)[0]
                ev=dict(票=s,日=str(d),周一=mon,位置=name,L=L,atrD=atrD,a1h=a1h)
                if len(hit):
                    i0=hit[0]; depth=over.iloc[i0:].max()
                    if depth<=0.6*atrD and over.max()<=0.6*atrD:
                        ev['类']='盘前刺破'
                        ext=WW.l.iloc[i0:].min() if sd==-1 else WW.h.iloc[i0:].max()
                        # 开盘时是不是还在外面
                        ev['开盘还在外面']=(A.o.iloc[0]-L)*sd>0
                        # 我们的宽松定义：10:00 收线回到里面 / 收盘回到里面
                        ev['10点回到里面']=(A.c.iloc[5]-L)*(-sd)>0
                        ev['收盘回到里面']=(A.c.iloc[-1]-L)*(-sd)>0
                        r=classify_and_trade(A,sd,L,a1h,ext,5,A.iloc[6:])
                        ev.update(r)
                        # 对照一：刺破那根收线就追（顺着破位方向），止损放回到位置里面 0.15×ATR1H
                        e=WW.c.iloc[i0]; rest=pd.concat([WW.iloc[i0+1:],A])
                        if (e-L)*sd>0: ev['盘前刺破当下就追']=sim(rest,sd,e,L-sd*0.15*a1h)
                        # 对照二：9:30 开盘就反着做（不等 30 分钟）
                        if ev['开盘还在外面']:
                            ev['9点30就反着做']=sim(A,-sd,A.o.iloc[0],ext+sd*0.15*a1h)
                        rows.append(ev); continue
                    else:
                        ev['类']='盘前刺破太深(当真破)'; rows.append(ev); continue
                # —— 对照：常规时段 10:30–14:30 才第一次刺破（开盘到那时没碰过）——
                tt=A.et.dt.time
                pre=A[tt<T('10:30')]
                if ((pre.h-L) if sd==1 else (L-pre.l)).max()>=0.05*a1h: continue
                M=A[(tt>=T('10:30'))&(tt<T('14:30'))]
                ov=(M.h-L) if sd==1 else (L-M.l)
                h2=np.where(ov.values>=0.05*a1h)[0]
                if not len(h2): continue
                j=M.index[h2[0]]
                if ov.iloc[h2[0]:].max()>0.6*atrD: continue
                ev['类']='盘中刺破(对照)'
                ext=A.l.iloc[j:j+7].min() if sd==-1 else A.h.iloc[j:j+7].max()
                if j+6>=len(A)-1: continue
                ev['30分钟后回到里面']=(A.c.iloc[j+6]-L)*(-sd)>0
                ev['收盘回到里面']=(A.c.iloc[-1]-L)*(-sd)>0
                sub=A.iloc[j:].reset_index(drop=True)
                r=classify_and_trade(sub,sd,L,a1h,ext,6,sub.iloc[7:])
                ev.update(r)
                e=A.c.iloc[j]
                if (e-L)*sd>0: ev['盘中刺破当下就追']=sim(A.iloc[j+1:],sd,e,L-sd*0.15*a1h)
                rows.append(ev)
    return pd.DataFrame(rows)

# ---------------- 数据 B：现货 1 小时 2015–2021（只做前一天高低点）----------------
def run_B():
    H=pd.concat([pd.read_parquet(E+f'{y}.parquet',columns=['symbol','time_utc','session','open_adj','high_adj','low_adj','close_adj']) for y in range(2015,2022)])
    H=H[H.symbol.isin(SYM)].rename(columns={'open_adj':'o','high_adj':'h','low_adj':'l','close_adj':'c'})
    H['et']=H.time_utc.dt.tz_convert('America/New_York'); H['d']=H.et.dt.date
    rows=[]
    for s in SYM:
        x=H[H.symbol==s].sort_values('et').reset_index(drop=True)
        pc=x.c.shift(1); tr=np.maximum(x.h-x.l,np.maximum(abs(x.h-pc),abs(x.l-pc))); x['a1h']=tr.rolling(14,min_periods=10).mean()
        R=x[x.session=='regular']
        D=R.groupby('d').agg(h=('h','max'),l=('l','min'),c=('c','last'))
        pcd=D.c.shift(1); trd=np.maximum(D.h-D.l,np.maximum(abs(D.h-pcd),abs(D.l-pcd))); D['atr']=trd.rolling(14,min_periods=10).mean()
        days=list(D.index); g=dict(tuple(x.groupby('d')))
        for k in range(1,len(days)):
            d,pdx=days[k],days[k-1]
            atrD=D.atr[pdx]
            if np.isnan(atrD): continue
            prev=g[pdx]; cur=g[d]
            W=pd.concat([prev[prev.session=='post'],cur[cur.session=='pre']])   # 前一天盘后 + 当天盘前
            A=cur[cur.session=='regular'].reset_index(drop=True)
            if len(A)<6 or len(W)<3: continue
            a1h=prev[prev.session=='regular'].a1h.iloc[-1]
            mon=pd.Timestamp(d).weekday()==0 or (pd.Timestamp(d)-pd.Timestamp(pdx)).days>1
            for name,L,sd in [('前一天低点',D.l[pdx],-1),('前一天高点',D.h[pdx],+1)]:
                ev=dict(票=s,日=str(d),周一=mon,位置=name)
                over=(W.h-L) if sd==1 else (L-W.l)
                if over.max()>=0.05*a1h:
                    if over.max()>0.6*atrD: ev['类']='盘前刺破太深(当真破)'; rows.append(ev); continue
                    ev['类']='盘前刺破'
                    i0=np.where(over.values>=0.05*a1h)[0][0]
                    ext=W.l.iloc[i0:].min() if sd==-1 else W.h.iloc[i0:].max()
                    ev['开盘还在外面']=(A.o.iloc[0]-L)*sd>0
                    ev['10点回到里面']=(A.c.iloc[0]-L)*(-sd)>0       # 1 小时线：第一根常规 K 线（9:30–10:30）收线代替 10:00
                    ev['收盘回到里面']=(A.c.iloc[-1]-L)*(-sd)>0
                    ev.update(classify_and_trade(A,sd,L,a1h,ext,0,A.iloc[1:]))
                    e=W.c.iloc[i0]; rest=pd.concat([W.iloc[i0+1:],A])
                    if (e-L)*sd>0: ev['盘前刺破当下就追']=sim(rest,sd,e,L-sd*0.15*a1h)
                    if ev['开盘还在外面']: ev['9点30就反着做']=sim(A,-sd,A.o.iloc[0],ext+sd*0.15*a1h)
                    rows.append(ev); continue
                # 对照：常规时段第 3~5 根（11:30–14:30 开始的）才第一次刺破
                ov=(A.h-L) if sd==1 else (L-A.l)
                if ov.iloc[:2].max()>=0.05*a1h: continue
                h2=[i for i in range(2,min(5,len(A)-1)) if ov.iloc[i]>=0.05*a1h]
                if not h2: continue
                j=h2[0]
                if ov.iloc[j:].max()>0.6*atrD: continue
                ev['类']='盘中刺破(对照)'
                ext=A.l.iloc[j] if sd==-1 else A.h.iloc[j]
                ev['30分钟后回到里面']=(A.c.iloc[j]-L)*(-sd)>0      # 1 小时线：刺破那根收线
                ev['收盘回到里面']=(A.c.iloc[-1]-L)*(-sd)>0
                sub=A.iloc[j:].reset_index(drop=True)
                ev.update(classify_and_trade(sub,sd,L,a1h,ext,0,sub.iloc[1:]))
                e=A.c.iloc[j]
                if (e-L)*sd>0: ev['盘中刺破当下就追']=sim(A.iloc[j+1:],sd,e,L-sd*0.15*a1h)
                rows.append(ev)
    return pd.DataFrame(rows)

def boot_ci(df,col,n=1000,seed=1):
    z=df.dropna(subset=[col]);
    if len(z)<5: return '样本太少'
    wk=pd.to_datetime(z['日']).dt.to_period('W'); groups=[g[col].values for _,g in z.groupby(wk)]
    rng=np.random.default_rng(seed); m=[]
    for _ in range(n):
        pick=rng.integers(0,len(groups),len(groups)); v=np.concatenate([groups[i] for i in pick]); m.append(v.mean())
    q=np.percentile(m,[2.5,97.5]); return f'{q[0]:+.2f}~{q[1]:+.2f}'

def report(df,tag):
    say(f'\n================ {tag} ================')
    say('事件数：',df['类'].value_counts().to_dict())
    pre=df[df['类']=='盘前刺破']; ctl=df[df['类']=='盘中刺破(对照)']
    def rate(z,col):
        z=z.dropna(subset=[col]); v=z[col].astype(float); return f"{v.mean()*100:.0f}%（{int(v.sum())}/{len(z)}）" if len(z) else '—'
    for lab,z in [('全部',None),('周一',True),('周二到周五',False)]:
        p=pre if z is None else pre[pre['周一']==z]; c=ctl if z is None else ctl[ctl['周一']==z]
        say(f'[{lab}] 盘前刺破 {len(p)} 次（{p["日"].nunique()} 个交易日）；10 点收线回到里面 {rate(p,"10点回到里面")}；收盘回到里面 {rate(p,"收盘回到里面")}')
        say(f'[{lab}] 盘中刺破(对照) {len(c)} 次；30 分钟后回到里面 {rate(c,"30分钟后回到里面")}；收盘回到里面 {rate(c,"收盘回到里面")}')
        for zz,nm in [(p,'盘前'),(c,'盘中')]:
            st=zz['状态'].value_counts().to_dict() if len(zz) else {}
            say(f'    {nm}：确认时 收回/真破/贴线 = {st.get("收回",0)}/{st.get("真破",0)}/{st.get("贴线",0)}')
        for col in ['盘前刺破当下就追','9点30就反着做','等确认后顺着收回做','等确认后顺着破位做']:
            v=p[col].dropna() if col in p else pd.Series(dtype=float)
            if len(v): say(f'    盘前·{col}：{len(v)} 笔，平均 {v.mean():+.2f}R，赚的占 {(v>0).mean()*100:.0f}%，周为块重抽 95% 区间 {boot_ci(p,col)}')
        for col in ['盘中刺破当下就追','等确认后顺着收回做','等确认后顺着破位做']:
            v=c[col].dropna() if col in c else pd.Series(dtype=float)
            if len(v): say(f'    盘中·{col}：{len(v)} 笔，平均 {v.mean():+.2f}R，赚的占 {(v>0).mean()*100:.0f}%，周为块重抽 95% 区间 {boot_ci(c,col)}')
    if '位置' in pre:
        say('按位置（盘前刺破，10 点回到里面 / 收盘回到里面 / 等确认后顺着收回做 平均R）：')
        for nm,z in pre.groupby('位置'):
            v=z['等确认后顺着收回做'].dropna() if '等确认后顺着收回做' in z else pd.Series(dtype=float)
            say(f'    {nm}: {len(z)} 次，{rate(z,"10点回到里面")}，{rate(z,"收盘回到里面")}，收回做 {len(v)} 笔 {v.mean():+.2f}R' if len(v) else f'    {nm}: {len(z)} 次，{rate(z,"10点回到里面")}，{rate(z,"收盘回到里面")}')
    say('按票：'+'；'.join(f"{k} 盘前 {len(z)} 次 10点回到里面 {rate(z,'10点回到里面')}" for k,z in pre.groupby('票')))

if __name__=='__main__':
    a=run_A(); a.to_csv(OUT+'A_永续_事件.csv',index=False); report(a,'A 永续 5 分钟（2026，Gemini 定义 + 我们的宽松看法）')
    b=run_B(); b.to_csv(OUT+'B_现货_事件.csv',index=False); report(b,'B 现货 1 小时 2015–2021（只做前一天高低点；10:00 用 10:30 收线代替）')
    open(OUT+'结果.txt','w',encoding='utf-8').write('\n'.join(log)+'\n')
