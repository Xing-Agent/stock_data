"""《1145》Gemini 持仓中滚动规则：累计已付资金费 > 0.5R 且当时浮盈 < 2R → 提醒平半；浮盈 > 3R 不动。
把实扣超过 0.5R 的单子逐笔列出来：哪天越线、那时浮盈多少 R、照规则平半之后这笔少赚 / 多赚多少。"""
import importlib.util, pandas as pd, numpy as np
spec = importlib.util.spec_from_file_location('p1', 'probe/永续_1209/跑_1209.py'); p1 = importlib.util.module_from_spec(spec); spec.loader.exec_module(p1)
x = pd.read_csv('probe/永续_1209/out/逐笔.csv'); x['t_in']=pd.to_datetime(x.t_in,utc=True); x['t_out']=pd.to_datetime(x.t_out,utc=True)
rows=[]
for sym in ['BTC','ETH']:
    b,f=p1.load(sym); c=b.set_index('time_utc').close
    for _,r in x[(x.sym==sym)&(x.fund_R< -0.5)].iterrows():
        sgn=1 if r.side=='多' else -1
        fs=f[(f.t>r.t_in)&(f.t<=r.t_out)]
        cum=0; hit=None
        for _,q in fs.iterrows():
            px=c.loc[:q.t].iloc[-1]
            cum+=sgn*q.funding_rate*px/r.E/r.stop_pct
            fl=sgn*(px-r.E)/r.E/r.stop_pct
            if cum>0.5 and hit is None:
                hit=(q.t,round(cum,2),round(fl,2),px)
        if hit is None: continue
        t,cumR,fl,px=hit
        act = '平半' if fl<2 else ('不动(>3R)' if fl>3 else '2~3R之间:规则没写')
        # 平半：一半按当时价格出，少付后面一半的费率；另一半照原样
        later_fund = (-r.fund_R) - cumR
        alt = 0.5*r.R_net + 0.5*(fl - cumR - 0.001/r.stop_pct) if act=='平半' else r.R_net
        rows.append(dict(币=sym,方向=r.side,进=r.t_in.strftime('%Y-%m-%d'),出=r.t_out.strftime('%Y-%m-%d'),拿几天=round(r.days,1),
            越线那天=t.strftime('%Y-%m-%d'),那时累计费率R=cumR,那时浮盈R=fl,规则=act,原本扣费后R=round(r.R_net,2),照规则R=round(alt,2),全程费率R=round(-r.fund_R,2)))
d=pd.DataFrame(rows); print(d.to_string()); d.to_csv('probe/永续_1209/out/滚动费率规则_逐笔.csv',index=False,encoding='utf-8-sig')
