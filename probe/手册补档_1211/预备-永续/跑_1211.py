#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《1036》第 2 件（预备-永续）：技-5 米奈尔维尼、技-4 欧奈尔、技-11 威科夫 把原著缺的零件装上。引擎外脚本，engine/ 一个字节不改。

大白话：跑法和《786》完全同一套（两段各照原来那份代码搭环境：
  2015–2021 = probe/手册重写_1206/跑技术面_2015到2021_1206.py 的做法（面板载入后第一步截到 2021-12-31）；
  2005–2014 = probe/补退市池_1129/跑手册全套_两个池_1129.py 的「新」池（补全退市股）+ 11-23 坏点修正；
  技-5 一律换成不偷看的 VCP 写法 probe/手册重写_1206/VCP不偷看_1206.py），
只在「矩阵算好、跑账户之前」插一个改装函数：
  · 进场条件：在引擎算好的进场信号上再「且」一层（走势模板、财报增长）
  · 大盘条件：改「哪天允许开新单」那一行（m.regime；引擎本来就只在这一行为真时开新单，不平旧单）
  · 离场：改配置字典里的止损百分比、止盈（按 R 写）、挪成本（breakeven_after_r）——都是引擎本来就认的字段
改装用到的每个数都只用当天收盘及以前的数据。
跑之前先烤几张不入库的面板（都在仓库根目录跑，XING_ROOT=$PWD）：
  1 python3 probe/newpool_1106/烤新池_1106.py                       （约 1 分钟）
  2 python3 probe/流动性池_1114/建流动性池_1114.py                   （约 20 秒；会改写几个入库的报告文件，跑完 git checkout 回去）
  3 python3 probe/基本面跑批_1106/烤并池2004修接缝_A路_1108.py，再把它输出目录 并池2004修接缝_1108/ 里两个 parquet 拷到 probe/并池2004_1107/
  4 python3 probe/补退市池_1129/建补退市池_1129.py                   （约 1 分钟）
  5 python3 probe/手册补档_1211/预备-永续/预算财报_1211.py            （约 10 分钟，财报两条用）
内存：2005–2014 一条最多用到 6GB 左右，一次只能跑一条。
用法：python3 跑_1211.py --one <段 一|二> <版本名>     （版本名见 版本表）
      python3 跑_1211.py --all                        （全部，跑过的跳过）
"""
import copy, io, json, os, subprocess, sys, time, traceback, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
OUT = os.path.join(HERE, "out"); END1 = "2021-12-31"
CJ = os.path.join(ROOT, "probe/成绩单_1122"); J = os.path.join(ROOT, "probe/联合_1122"); POOL = os.path.join(ROOT, "probe/流动性池_1114")
W2D = os.path.join(ROOT, "probe/补退市池_1129"); VCPD = os.path.join(ROOT, "probe/手册重写_1206")


def mod(name, path):
    sp = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


# ---------------------------------------------------------------- 改装零件
def 标普(idx):
    from engine import data
    s = data.load_benchmark("SPY")["close"].astype(float).dropna().loc[:END1]      # 封存线：2022 年以后第一步就切掉
    return s, s.reindex(idx).ffill()


def 大盘行(m, 写法):
    """返回一维布尔：第 i 天收盘时大盘条件成立没有（引擎用 regime[i+1] 决定第 i+1 天开盘能不能开新单，所以这里不用再挪一天）。"""
    import numpy as np
    spy全, spy = 标普(m.index)
    kind, n = 写法
    ma = spy.rolling(n, min_periods=n).mean()
    if kind == "上方":
        ok = spy > ma
    elif kind == "上方且向上":
        ok = (spy > ma) & (ma > ma.shift(20))
    elif kind == "下方":
        ok = spy < ma
    else:
        raise ValueError(kind)
    return ok.fillna(False).to_numpy(dtype=bool)


def 走势模板(m, rs门槛, 月=1):
    """米奈尔维尼走势模板八条（Trade Like a Stock Market Wizard 2013, Ch.5【待核】）：
    1 收盘 > 150 日线、> 200 日线；2 150 日线 > 200 日线；3 200 日线比 月×21 个交易日前高；4 50 日线 > 150 日线、> 200 日线；
    5 收盘 > 50 日线；6 收盘 ≥ 一年最低价 × 1.30；7 收盘 ≥ 一年最高价 × 0.75；8 相对强度排名 ≥ rs门槛（当天在池里的票之间比）。
    相对强度用 IBD 常见算法：最近 3 个月涨幅 ×2 + 前 3 个季度各一份（63 日一段），书里没给算法 → 标「行业惯例」。"""
    import numpy as np, pandas as pd
    # ★ 省内存：只算池子里出现过的票（别的票这一格本来就进不了场），一律 float32，用完就删（2005–2014 的面板 8000 多只票，原写法会撑爆内存）
    用 = np.flatnonzero(np.asarray(m.universe).any(axis=0)); cols = [m.symbols[k] for k in 用]
    F32 = lambda a: pd.DataFrame(np.asarray(a)[:, 用].astype(np.float32), index=m.index, columns=cols)
    C = F32(m.close)
    a150, a200 = C.rolling(150, min_periods=150).mean(), C.rolling(200, min_periods=200).mean()
    ok = (C > a150) & (C > a200) & (a150 > a200) & (a200 > a200.shift(21 * 月))
    a50 = C.rolling(50, min_periods=50).mean()
    ok &= (a50 > a150) & (a50 > a200) & (C > a50)
    del a50, a150, a200
    L = F32(m.low); ok &= C >= 1.30 * L.rolling(252, min_periods=200).min(); del L
    H = F32(m.high); ok &= C >= 0.75 * H.rolling(252, min_periods=200).max(); del H
    r = lambda k0, k1: C.shift(k0) / C.shift(k1) - 1
    rs = 2 * r(0, 63) + r(63, 126) + r(126, 189) + r(189, 252)
    U = pd.DataFrame(np.asarray(m.universe)[:, 用], index=m.index, columns=cols)
    rk = rs.where(U).rank(axis=1, pct=True) * 100; del rs
    ok &= rk >= rs门槛; del rk
    out = np.zeros(np.asarray(m.close).shape, dtype=bool); out[:, 用] = ok.fillna(False).to_numpy(dtype=bool)
    return out


def 财报增长(m, 只要季度=False, 门槛=0.25):
    """CAN SLIM 里只用财报算得出的两条（O'Neil 2009 Ch.3、Ch.4【待核】）：
    C 最近一季每股收益比去年同季 ≥ +25%；A 最近三年每年每股收益都比上一年 ≥ +25%（四个季度滚动合计按年比，连续三年）。
    ★ 每股收益怎么算：数据里的 DilutedEPS 没折拆股（AAPL 2008 年还是 1.19），跨拆股一比就错。所以用
      「季度净利润 ÷ 季度稀释股数」，股数一年变化超过 1.5 倍或不到 0.67 倍当拆股处理（那一次只比净利润）。
    ★ 生效日 = 净利润、股数两样里公布得晚的那个日子，再往后一个交易日。去年同季净利润 ≤ 0 的当不满足（书里要盈利公司）。
    ★ 数据里 2014 年以前的老财报，「哪天能看到」都记在 2014-01-02 —— 所以 2005–2014 这一段这条基本装不上（报告写明）。"""
    import numpy as np, pandas as pd
    from engine import fundamentals as F
    out = np.zeros((len(m.index), len(m.symbols)), dtype=bool); 有数 = 0
    for j, s in enumerate(m.symbols):
        try:
            ni = F.quarterly(s, "NetIncome"); sh = F.shares_quarterly(s)
        except Exception:
            continue
        if not ni or not sh: continue
        N = pd.Series({o.period_end: o.value for o in ni}).sort_index(); NE = pd.Series({o.period_end: o.eff for o in ni})
        S = pd.Series({o.period_end: o.value for o in sh}).sort_index(); SE = pd.Series({o.period_end: o.eff for o in sh})
        idx = N.index.intersection(S.index)
        if len(idx) < 5: continue
        N, S = N.reindex(idx).astype(float), S.reindex(idx).astype(float)
        eff = pd.concat([pd.to_datetime(NE.reindex(idx)), pd.to_datetime(SE.reindex(idx))], axis=1).max(axis=1)
        def 股比(k):
            r = S.shift(k) / S
            return r.where((r > 0.67) & (r < 1.5), 1.0)
        qg = N / N.shift(4).where(N.shift(4) > 0) * 股比(4) - 1
        ok = qg >= 门槛
        if not 只要季度:
            T = N.rolling(4).sum(); yg = T / T.shift(4).where(T.shift(4) > 0) * 股比(4) - 1
            y = yg >= 门槛
            ok = ok & y & y.shift(4).fillna(False).astype(bool) & y.shift(8).fillna(False).astype(bool)
        ser = pd.Series(ok.fillna(False).to_numpy(), index=pd.DatetimeIndex(eff.to_numpy())).sort_index()
        ser = ser[~ser.index.isna()]; ser = ser[~ser.index.duplicated(keep="last")]
        if len(ser) == 0: continue
        有数 += 1
        loc = m.index.searchsorted(ser.index, side="left") + 1
        a = np.full(len(m.index), np.nan)
        for k, v in zip(loc, ser.to_numpy()):
            if k < len(m.index): a[k] = float(v)
        out[:, j] = pd.Series(a).ffill().fillna(0).astype(bool).to_numpy()
    财报增长.有数 = 有数
    return out


# ---------------------------------------------------------------- 版本表：名 → (原配置, 改装说明)
# 改装 dict 的键：模板=(rs门槛, 月)  大盘=(写法, 天)  止损pct  止盈r  挪成本r  财报=("季度"|"季度加三年")
版本表 = {}
def 加(名, 原, **改): 版本表[名] = (原, 改)

# 技-5：在「原著-中值」（缩量 0.55）上装
加("技-5-中值-对账", "技-5-原著-中值")
for rs in (70, 80, 90): 加(f"技-5-中值+模板RS{rs}", "技-5-原著-中值", 模板=(rs, 1))
for 写法 in (("上方", 50), ("上方", 200), ("上方且向上", 200)):
    加(f"技-5-中值+模板RS70+大盘{写法[0]}{写法[1]}", "技-5-原著-中值", 模板=(70, 1), 大盘=写法)
for be in (1.5, 2.0, 3.0):
    加(f"技-5-中值+模板RS70+大盘上方200+挪成本{be}R", "技-5-原著-中值", 模板=(70, 1), 大盘=("上方", 200), 挪成本r=be)
# 技-4：在「原著-中值」上装（原止损 8%、跌破 50 日线走）
加("技-4-中值-对账", "技-4-原著-中值")
for 写法 in (("上方", 50), ("上方", 200), ("上方且向上", 200)):
    加(f"技-4-中值+大盘{写法[0]}{写法[1]}", "技-4-原著-中值", 大盘=写法)
for tp in (20, 22.5, 25):
    加(f"技-4-中值+大盘上方200+止盈{tp}pct", "技-4-原著-中值", 大盘=("上方", 200), 止盈pct=tp)
加("技-4-中值+大盘上方200+止盈22.5pct+止损7pct", "技-4-原著-中值", 大盘=("上方", 200), 止盈pct=22.5, 止损pct=7)
加("技-4-中值+大盘上方200+止盈22.5pct+财报季度", "技-4-原著-中值", 大盘=("上方", 200), 止盈pct=22.5, 财报="季度")
加("技-4-中值+大盘上方200+止盈22.5pct+财报季度加三年", "技-4-原著-中值", 大盘=("上方", 200), 止盈pct=22.5, 财报="季度加三年")
# 技-11：三个能跑的版本，标普在 N 日线上方 / 下方各一遍（N = 150 / 200 / 250）
for v in ("技-11-行业", "技-11-两日结构", "技-11-XING"):
    加(f"{v}-对账", v)
    for n in (150, 200, 250):
        加(f"{v}+标普在{n}日线上方", v, 大盘=("上方", n))
        加(f"{v}+标普在{n}日线下方", v, 大盘=("下方", n))


def 改装(m, raw, 改):
    import numpy as np
    raw = copy.deepcopy(raw); 记 = {}
    if "模板" in 改:
        t = 走势模板(m, *改["模板"]); 前 = int(m.entry.sum()); m.entry = m.entry & t; 记["进场信号_装前后"] = [前, int(m.entry.sum())]
    if "财报" in 改:
        import pandas as pd
        f = os.path.join(OUT, f"财报条件_{改['财报']}_1211.parquet")      # 预算财报_1211.py 先算好（边跑边算会爆内存）
        G = pd.read_parquet(f).reindex(index=m.index, columns=list(m.symbols)).fillna(False).to_numpy(dtype=bool)
        前 = int(m.entry.sum()); m.entry = m.entry & G
        记["进场信号_财报前后"] = [前, int(m.entry.sum())]; 记["财报条件表"] = os.path.basename(f)
    if "大盘" in 改:
        g = 大盘行(m, 改["大盘"]); m.regime = np.asarray(m.regime, dtype=bool) & g; 记["允许开新单的天数占比"] = round(float(g.mean()), 3)
    if "止损pct" in 改:
        raw["initial_stop"] = {"type": "pct", "params": {"pct": 改["止损pct"] / 100.0}, "source": "1036 改装"}
    if "止盈pct" in 改:
        assert raw["initial_stop"]["type"] == "pct", "止盈按百分比折 R 只在止损是固定百分比时成立"
        raw.setdefault("exit", {}).setdefault("params", {})["profit_target_r"] = (改["止盈pct"] / 100.0) / float(raw["initial_stop"]["params"]["pct"])
    if "挪成本r" in 改:
        ts = raw.get("trailing_stop") or {"type": "none"}; ts = dict(ts); ts["params"] = dict(ts.get("params") or {}); ts["params"]["breakeven_after_r"] = 改["挪成本r"]
        raw["trailing_stop"] = ts
    return raw, 记


# ---------------------------------------------------------------- 搭环境 + 跑
def 环境(段, 技5):
    import yaml, numpy as np, pandas as pd
    sys.path.insert(0, ROOT)
    if 段 == "一":
        lj = mod("lj", os.path.join(J, "联合回测_1122.py")); B, FIX = lj.装()
        from engine import cache as _C
        _C._PANEL = {k: v.loc[:END1] for k, v in _C._PANEL.items()}
        _pm0 = _C.panel_meta
        def _pm(*a, **k):
            _m = _pm0(*a, **k).copy()
            if "zero_bar" in _m:
                _z = pd.to_datetime(_m["zero_bar"], errors="coerce"); _m.loc[_z > pd.Timestamp(END1), "zero_bar"] = None
            return _m
        _C.panel_meta = _pm
        if 技5: sys.path.insert(0, VCPD); import VCP不偷看_1206 as _V; _V.install()
        from engine import data
        hold = json.load(io.open(B.HOLD, encoding="utf-8")); dev, hs = hold["研发池名单"], set(hold["留出池名单"])
        mk = pd.read_parquet(os.path.join(POOL, "流动性池掩膜_中.parquet")).loc[:END1]
        return dict(dev=dev, hs=hs, mk=mk, s=data.PERF_START, e=END1, FIX=FIX)
    sys.path.insert(0, W2D); sys.path.insert(0, CJ)
    import 环境2004补退市_1129 as ENV
    env = ENV.install("新"); hs = env["留出池"]
    import 跑手册全套_修坏点_1123 as X
    X.修面板()
    if 技5: sys.path.insert(0, VCPD); import VCP不偷看_1206 as _V; _V.install()
    from engine import cache
    has = cache._PANEL["close"].loc[:ENV.END].notna().any(); dev = [x for x in env["dev"] if bool(has.get(x, False))]
    return dict(dev=dev, hs=hs, mk=ENV.掩膜("新", "中"), s=ENV.START, e=ENV.END, FIX=None)


def 跑一条(名, 段):
    import yaml, numpy as np, pandas as pd
    原, 改 = 版本表[名]
    cj = mod("cj", os.path.join(CJ, "成绩单_1122.py"))
    E = 环境(段, 原.startswith("技-5"))
    from engine import matrices, cache
    from engine_v2 import chain
    raw = yaml.safe_load(io.open(os.path.join(ROOT, "engine/configs", 原 + ".yaml"), encoding="utf-8"))
    m = matrices.build(chain.ChainConfig.from_dict(copy.deepcopy(raw)).raw, E["dev"])
    if E["FIX"] is not None: E["FIX"].拿掉(m)
    mk = E["mk"]; perf = mk.index
    u = m.universe & mk.reindex(index=m.index, columns=list(m.symbols)).fillna(False).to_numpy(dtype=bool); m.universe = u
    raw2, 记 = 改装(m, raw, 改)
    r = chain.run_chain(chain.ChainConfig.from_dict(copy.deepcopy(raw2)), E["dev"], E["s"], E["e"], m=m, total_return=True, pyramid=None)
    L = r.ledger
    if len(L) and (set(L["symbol"].astype(str)) & E["hs"]): raise RuntimeError("留出池漏进来")
    eq = r.equity.reindex(perf).ffill(); ex = r.exposure.reindex(perf).fillna(0)
    tag = f"{段}_{名}"
    pd.DataFrame({"eq": eq, "expo": ex}).to_parquet(os.path.join(OUT, f"日线_{tag}.parquet")); L.to_csv(os.path.join(OUT, f"流水_{tag}.csv"), index=False)
    one = {"策略": cj.成绩单(eq, L, ex)}
    if len(L):
        C = cache._PANEL["close"].reindex(columns=list(m.symbols)).astype(float); U = pd.DataFrame(u, index=m.index, columns=list(m.symbols))
        rs = [cj.成绩单(cj.随机进场(L, C, U, eq, 种子=k)) for k in range(5)]
        one["随机进场_5次中位"] = {k: float(np.median([x[k] for x in rs])) for k in ("每年赚pct", "最深亏损pct", "每年赚除以最深亏损", "最差一年pct")}
        one["随机进场_每年赚pct_5次"] = sorted(x["每年赚pct"] for x in rs)
    return {"名": 名, "原配置": 原, "改装": {k: list(v) if isinstance(v, tuple) else v for k, v in 改.items()}, "段": 段,
            "窗口": f"{perf[0].date()} → {perf[-1].date()}", "改装记录": 记, "结果": one}


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    if len(sys.argv) > 3 and sys.argv[1] == "--one":
        段, 名 = sys.argv[2], sys.argv[3]; t = time.time()
        try: rec = 跑一条(名, 段)
        except Exception as ex_: rec = {"名": 名, "段": 段, "跑失败": f"{type(ex_).__name__}: {ex_}", "traceback": traceback.format_exc()[-2500:]}
        rec["秒"] = round(time.time() - t, 1)
        json.dump(rec, io.open(os.path.join(OUT, f"成绩单_{段}_{名}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
        print(("FAIL " if "跑失败" in rec else "ok   ") + 段, 名, rec["秒"], flush=True); sys.exit(0)
    if len(sys.argv) > 1 and sys.argv[1] == "--list":
        print(len(版本表)); [print(k) for k in 版本表]; sys.exit(0)
    只 = sys.argv[2] if len(sys.argv) > 2 else ""
    for 段 in ("一", "二"):
        for n in 版本表:
            if 只 and not n.startswith(只): continue
            if os.path.exists(os.path.join(OUT, f"成绩单_{段}_{n}.json")): continue
            subprocess.run([sys.executable, os.path.abspath(__file__), "--one", 段, n])
    print("DONE", flush=True)
