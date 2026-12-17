# 1307 补：换参数、分开看每只，主结果稳不稳；Gemini 的定义放宽后再数一遍。
import importlib.util, numpy as np, pandas as pd
sp=importlib.util.spec_from_file_location('m','/home/claude/stock_data/手册/1307-脚本.py'); m=importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
m.say=lambda *a:None; out=[]
def p(*a): s=' '.join(map(str,a)); print(s); out.append(s)
P={s:m.prep(s,'1h') for s in('TQQQ','SOXL','QQQ','SMH')}
for s in P: P[s]['e20']=P[s].dn20.eq(True)
rk=lambda a,b:pd.Series(a.values).rank().corr(pd.Series(b.values).rank())
def line(lab,syms,par,reg,N=30,key='over',kind='L'):
    X=[]
    for s in syms:
        o=m.outcome(P[s],m.events(P[s],kind,reg=reg,unit='datr',**par),N)
        if len(o): X.append(o)
    if not X: p(lab,'0 次'); return
    x=pd.concat(X,ignore_index=True)
    if len(x)<15: p(f'{lab}: 只有 {len(x)} 次'); return
    q=x[key].quantile([1/3,2/3]).values; a=x[x[key]<=q[0]]; b=x[x[key]>q[1]]
    # 打乱 2000 次看相关有多容易碰巧
    r=rk(x[key],x.end); g=np.random.default_rng(1); pv=np.mean([abs(pd.Series(g.permutation(x[key].rank().values)).corr(x.end.rank()))>=abs(r) for _ in range(1000)])
    p(f'{lab}: {len(x)}次 | 到期跌幅 短{a.end.mean():+.2f} 长{b.end.mean():+.2f} 相关{r:+.2f}(碰巧的机会{pv*100:.0f}%) | 先到箱底 短{a.box.mean()*100:.0f}% 长{b.box.mean()*100:.0f}% | 每笔 短{a.R.mean():+.2f}R 长{b.R.mean():+.2f}R({m.ci(b.R,b.d)})')
B=dict(win=35,excl=3,wmin=2.0,tmin=0,pmin=.05,pmax=99,back=3,wickrng=0,wickatr=0,vol=0)
for syms in(['TQQQ','SOXL'],['QQQ','SMH']):
    p('\n####','+'.join(syms))
    for k,reg in(('日线50日线下','regL'),('日线20日线下','e20'),('50日线下且小时均线空头','regG')): line(f'大势={k}',syms,B,reg)
    for w in(14,21,60,90): line(f'箱体看 {w} 根',syms,{**B,'win':w},'regL')
    for w in(1.5,2.5,3): line(f'箱宽≥{w}ATR',syms,{**B,'wmin':w},'regL')
    for b in(1,2,5): line(f'{b} 根内收回',syms,{**B,'back':b},'regL')
    for N in(7,15,50,70): line(f'往后 {N} 根',syms,B,'regL',N)
    for s in syms: line(f'只看 {s}',[s],B,'regL')
    line('放量1.5倍',syms,{**B,'vol':1.5},'regL')
    g=dict(win=60,excl=5,wmin=2.0,tmin=0,pmin=.30,pmax=2.5,back=3,wickrng=0,wickatr=0,vol=0)
    line('Gemini 定义放宽（去掉碰两次、影线、放量）按刺出',syms,g,'regL'); line('同上 按上影线',syms,g,'regL',key='wick')
    line('Gemini 影线占半根、放量留着，去掉碰两次',syms,{**g,'wickrng':.5,'wickatr':.6,'vol':1.5},'regL',key='wick')
open(m.OUT+'稳不稳.txt','w').write('\n'.join(out))
