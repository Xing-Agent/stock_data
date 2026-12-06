# -*- coding: utf-8 -*-
"""《784》第二包出表（报告 994）。读 out/单子_*.pkl，和默认做法（等回踩，跑批老会话《990》那份逐笔，加「半年最强前两成」）并排，和随机比。"""
import os, glob, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); RNG = np.random.default_rng(994)
KS = np.array([1.0, 1.5, 2.0, 2.5, 3.0, 4.0]); 列 = ["样", "档", "票", "日", "R", "宽", "小", "标200", "标50", "带", "股性", "强"]
O, Rn = [], []
for f in sorted(glob.glob(os.path.join(OUT, "单子_*.pkl"))):
    a, b = pd.read_pickle(f); O += a; Rn += [x + (("ETF" in f),) if len(x) == 13 else x for x in b]
T = pd.DataFrame(O, columns=列); T["段"] = np.where(T.日 < "2015-01-01", "2005-2014", "2015-2021")
Rd = pd.DataFrame(Rn, columns=["空", "票", "日"] + [f"R{k}" for k in KS] + ["标200", "标50", "带", "股性", "ETF"]); Rd["段"] = np.where(Rd.日 < "2015-01-01", "2005-2014", "2015-2021")
def 类(x): return np.where(x < 0.028, "稳的", np.where(x > 0.05, "妖的", "标准的"))
T["股性类"] = 类(T.股性.to_numpy()); Rd["股性类"] = 类(Rd.股性.to_numpy())
做空 = T.样.str.startswith("空"); T["适用"] = np.where(做空, T.小, T.小 & T.标200)
# 默认做法（不换）：《990》的逐笔 + 强弱前两成
B = []
for 池, 段 in (("新", "2005-2014"), ("2015", "2015-2021")):
    x = pd.read_parquet(os.path.join(ROOT, f"probe/工具分条件_1203/out/单子_{池}.parquet")); rk = pd.read_parquet(os.path.join(OUT, f"强弱_{池}.parquet"))
    st = rk.stack(); st.index.names = ["日", "票"]; st = st.rename("强").reset_index()
    x = x.merge(st, on=["日", "票"], how="left"); x = x[x.强 >= 0.8].assign(段=段); B.append(x)
B = pd.concat(B); B["股性类"] = 类(B.股性.to_numpy())

def 指标(r):
    r = np.asarray(r, float); r = r[np.isfinite(r)]
    if len(r) == 0: return dict(笔=0, 每笔R=np.nan, 胜率=np.nan, 利润因子=np.nan)
    g = r[r > 0].sum(); l_ = -r[r < 0].sum()
    return dict(笔=len(r), 每笔R=r.mean(), 胜率=(r > 0).mean(), 利润因子=g / l_ if l_ > 0 else np.nan)

def 随机分位(x, 段, 空, ETF, cell=None, reps=1000):
    """抽同样笔数的随机单（同段、同方向、止损宽度取最接近这一档中位宽度的那一列；cell 给了就只在那个条件里抽），返回这档每笔 R 在随机里的分位。"""
    k = int(np.argmin(np.abs(KS - np.nanmedian(x.宽)))); pool = Rd[(Rd.段 == 段) & (Rd.空 == 空) & (Rd.ETF == ETF)]
    if cell is not None: pool = pool[cell(pool)]
    v = pool[f"R{KS[k]}"].dropna().to_numpy(); n = len(x)
    if n == 0 or len(v) < 50: return np.nan, np.nan
    m = np.array([v[RNG.integers(0, len(v), n)].mean() for _ in range(reps)])
    return float((m < x.R.mean()).mean() * 100), float(np.median(m))

rows = []; 格 = []
for (样, 档), X in T.groupby(["样", "档"]):
    空 = 样.startswith("空"); ETF = 样.startswith(("空3", "空4"))
    for 段 in ("2005-2014", "2015-2021"):
        x = X[X.段 == 段]; a = x[x.适用]; na = x[~x.适用]
        d = dict(样=样, 档=档, 段=段, **{f"全部_{k}": v for k, v in 指标(x.R).items()})
        d.update({f"适用_{k}": v for k, v in 指标(a.R).items()}); d.update({f"不适用_{k}": v for k, v in 指标(na.R).items()})
        if not 空:
            b = B[B.段 == 段]; ba = b[b.标普200上]; bna = b[~b.标普200上]
            d["不换_每笔R_全部"] = b.R老.mean(); d["不换_每笔R_大盘200上"] = ba.R老.mean(); d["不换_每笔R_大盘200下"] = bna.R老.mean()
            d["适用里比不换多"] = d["适用_每笔R"] - d["不换_每笔R_大盘200上"]; d["不适用里比不换多"] = d["不适用_每笔R"] - b.R老[~b.标普200上 | True].mean() if False else d["不适用_每笔R"] - b.R老.mean()
        p, med = 随机分位(x, 段, 空, ETF); d["随机分位_全部"] = p; d["随机中位_全部"] = med
        if 空:
            cellf = (lambda P: ~P.标50) if 样.startswith("空5") else (lambda P: ~P.标200)
        else:
            cellf = lambda P: P.标200
        p2, med2 = 随机分位(a, 段, 空, ETF, cellf); d["随机分位_适用"] = p2; d["随机中位_适用"] = med2
        d["适用比不适用多"] = d["适用_每笔R"] - d["不适用_每笔R"]; d["中位止损宽(ATR)"] = np.nanmedian(x.宽)
        rows.append(d)
        # 三样分条件（总规矩：标普 200 上下 / 谁在带 / 股性）
        for 名, col in (("标普200", "标200"), ("谁在带", "带"), ("股性", "股性类")):
            for v_, g in x.groupby(col):
                格.append(dict(样=样, 档=档, 段=段, 条件=名, 格=str(v_), **指标(g.R)))
S = pd.DataFrame(rows); S.to_csv(os.path.join(OUT, "表_994_总.csv"), index=False, encoding="utf-8-sig")
G = pd.DataFrame(格); G.to_csv(os.path.join(OUT, "表_994_分条件.csv"), index=False, encoding="utf-8-sig")
基 = pd.DataFrame([dict(段=段, **指标(B[B.段 == 段].R老), 大盘200上=B[(B.段 == 段) & B.标普200上].R老.mean(), 大盘200下=B[(B.段 == 段) & ~B.标普200上].R老.mean()) for 段 in ("2005-2014", "2015-2021")])
基.to_csv(os.path.join(OUT, "表_994_不换.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 200)
print(基.round(3).to_string())
print(S[["样", "档", "段", "全部_笔", "全部_每笔R", "适用_笔", "适用_每笔R", "不适用_笔", "不适用_每笔R", "适用比不适用多", "适用里比不换多", "随机分位_全部", "随机分位_适用", "中位止损宽(ATR)"]].round(3).to_string())
