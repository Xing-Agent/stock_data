"""通用：给每笔单子贴上「信号那天这只票自己的行情」，按涨 / 跌 / 横盘 + 合计报；和不用这样工具时比；两段同不同方向；打乱标签 200 次看排第几。"""
import numpy as np, pandas as pd
ROOT = "/home/claude/stock_data"
段名 = {"一": "2005–2014", "二": "2015–2021"}
组 = [("涨", 1), ("跌", -1), ("横盘", 0)]

_签 = {}
def 标签(段):
    if 段 not in _签:
        import 行情标签 as G
        z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True)
        X = G.全部(z["H"], z["L"], z["C"], z["idx"]); X["大盘"] = np.repeat(G.周线30(z["spyC"][:, None], z["idx"]), z["C"].shape[1], axis=1)
        _签[段] = X
    return _签[段]

def 贴(df, 段, jcol="j", tcol="t"):
    X = 标签(段); j = df[jcol].to_numpy(int); t = df[tcol].to_numpy(int)
    for k, M in X.items(): df[k] = M[t, j]
    return df

def 一组(R, base):
    R = np.asarray(R, float); out = dict(笔数=len(R))
    if len(R):
        out.update(胜率pct=round(float((R > 0).mean() * 100), 1), 每笔R=round(float(R.mean()), 3))
        if base is not None: out["差R"] = round(float(R.mean() - base), 3)
    return out

def 打乱分位(R, lab, g, base_R=None, base_lab=None, n=200, seed=1051):
    """这一组的「差」排在打乱标签 200 次里的第几分位。"""
    rng = np.random.default_rng(seed); R = np.asarray(R, float); lab = np.asarray(lab)
    def d(l, bl):
        m = l == g
        if m.sum() == 0: return np.nan
        b = 0.0 if base_R is None else (np.asarray(base_R, float)[bl == g].mean() if (bl == g).any() else np.nan)
        return R[m].mean() - b
    real = d(lab, None if base_lab is None else np.asarray(base_lab))
    sims = [d(rng.permutation(lab), None if base_lab is None else rng.permutation(np.asarray(base_lab))) for _ in range(n)]
    sims = np.array([s for s in sims if np.isfinite(s)])
    return round(float((sims < real).mean() * 100), 0) if len(sims) and np.isfinite(real) else np.nan

def 报(工具, 档, 段们, 定义="周线30", base=None, 带分位=True):
    """段们: {段: (单子 DataFrame 含 R 和标签列, 底子 DataFrame 或 None)}；base=None 表示「不用这样工具」= 0（比如做空：不做就是 0）。"""
    rows = []
    for 段, (D, B) in 段们.items():
        for gname, g in 组 + [("合计", None)]:
            m = (D[定义] == g) if g is not None else (D[定义] != -9)
            bm = None if B is None else ((B[定义] == g) if g is not None else (B[定义] != -9))
            b = None if B is None else (float(B.loc[bm, "R"].mean()) if bm.any() else np.nan)
            r = dict(工具=工具, 档=档, 定义=定义, 段=段名[段], 行情=gname, **一组(D.loc[m, "R"], 0.0 if B is None else b))
            if B is not None: r["底子每笔R"] = round(b, 3) if b == b else None; r["底子笔数"] = int(bm.sum())
            if 带分位 and g is not None and m.sum() >= 10:
                v = D[定义] != -9
                r["打乱分位"] = 打乱分位(D.loc[v, "R"], D.loc[v, 定义], g, None if B is None else B.loc[B[定义] != -9, "R"], None if B is None else B.loc[B[定义] != -9, 定义])
            rows.append(r)
    return rows

def 判(T, 定义="周线30"):
    """每样每组：两段都 ≥50 笔、两段差都 >0 且同方向、两段打乱分位都 ≥99 = 站住；都 ≥95 = 有苗头；笔数不够 = 笔数少；其余 = 没有。"""
    out = []
    for (工具, 档, 行情), g in T[(T.定义 == 定义) & (T.行情 != "合计")].groupby(["工具", "档", "行情"]):
        if len(g) < 2: out.append(dict(工具=工具, 档=档, 行情=行情, 判="只有一段")); continue
        a, b = g.iloc[0], g.iloc[1]
        if min(a.笔数, b.笔数) < 50: v = "笔数少"
        elif a.get("差R", np.nan) > 0 and b.get("差R", np.nan) > 0 and min(a.get("打乱分位", 0), b.get("打乱分位", 0)) >= 99: v = "两段都站住"
        elif a.get("差R", np.nan) > 0 and b.get("差R", np.nan) > 0 and min(a.get("打乱分位", 0), b.get("打乱分位", 0)) >= 95: v = "有苗头"
        elif a.get("差R", 0) < 0 and b.get("差R", 0) < 0: v = "两段都更差"
        elif a.get("差R", 0) > 0 and b.get("差R", 0) > 0: v = "两段都更好但没过随机"
        else: v = "两段方向相反"
        out.append(dict(工具=工具, 档=档, 行情=行情, 判=v, 一段差R=a.get("差R"), 二段差R=b.get("差R"), 一段笔数=a.笔数, 二段笔数=b.笔数, 一段分位=a.get("打乱分位"), 二段分位=b.get("打乱分位")))
    return pd.DataFrame(out)
