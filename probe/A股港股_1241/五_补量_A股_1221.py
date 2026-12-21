# 补「成交量、当天收盘跌停」宽表给《1247》（备数时没存）。和 数_A.npz 同样的日子和票顺序。
import os, glob, numpy as np, pandas as pd
D="/home/claude/stock_data/market_cn_1213"; HERE=os.path.dirname(os.path.abspath(__file__))
z=np.load(os.path.join(HERE,"数_A.npz"),allow_pickle=True); idx=pd.DatetimeIndex(z["idx"].astype("datetime64[D]")); syms=z["syms"]
di={d:i for i,d in enumerate(idx.strftime("%Y%m%d"))}; si={s:j for j,s in enumerate(syms)}
nd,ns=len(idx),len(syms); VOL=np.full((nd,ns),np.nan,np.float32); RC=np.full((nd,ns),np.nan,np.float32); DN=np.full((nd,ns),np.nan,np.float32)
for f in sorted(glob.glob(f"{D}/a_daily/*.csv.gz")):
    x=pd.read_csv(f,usecols=["ts_code","trade_date","close","vol"],dtype={"ts_code":str,"trade_date":str}); x=x[x.ts_code.isin(si)]
    r=x.trade_date.map(di); c=x.ts_code.map(si); ok=r.notna()&c.notna(); r=r[ok].astype(int).to_numpy(); c=c[ok].astype(int).to_numpy()
    VOL[r,c]=x.vol.to_numpy(np.float32)[ok.to_numpy()]; RC[r,c]=x.close.to_numpy(np.float32)[ok.to_numpy()]
for f in sorted(glob.glob(f"{D}/a_limit/*.csv.gz")):
    x=pd.read_csv(f,usecols=["ts_code","trade_date","down_limit"],dtype={"ts_code":str,"trade_date":str}); x=x[x.ts_code.isin(si)]
    r=x.trade_date.map(di); c=x.ts_code.map(si); ok=r.notna()&c.notna(); r=r[ok].astype(int).to_numpy(); c=c[ok].astype(int).to_numpy()
    DN[r,c]=x.down_limit.to_numpy(np.float32)[ok.to_numpy()]
收跌停=np.isfinite(RC)&np.isfinite(DN)&(RC<=DN+0.006)
z1=pd.read_csv(glob.glob(f"{D}/a_index/000852*")[0],dtype={"trade_date":str}); z1["d"]=pd.to_datetime(z1.trade_date)
zz=z1.set_index("d").close.sort_index().reindex(idx); 中证1000日跌=(zz/zz.shift(1)-1).to_numpy()
np.savez(os.path.join(HERE,"量_A.npz"),VOL=VOL,收跌停=收跌停,中证1000日跌=中证1000日跌); print("DONE",int(收跌停.sum()))
