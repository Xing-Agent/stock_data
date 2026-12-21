# 《1249》附：沪深 300 RSI14 < 35 的每一段超卖，逐段列出（开始日、那 20 天沪深 300 跌多少、当天按 R4 挑出的票拿 10 天平均赚亏、同天随机平均、沪深 300 之后 10 天）
import os, sys, numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); __file__=os.path.join(HERE,'七_Gemini追问_A股_1221.py')
src=open(__file__,encoding='utf-8').read().split('段们 = [',1)[0].replace('cache=True','cache=False'); sys.argv=['x']; exec(compile(src,__file__,'exec'))
基=M&np.isfinite(ret20)&~一字跌&~收跌停&(C>ma120)
PICK,W=选(基&超卖[:,None],10,ret20,缩量=True,权="波动")
rng=np.random.default_rng(7); rows=[]; d=0
while d<nd-12:
    if 超卖[d]:
        s=d
        while d<nd and 超卖[d]: d+=1
        e=d-1; p=[j for j in PICK[s] if j>=0]
        def r10(j,a):
            b=min(a+10,nd-1); return C[b,j]/O[a,j]-1 if np.isfinite(O[a,j]) and np.isfinite(C[b,j]) else np.nan
        pr=np.nanmean([r10(j,s+1) for j in p]) if p else np.nan
        cand=np.flatnonzero(基[s]); rr=np.nanmean([r10(j,s+1) for j in rng.choice(cand,min(200,len(cand)),replace=False)]) if len(cand) else np.nan
        rows.append(dict(开始=idx[s].date(),结束=idx[e].date(),持续天=e-s+1,沪深300前20天pct=round((hs[s]/hs[max(s-20,0)]-1)*100,1),
                         挑到几只=len(p),挑的票10天平均pct=round(pr*100,1) if np.isfinite(pr) else None,同天随机10天pct=round(rr*100,1) if np.isfinite(rr) else None,
                         沪深300后10天pct=round((hs[min(s+11,nd-1)]/hs[s+1]-1)*100,1)))
    else: d+=1
t=pd.DataFrame(rows); t=t[t.开始>=pd.Timestamp('2005-01-01').date()]
t.to_csv(os.path.join(HERE,'out_1249','表_超卖段落逐段.csv'),index=False,encoding='utf-8-sig')
print(len(t),'段；有挑到票的',int((t.挑到几只>0).sum())); x=t[t.挑到几只>0]
print('挑的票赢随机的段数',int((x.挑的票10天平均pct>x.同天随机10天pct).sum()),'/',len(x),'；挑的票10天赚钱的段数',int((x.挑的票10天平均pct>0).sum()))
print(x.to_string(index=False))
