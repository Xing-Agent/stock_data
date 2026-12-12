# 296：试《295》待拍板两条（Lin 12-12 回「好的，没问题」= 照倾向办）。单进程，只用 pandas / numpy。
# 一、一大段涨（或跌）的 0.618 回撤位，第一次被碰到：直接收破 / 先反抽再破 / 守住，各占多少；拿 0.382、0.5 当对照。
#     一大段 = 之字形（反向走过 6 个 ATR 才算转向）里长度不少于 10 个 ATR 的一段，这样碰到 0.618 时这段的顶（底）一定已经确认，不偷看。
#     碰到那根算起 40 根内：
#       直接破 = 先收在位置外面 0.25 个 ATR，之前没反抽过 1 个 ATR；
#       先反抽再破 = 先反抽（最高到位置上面 1 个 ATR 以上），之后再收破；
#       守住 = 40 根内没收破。
#     另记：碰到以后，是先往回弹 1.5 个 ATR，还是先再往前走 1.5 个 ATR（看「到 0.618 先平一半」值不值）。
# 二、一段急跌（30 根内从最高跌了 4 个 ATR 以上）之后的第一次反弹：
#     从最低点起，几根收盘回到最低点上面 1.5 个 ATR：3 根以内 = 直线拉；8 根以上而且低点在抬高 = 慢慢盘；其余 = 其他。
#     之后 40 根里有没有跌破那个最低点（创新低）。急涨之后的回落把价格翻过来用同一套算。
# 数据、时间段同《290》《292》：1 小时线 ETF（QQQ SPY DIA IWM SMH）2015–2021 常规时段，币（BTC ETH）2017–2026；日线 ETF 2004–2021、币 2017–2026。
import sys, numpy as np, pandas as pd
sys.path.insert(0,'/home/claude/stock_data/手册')
import importlib.util
spec=importlib.util.spec_from_file_location('s292','/home/claude/stock_data/手册/292-脚本.py')
# 只借 292 的取数函数，不跑它的主程序
src=open('/home/claude/stock_data/手册/292-脚本.py',encoding='utf-8').read()
src=src.split('\nhour=[')[0]
g={}; exec(compile(src,'292','exec'),g)
etf_day,coin_day,etf_hour,coin_hour,flip=g['etf_day'],g['coin_day'],g['etf_hour'],g['coin_hour'],g['flip']

def atr_of(x):
    h=x.h.values; l=x.l.values; c=x.c.values
    pc=np.r_[c[0],c[:-1]]
    return pd.Series(np.maximum(h-l,np.maximum(abs(h-pc),abs(l-pc)))).rolling(14).mean().values

def zigzag(x,atr,thr=6.0):
    h=x.h.values; l=x.l.values; n=len(x)
    piv=[]; mode=0; hi=lo=None; hi_i=lo_i=0
    for j in range(n):
        a=atr[j]
        if np.isnan(a): continue
        if mode==0:
            hi,hi_i,lo,lo_i=h[j],j,l[j],j; mode=2; continue
        if h[j]>hi: hi,hi_i=h[j],j
        if l[j]<lo: lo,lo_i=l[j],j
        if mode==2:  # 还没定方向
            if hi-l[j]>=thr*a and hi_i<j: piv.append(('H',hi_i,hi)); mode=-1; lo,lo_i=l[j],j
            elif h[j]-lo>=thr*a and lo_i<j: piv.append(('L',lo_i,lo)); mode=1; hi,hi_i=h[j],j
        elif mode==1:   # 在涨，等顶
            if hi-l[j]>=thr*a: piv.append(('H',hi_i,hi)); mode=-1; lo,lo_i=l[j],j
        elif mode==-1:
            if h[j]-lo>=thr*a: piv.append(('L',lo_i,lo)); mode=1; hi,hi_i=h[j],j
    return piv

def fib_events(x,lv):
    atr=atr_of(x); h=x.h.values; l=x.l.values; c=x.c.values; n=len(x)
    piv=zigzag(x,atr); out=[]
    for k in range(1,len(piv)):
        (t0,i0,p0),(t1,i1,p1)=piv[k-1],piv[k]
        if not(t0=='L' and t1=='H'): continue
        a0=atr[i1]; S=p1-p0
        if S<10*a0: continue
        P=p1-lv*S
        for j in range(i1+1,min(n,i1+400)):
            if h[j]>p1: break
            if l[j]<=P:
                a=atr[j]; res='守住'; bounced=False; first=None
                for m in range(j,min(n,j+41)):
                    if m>j and h[m]>=P+1.0*a: bounced=True
                    if c[m]<P-0.25*a: res='先反抽再破' if bounced else '直接破'; break
                for m in range(j+1,min(n,j+41)):
                    up=h[m]>=P+1.5*a; dn=l[m]<=P-1.5*a
                    if up and dn: first='同一根'; break
                    if up: first='先弹'; break
                    if dn: first='先往前走'; break
                out.append(dict(res=res,first=first or '都没到'))
                break
    return out

def drop_events(x):
    atr=atr_of(x); h=x.h.values; l=x.l.values; c=x.c.values; n=len(x); out=[]
    j=30
    while j<n-41:
        a=atr[j]
        if np.isnan(a): j+=1; continue
        w0=j-30; hi_i=w0+int(np.argmax(h[w0:j+1])); lo_i=hi_i+int(np.argmin(l[hi_i:j+1])); lo=l[lo_i]
        al=atr[lo_i]
        if h[hi_i]-lo>=4*al and lo_i<j and c[j]>=lo+1.5*al and (c[lo_i:j]<lo+1.5*al).all():
            bars=j-lo_i
            lows=l[lo_i:j+1]
            grind=bars>=8 and lows[-1]>lows[len(lows)//2]>=lo
            style='直线拉' if bars<=3 else ('慢慢盘' if grind else '其他')
            newlow=bool((l[j+1:j+41]<lo).any())
            out.append(dict(style=style,newlow=newlow,bars=bars))
            j+=20; continue
        j+=1
    return out

def load():
    hour=[(t,'ETF 1小时',etf_hour(t)) for t in ('QQQ','SPY','DIA','IWM','SMH')]+[(t,'币 1小时',coin_hour(t)) for t in ('BTC','ETH')]
    day=[(t,'ETF 日线',etf_day(t)) for t in ('QQQ','SPY','DIA','IWM','SMH')]+[(t,'币 日线',coin_day(t)) for t in ('BTC','ETH')]
    return hour+day

def pct(d,k,v):
    s=[e for e in d if e[k]==v]; return len(s)
def main():
    data=load(); lines=[]
    P=lines.append
    P('一、第一次碰到一大段的回撤位（涨的回撤 + 跌的反弹合在一起；括号里是次数）')
    for grp in ('ETF 1小时','币 1小时','ETF 日线','币 日线'):
        for lv in (0.382,0.5,0.618):
            ev=[]
            for t,gname,x in data:
                if gname!=grp: continue
                ev+=fib_events(x,lv)+fib_events(flip(x),lv)
            N=len(ev)
            if N==0: continue
            r={k:sum(e['res']==k for e in ev) for k in ('直接破','先反抽再破','守住')}
            f={k:sum(e['first']==k for e in ev) for k in ('先弹','先往前走','同一根','都没到')}
            P(f'{grp} {lv}: 共 {N} 次｜直接破 {r["直接破"]/N:.0%}，先反抽再破 {r["先反抽再破"]/N:.0%}，40 根内守住 {r["守住"]/N:.0%}｜碰到后先弹 1.5ATR {f["先弹"]/N:.0%}，先再往前走 1.5ATR {f["先往前走"]/N:.0%}')
    P('')
    P('二、急跌后的第一次反弹：直线拉 / 慢慢盘 → 之后 40 根创新低的比例（括号里是次数）')
    for grp in ('ETF 1小时','币 1小时','ETF 日线','币 日线'):
        for side,fx in (('急跌后反弹',lambda x:x),('急涨后回落（翻过来）',flip)):
            ev=[]
            for t,gname,x in data:
                if gname==grp: ev+=drop_events(fx(x))
            row=[]
            for s in ('直线拉','其他','慢慢盘'):
                e=[v for v in ev if v['style']==s]
                row.append(f'{s} {np.mean([v["newlow"] for v in e]):.0%}（{len(e)}）' if e else f'{s} -（0）')
            P(f'{grp} {side}: '+'，'.join(row))
    txt='\n'.join(lines); print(txt)
    import os; os.makedirs('/home/claude/stock_data/手册/296-输出',exist_ok=True)
    open('/home/claude/stock_data/手册/296-输出/结果.txt','w',encoding='utf-8').write(txt+'\n')
main()
