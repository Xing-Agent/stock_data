# 998：试《997》待拍板——「周末窄幅横盘，周一（期货）开盘先扫一边再走真方向」（Lin 12-14：美股比较好，用 TQQQ，SOXL 也行）。
# 单进程，只用 pandas / numpy。
# 数据 A：币安美股永续 5 分钟线（TQQQ 2026-06-29 起、SOXL 05-15 起、QQQ 04-06 起，到 2026-12-11），周末有交易，就是 Lin 做的那个东西。
# 数据 B：现货 ETF 1 小时线 2015–2021（含盘前盘后），TQQQ、SOXL、QQQ。美股 2022 以后不读。
# 两套定义并排：
#  Gemini 版（新开对话问的，见《998》第一节）：
#    箱 = 周五 16:00 ET ~ 周日 18:00 ET 的高低；窄 = 箱高 ≤ 0.35 个日 ATR（另看 0.25 / 0.50）；ATR = 常规时段合成日线的 14 日 ATR，到周五为止；
#    窗口 = 周日 18:00~21:00 ET；刺破 = 高点越过上沿 ≥0.05 ATR 且 ≤0.40 ATR（向下对称）；
#    收回 = 刺破那根之后 1~6 根内有收盘回到「上沿 - 0.15×箱高」以内；下一根开盘进场（反向）；止损 = 刺破以来最高点 + 0.05 ATR；
#    成败 = 周一 09:30 ET 以前：先碰箱中轴 / 先碰对面那条边 / 先到 1.5R，还是先打止损。
#    对照：平日（周一到周四）16:00~18:00 箱 → 18:00~21:00 窗口；安慰剂：把「开盘」挪到周日 22:00。
#  我们的定义：箱同上，窄 = ≤ 0.5 个日 ATR；周日 18:00 到周一 16:00 ET 里第一次碰出箱外的那一边（任何幅度）算「先扫的一边」；
#    之后先碰到对面那条边 = 「扫完走另一边」，先往同一边再走出一个箱高 = 「直接走了」；到周一 16:00 都没有 = 没走出来。
#    纯随机游走下这两样大约一半一半，所以拿 50% 当底。对照同样用平日 16:00~18:00 箱。
import numpy as np, pandas as pd, os
OUT='/home/claude/stock_data/手册/998-输出/'; os.makedirs(OUT,exist_ok=True)
P='/home/claude/stock_data/market_ext_1105/币安美股永续_1212/'
E='/home/claude/stock_data/market_ext_1105/ETF和币_1120/小时线_2015起/'
SYM=['TQQQ','SOXL','QQQ']
log=[]
def say(*a):
    s=' '.join(str(x) for x in a); print(s); log.append(s)

def daily_atr(df):
    # df: et, o,h,l,c ；只用常规时段 9:30–16:00（周一到周五）合成日线
    r=df[(df.et.dt.weekday<5)&(df.et.dt.time>=pd.Timestamp('09:30').time())&(df.et.dt.time<pd.Timestamp('16:00').time())]
    D=r.groupby(r.et.dt.date).agg(h=('h','max'),l=('l','min'),c=('c','last'))
    pc=D.c.shift(1); tr=np.maximum(D.h-D.l,np.maximum(abs(D.h-pc),abs(D.l-pc)))
    D['atr']=tr.rolling(14,min_periods=10).mean()   # 截至当天收盘；用的时候取箱子开始那天及以前
    return D.atr

# ---------------- 数据 A：永续 5 分钟 ----------------
def loadA(s):
    x=pd.read_csv(P+s+'/5m.csv.gz',usecols=['open_time','open','high','low','close'])
    x['et']=pd.to_datetime(x.open_time,unit='ms',utc=True).dt.tz_convert('America/New_York')
    return x.rename(columns={'open':'o','high':'h','low':'l','close':'c'})[['et','o','h','l','c']].reset_index(drop=True)

def gemini_event(x,atr,b0,b1,w1,end,narrow):
    """b0~b1 箱，b1~w1 窗口，end 截止。返回 dict 或 None"""
    B=x[(x.et>=b0)&(x.et<b1)]
    if len(B)<12 or atr is None or np.isnan(atr): return None
    H,L=B.h.max(),B.l.min(); W=H-L
    ev=dict(t=b1,W_atr=W/atr)
    if W>narrow*atr: ev['narrow']=False; return ev
    ev['narrow']=True
    A=x[(x.et>=b1)&(x.et<end)].reset_index(drop=True)
    if len(A)==0: return ev
    win=A.et<w1
    side=None
    for i in np.where(win)[0]:
        up=A.h[i]-H; dn=L-A.l[i]
        if up>=0.05*atr or dn>=0.05*atr:
            side='up' if up>=dn else 'dn'; t0=i; break
    if side is None: ev['sweep']='无'; return ev
    over=(A.h[t0]-H) if side=='up' else (L-A.l[t0])
    ev['side']=side
    if over>0.40*atr: ev['sweep']='太大(当真突破)'; return ev
    ev['sweep']='有'
    rec=None; ext=A.h[t0] if side=='up' else A.l[t0]
    for k in range(1,7):
        j=t0+k
        if j>=len(A): break
        ext=max(ext,A.h[j]) if side=='up' else min(ext,A.l[j])
        if (side=='up' and A.c[j]<=H-0.15*W) or (side=='dn' and A.c[j]>=L+0.15*W): rec=j; break
    if rec is None or rec+1>=len(A): ev['reclaim']=False; return ev
    ev['reclaim']=True
    e=rec+1; px=A.o[e]
    if side=='up':
        sl=ext+0.05*atr; R=sl-px; mid=L+0.5*W; opp=L; tp=px-1.5*R
    else:
        sl=ext-0.05*atr; R=px-sl; mid=L+0.5*W; opp=H; tp=px+1.5*R
    if R<=0: ev['reclaim']=False; return ev
    res={'mid':'没到','opp':'没到','r15':'没到'}
    for j in range(e,len(A)):
        hit_sl=(A.h[j]>=sl) if side=='up' else (A.l[j]<=sl)
        for key,lv in (('mid',mid),('opp',opp),('r15',tp)):
            if res[key]!='没到': continue
            hit=(A.l[j]<=lv) if side=='up' else (A.h[j]>=lv)
            if hit_sl: res[key]='止损'          # 同一根两样都碰到，算止损（保守）
            elif hit: res[key]='到了'
        if hit_sl: break
    # 收盘时的盈亏（R），止损按 -1
    if hit_sl: pnl=-1.0
    else:
        last=A.c.iloc[-1]; pnl=((px-last) if side=='up' else (last-px))/R
    ev.update(res); ev['pnl_R']=pnl if res['r15']!='到了' else 1.5
    return ev

def ours_event(x,atr,b0,b1,end,narrow=0.5):
    B=x[(x.et>=b0)&(x.et<b1)]
    if len(B)<12 or np.isnan(atr): return None
    H,L=B.h.max(),B.l.min(); W=H-L
    if W>narrow*atr or W<=0: return dict(t=b1,narrow=False)
    A=x[(x.et>=b1)&(x.et<end)].reset_index(drop=True)
    side=None
    for i in range(len(A)):
        if A.h[i]>H or A.l[i]<L:
            # 同一根两边都碰：按离开盘价近的一边算先碰（拿不准，记下来）
            if A.h[i]>H and A.l[i]<L: side='both'; break
            side='up' if A.h[i]>H else 'dn'; t0=i; break
    if side is None: return dict(t=b1,narrow=True,out='没出箱')
    if side=='both': return dict(t=b1,narrow=True,out='一根两边都碰')
    for j in range(t0,len(A)):
        if side=='up':
            rev=A.l[j]<=L; cont=A.h[j]>=H+W
        else:
            rev=A.h[j]>=H; cont=A.l[j]<=L-W
        if rev and cont: return dict(t=b1,narrow=True,side=side,out='同一根两样都碰')
        if rev: return dict(t=b1,narrow=True,side=side,out='扫完走另一边')
        if cont: return dict(t=b1,narrow=True,side=side,out='直接走了')
    return dict(t=b1,narrow=True,side=side,out='没走出来')

def runA():
    rows=[]
    for s in SYM:
        x=loadA(s); atr=daily_atr(x)
        days=pd.date_range(x.et.min().normalize(),x.et.max().normalize(),freq='D',tz='America/New_York')
        first=x.et.min()+pd.Timedelta(days=14)   # 上线头两周不算（Gemini 提醒的早期插针，也凑够 ATR）
        for d in days:
            wd=d.weekday()
            def A_(dd):
                k=pd.Timestamp(dd).date(); a=atr[atr.index<=k]; return a.iloc[-1] if len(a) else np.nan
            if wd==4:   # 周五 → 周末
                b0=d+pd.Timedelta(hours=16); b1=d+pd.Timedelta(days=2,hours=18)
                groups=[('周末',b0,b1),('周末-安慰剂22点',b0,b1+pd.Timedelta(hours=4))]
                monopen=d+pd.Timedelta(days=3,hours=9,minutes=30); monclose=d+pd.Timedelta(days=3,hours=16)
            elif wd in (0,1,2,3):  # 平日对照：当天 16:00~18:00 箱 → 18:00 起
                b0=d+pd.Timedelta(hours=16); b1=d+pd.Timedelta(hours=18)
                groups=[('平日',b0,b1)]
                monopen=d+pd.Timedelta(days=1,hours=9,minutes=30); monclose=d+pd.Timedelta(days=1,hours=16)
            else: continue
            if b0<first or monclose>x.et.max(): continue
            a=A_(d)
            for g,bb0,bb1 in groups:
                for nar in (0.25,0.35,0.50):
                    ev=gemini_event(x,a,bb0,bb1,bb1+pd.Timedelta(hours=3),monopen,nar)
                    if ev: ev.update(sym=s,grp=g,defn='Gemini',nar=nar); rows.append(ev)
                ev=ours_event(x,a,bb0,bb1,monclose)
                if ev: ev.update(sym=s,grp=g,defn='我们',nar=0.5); rows.append(ev)
    return pd.DataFrame(rows)

# ---------------- 数据 B：现货 1 小时 2015–2021 ----------------
def loadB():
    H=pd.concat([pd.read_parquet(E+f'{y}.parquet',columns=['symbol','time_utc','session','open_adj','high_adj','low_adj','close_adj']) for y in range(2015,2022)])
    H=H[H.symbol.isin(SYM)].rename(columns={'open_adj':'o','high_adj':'h','low_adj':'l','close_adj':'c'})
    H['et']=H.time_utc.dt.tz_convert('America/New_York')
    return H

def gemini_B(x,atr,H_,L_,A,narrow,win_bars,end_idx=None):
    """A: 窗口及之后到截止的小时线（已切好）；1 小时线上：刺破那根本身收回或下一根收回都算（6 根 5 分钟 = 半根小时线）。"""
    W=H_-L_
    if W<=0 or np.isnan(atr): return None
    ev=dict(W_atr=W/atr)
    if W>narrow*atr: ev['narrow']=False; return ev
    ev['narrow']=True
    if len(A)==0: return ev
    o0=A.o.iloc[0]
    if o0>H_+0.05*atr or o0<L_-0.05*atr: ev['sweep']='跳空在箱外'; return ev
    A=A.reset_index(drop=True); side=None
    for i in range(min(win_bars,len(A))):
        up=A.h[i]-H_; dn=L_-A.l[i]
        if up>=0.05*atr or dn>=0.05*atr: side='up' if up>=dn else 'dn'; t0=i; break
    if side is None: ev['sweep']='无'; return ev
    over=(A.h[t0]-H_) if side=='up' else (L_-A.l[t0])
    ev['side']=side
    if over>0.40*atr: ev['sweep']='太大(当真突破)'; return ev
    ev['sweep']='有'; rec=None; ext=A.h[t0] if side=='up' else A.l[t0]
    for k in (0,1):
        j=t0+k
        if j>=len(A): break
        ext=max(ext,A.h[j]) if side=='up' else min(ext,A.l[j])
        if (side=='up' and A.c[j]<=H_-0.15*W) or (side=='dn' and A.c[j]>=L_+0.15*W): rec=j; break
    if rec is None or rec+1>=len(A): ev['reclaim']=False; return ev
    ev['reclaim']=True; e=rec+1; px=A.o[e]
    if side=='up': sl=ext+0.05*atr; R=sl-px; mid=L_+0.5*W; opp=L_; tp=px-1.5*R
    else: sl=ext-0.05*atr; R=px-sl; mid=L_+0.5*W; opp=H_; tp=px+1.5*R
    if R<=0: ev['reclaim']=False; return ev
    res={'mid':'没到','opp':'没到','r15':'没到'}; hit_sl=False
    for j in range(e,len(A)):
        hit_sl=(A.h[j]>=sl) if side=='up' else (A.l[j]<=sl)
        for key,lv in (('mid',mid),('opp',opp),('r15',tp)):
            if res[key]!='没到': continue
            hit=(A.l[j]<=lv) if side=='up' else (A.h[j]>=lv)
            if hit_sl: res[key]='止损'
            elif hit: res[key]='到了'
        if hit_sl: break
    pnl=-1.0 if hit_sl else (((px-A.c.iloc[-1]) if side=='up' else (A.c.iloc[-1]-px))/R)
    ev.update(res); ev['pnl_R']=1.5 if res['r15']=='到了' else pnl
    return ev

def ours_B(atr,H_,L_,A,narrow=0.6):
    W=H_-L_
    if W<=0 or np.isnan(atr) or W>narrow*atr: return dict(narrow=False)
    A=A.reset_index(drop=True); side=None
    if len(A)==0: return None
    o0=A.o.iloc[0]
    if o0>H_ or o0<L_: return dict(narrow=True,out='跳空在箱外')
    for i in range(len(A)):
        if A.h[i]>H_ and A.l[i]<L_: return dict(narrow=True,out='一根两边都碰')
        if A.h[i]>H_ or A.l[i]<L_: side='up' if A.h[i]>H_ else 'dn'; t0=i; break
    if side is None: return dict(narrow=True,out='没出箱')
    for j in range(t0,len(A)):
        if side=='up': rev=A.l[j]<=L_; cont=A.h[j]>=H_+W
        else: rev=A.h[j]>=H_; cont=A.l[j]<=L_-W
        if rev and cont: return dict(narrow=True,side=side,out='同一根两样都碰')
        if rev: return dict(narrow=True,side=side,out='扫完走另一边')
        if cont: return dict(narrow=True,side=side,out='直接走了')
    return dict(narrow=True,side=side,out='没走出来')

def runB():
    HB=loadB(); rows=[]
    for s in SYM:
        x=HB[HB.symbol==s].sort_values('et').reset_index(drop=True)
        atr=daily_atr(x)
        x['d']=x.et.dt.date; x['tm']=x.et.dt.hour*100+x.et.dt.minute
        days=sorted(x.d.unique())
        byd={d:g for d,g in x.groupby('d')}
        for i in range(1,len(days)):
            d=days[i]; p=days[i-1]
            gap=(pd.Timestamp(d)-pd.Timestamp(p)).days
            wd=pd.Timestamp(d).weekday()
            grp='周一(周末后)' if (wd==0 and gap==3) else ('平日' if gap==1 else None)
            if grp is None: continue
            a=atr.get(p,np.nan); today=byd[d]; prev=byd[p]
            reg=today[(today.tm>=930)&(today.tm<1600)]
            if len(reg)<5: continue
            # B1：当天盘前 4:00~9:30 箱 → 9:30 常规开盘，窗口前两根（9:30、10:30），截止当天 16:00
            pre=today[today.tm<930]
            if len(pre)>=3:
                for nar in (0.25,0.40):
                    ev=gemini_B(x,a,pre.h.max(),pre.l.min(),reg,nar,2)
                    if ev: ev.update(sym=s,grp=grp,defn='Gemini-B1盘前箱',nar=nar,t=d); rows.append(ev)
            # B2：前一天 12:00~20:00（常规最后 4 小时 + 盘后）箱 → 当天从第一根开始（盘前起），窗口到 10:30，截止当天 16:00
            bx=prev[prev.tm>=1200]
            day=today[today.tm<1600]
            if len(bx)>=4 and len(day)>0:
                win=int(((day.tm<1130)).sum())
                for nar in (0.40,):
                    ev=gemini_B(x,a,bx.h.max(),bx.l.min(),day,nar,win)
                    if ev: ev.update(sym=s,grp=grp,defn='Gemini-B2前日尾盘箱',nar=nar,t=d); rows.append(ev)
            # 我们：前一天常规时段的高低当箱（≤0.6 ATR），当天常规时段第一次碰出哪边 → 先碰对面还是先同向再走一个箱高，截止当天 16:00
            preg=prev[(prev.tm>=930)&(prev.tm<1600)]
            if len(preg)>=5:
                ev=ours_B(a,preg.h.max(),preg.l.min(),reg)
                if ev: ev.update(sym=s,grp=grp,defn='我们-前日常规箱',nar=0.6,t=d); rows.append(ev)
    return pd.DataFrame(rows)

def pct(a,b): return f'{100*a/b:.0f}%（{a}/{b}）' if b else '—'

def report_gem(df,title):
    say(f'\n### {title}')
    for (g,nar),z in df.groupby(['grp','nar']):
        n=len(z); nn=z[z.narrow==True]; sw=nn[nn.get('sweep')=='有'] if 'sweep' in nn else nn.iloc[0:0]
        rc=sw[sw.reclaim==True] if len(sw) else sw
        line=f'{g} 窄≤{nar}ATR：箱子 {n} 个，窄的 {pct(len(nn),n)}；窄里有效刺破 {pct(len(sw),len(nn))}'
        if len(nn): line+=f'（太大当真突破 {int((nn.get("sweep")=="太大(当真突破)").sum())}，跳空 {int((nn.get("sweep")=="跳空在箱外").sum())}）'
        line+=f'；刺破后收回 {pct(len(rc),len(sw))}'
        if len(rc):
            for k,nm in (('mid','先到中轨'),('opp','先到对面边'),('r15','先到1.5R')):
                line+=f'；{nm} {pct(int((rc[k]=="到了").sum()),len(rc))}'
            line+=f'；平均每笔 {rc.pnl_R.mean():+.2f}R'
            for sd,nm in (('dn','向下扫(做多)'),('up','向上扫(做空)')):
                q=rc[rc.side==sd]
                if len(q): line+=f'；{nm} {len(q)} 笔 1.5R {pct(int((q.r15=="到了").sum()),len(q))} 平均 {q.pnl_R.mean():+.2f}R'
        say(line)

def report_ours(df,title):
    say(f'\n### {title}')
    for g,z in df.groupby('grp'):
        nn=z[z.narrow==True]; o=nn.out.value_counts()
        rev=int(o.get('扫完走另一边',0)); cont=int(o.get('直接走了',0))
        say(f'{g}：箱子 {len(z)} 个，窄的 {pct(len(nn),len(z))}；窄里 '+'，'.join(f'{k} {v}' for k,v in o.items())+f'；扫完走另一边 / (走另一边+直接走了) = {pct(rev,rev+cont)}')
        for sd,nm in (('dn','先向下扫'),('up','先向上扫')):
            q=nn[nn.get('side')==sd]; r=int((q.out=='扫完走另一边').sum()); c=int((q.out=='直接走了').sum())
            say(f'    {nm}：扫完走另一边 {pct(r,r+c)}')

if __name__=='__main__':
    A=runA(); A.to_csv(OUT+'A_永续_事件.csv',index=False)
    say('## 数据 A：币安美股永续 5 分钟（TQQQ、SOXL、QQQ 合计；上线头两周不算）')
    report_gem(A[A.defn=='Gemini'],'Gemini 版（周五 16:00~周日 18:00 箱，窗口 18:00~21:00，截止周一 9:30）')
    for s in SYM: report_gem(A[(A.defn=='Gemini')&(A.sym==s)&(A.nar==0.5)],f'Gemini 版 单只 {s}（窄≤0.5）')
    report_ours(A[A.defn=='我们'],'我们的定义（窄≤0.5ATR，截止周一 16:00）')
    for s in SYM: report_ours(A[(A.defn=='我们')&(A.sym==s)],f'我们的定义 单只 {s}')
    B=runB(); B.to_csv(OUT+'B_现货_事件.csv',index=False)
    say('\n## 数据 B：现货 1 小时 2015–2021（TQQQ、SOXL、QQQ 合计）')
    report_gem(B[B.defn=='Gemini-B1盘前箱'],'Gemini B1：当天盘前箱 → 9:30 开盘（1 小时线，刺破那根或下一根收回）')
    report_gem(B[B.defn=='Gemini-B2前日尾盘箱'],'Gemini B2：前一天 12:00~20:00 箱 → 当天盘前起、窗口到 11:30')
    report_ours(B[B.defn=='我们-前日常规箱'],'我们的定义：前一天常规时段箱（≤0.6ATR）→ 当天常规时段')
    for s in SYM: report_ours(B[(B.defn=='我们-前日常规箱')&(B.sym==s)],f'我们的定义 单只 {s}')
    for y in range(2015,2022):
        z=B[(B.defn=='我们-前日常规箱')]; z=z[pd.to_datetime(z.t).dt.year==y]
        for g in ('周一(周末后)','平日'):
            q=z[(z.grp==g)&(z.narrow==True)]; r=int((q.out=='扫完走另一边').sum()); c=int((q.out=='直接走了').sum())
            log.append(f'  {y} {g}：扫完走另一边 {pct(r,r+c)}')
    print('\n'.join(log[-14:]))
    open(OUT+'结果.txt','w').write('\n'.join(log)+'\n')
