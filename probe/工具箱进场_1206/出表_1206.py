import pandas as pd, numpy as np
def 条件(T):
    工=T.工具.str[:2]
    ap=np.select([工=="E1",工=="E2",工=="E3",工=="E4",工=="E5"],
      [T.标普200上&(T.强<=0.10), T.标普200上&(T.上20占比>=0.8), T.标普200上&T.ma50升, T.标普200上, T.标普200上&(T.离200<=0.5)],False)
    na=np.select([工=="E1",工=="E2",工=="E3",工=="E4",工=="E5"],
      [~T.标普200上, T.上20占比<0.6, ~T.标普200上, ~T.标普200上, ~T.标普200上],False)
    return ap.astype(bool), na.astype(bool)
def 统(g):
    if not len(g): return "—"
    p=g.P; w=p[p>0].sum(); l=-p[p<0].sum()
    return f"{len(g)}{'⚠' if len(g)<50 else ''} / {p.mean():+.2f}% / {g.R.mean():+.2f}R / {(p>0).mean()*100:.0f}% / {w/l if l>0 else np.nan:.2f}"
for 段 in ("一","二"):
    T=pd.read_parquet(f"out/单笔_{段}.parquet"); T=T[T.强<=0.2]
    base=T[T.工具.str.startswith("底子")]
    print("=====",段,"底子",统(base))
    for (工,档),g in T[~T.工具.str.startswith("底子")].groupby(["工具","档"]):
        ap,na=条件(g)
        # 底子在同样条件里（底子用同一套条件定义，按工具的条件算）
        bb=base.copy(); bb["工具"]=工; bap,bna=条件(bb)
        d1=g[ap].P.mean()-bb[bap].P.mean(); d2=g[na].P.mean()-bb[bna].P.mean()
        print(f"{工}|{档}| 全部 {统(g)} | 适用 {统(g[ap])} | 不适用 {统(g[na])} | 适用比底子多 {d1:+.2f} | 不适用比底子多 {d2:+.2f}")
    A=pd.read_csv(f"out/账户_{段}.csv"); R=pd.read_csv(f"out/随机_{段}.csv")
    print(A[["工具","档","条件","候选","成交","年化pct","最深回撤pct"]].to_string())
    print(R[["工具","档","真每笔pct","随机中位","分位"]].to_string())
