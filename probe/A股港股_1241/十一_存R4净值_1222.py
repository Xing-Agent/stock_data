# 存「超卖才开」(R4) 全时段每段的每天净值，给《1249》合账户用。逻辑和《1247》七_ 一样，直接复用七_ 的前半段。
import os, sys, numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); __file__=os.path.join(HERE,'七_Gemini追问_A股_1221.py')
src=open(__file__,encoding='utf-8').read().split('段们 = [',1)[0].replace('cache=True','cache=False'); sys.argv=['x']; exec(compile(src,__file__,'exec'))
基=M&np.isfinite(ret20)&~一字跌&~收跌停&(C>ma120)
PICK,W=选(基&超卖[:,None],10,ret20,缩量=True,权="波动")
out={}
for 段,a,b in [("一","2005-01-04","2014-12-31"),("二","2015-01-05","2024-12-31"),("近","2025-01-02","2026-12-16")]:
    d0=int(idx.searchsorted(pd.Timestamp(a))); d1=int(idx.searchsorted(pd.Timestamp(b),side="right"))-1
    eq,_,_=跑(O,C,ATR,一字涨,一字跌,PICK,W,d0,d1,5,10,3.0,FEE,税买,税卖); out[段]=eq
np.savez(os.path.join(HERE,"R4净值.npz"),**out); print("DONE")
