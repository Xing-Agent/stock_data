#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《785》第一步 4：「下单那一刻知道什么」—— 用一个笨办法把 34 个版本都验一遍。

大白话：把行情在某一天（D）之后整段砍掉，重算一遍每天的「买入信号 / 离场信号 / 排队先买谁 / 大盘开关 / 能不能选」。
  如果第 k 天（k ≤ D）的信号在「砍掉以后」和「没砍」时一模一样，就说明第 k 天的信号只用到了第 k 天收盘及以前的数据。
  再加上引擎里「信号按当天收盘冻结、第二天开盘成交、初始止损用信号那天（成交前一天）的数」这两条（代码里查过），
  就能说下单那一刻没有用到还没发生的东西。
砍在三个日子各验一次。engine/ 一个字节不改；只读到 2021-12-31。
"""
import copy, io, os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
import importlib.util
def mod(name, path):
    sp = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
END = "2021-12-31"; 砍 = [x for x in os.environ.get("XING_CUTS", "2016-08-31,2018-12-24,2020-03-20").split(",")]
字段 = ["entry", "exit_sig", "rank_score", "regime", "universe", "size_mult"]

def 建(名, D, 存):
    """单独一个进程：面板砍到 D，建一遍信号矩阵，存下来（引擎里有按参数缓存的东西，同一进程里换面板会串）。"""
    import yaml, pandas as pd
    lj = mod("lj", os.path.join(ROOT, "probe/联合_1122/联合回测_1122.py")); B, FIX = lj.装()
    from engine import cache, matrices
    from engine_v2 import chain
    cache._PANEL = {k: v.loc[:D] for k, v in cache._PANEL.items()}
    if os.environ.get("XING_VCP_FIX") == "1":
        sys.path.insert(0, HERE); import VCP不偷看_1206 as V; V.install()
    pm0 = cache.panel_meta
    def pm(*a, **k):
        m = pm0(*a, **k).copy(); z = pd.to_datetime(m["zero_bar"], errors="coerce"); m.loc[z > pd.Timestamp(D), "zero_bar"] = None; return m
    cache.panel_meta = pm
    hold = json.load(io.open(os.path.join(ROOT, B.HOLD), encoding="utf-8")); dev = hold["研发池名单"]
    raw = yaml.safe_load(io.open(os.path.join(ROOT, "engine/configs", 名 + ".yaml"), encoding="utf-8"))
    m = matrices.build(chain.ChainConfig.from_dict(copy.deepcopy(raw)).raw, dev); FIX.拿掉(m)
    d = {f: np.asarray(getattr(m, f)) for f in 字段 if getattr(m, f, None) is not None}
    np.savez_compressed(存, idx=np.asarray([str(x.date()) for x in m.index]), syms=np.asarray(m.symbols), **d)

def 比(名, tmp):
    import pandas as pd
    F = np.load(os.path.join(tmp, f"{名}_{END}.npz"), allow_pickle=True); res = {}
    fs = list(F["syms"])
    for D in 砍:
        Dd = np.load(os.path.join(tmp, f"{名}_{D}.npz"), allow_pickle=True); n = len(Dd["idx"])
        assert (F["idx"][:n] == Dd["idx"]).all()
        cj = [fs.index(s) for s in Dd["syms"]]; 差 = {}
        for f in 字段:
            if f not in F or f not in Dd: continue
            a, b = F[f], Dd[f]
            a = a[:n] if a.ndim == 1 else a[:n][:, cj]
            if a.dtype.kind == "f": ok = (a == b) | (np.isnan(a) & np.isnan(b))
            else: ok = a == b
            bad = np.argwhere(~ok)
            if len(bad):
                rows = sorted(set(int(r[0]) for r in bad)); di = pd.to_datetime(list(Dd["idx"]))
                差[f] = {"不一样的格子": int(len(bad)), "最早一天": str(di[rows[0]].date()), "离砍点几个交易日(最早那天)": int(n - 1 - rows[0])}
        res[D] = 差 or "一模一样"
    return res

if __name__ == "__main__":
    import subprocess
    if len(sys.argv) > 1 and sys.argv[1] == "--build":
        建(sys.argv[2], sys.argv[3], sys.argv[4]); sys.exit(0)
    tmp = os.environ.get("XING_CUT_TMP", "/home/claude/work/偷看"); os.makedirs(tmp, exist_ok=True)
    names = sys.argv[1:] or mod("w2", os.path.join(ROOT, "probe/两段时间_1120/跑第二段_1120.py")).名单()
    结果f = os.path.join(HERE, os.environ.get("XING_CUT_OUT", "查偷看_结果_1206.json"))
    out = json.load(io.open(结果f, encoding="utf-8")) if os.path.exists(结果f) else {}
    for 名 in names:
        if 名 in out: continue
        try:
            for D in [END] + 砍:
                p = os.path.join(tmp, f"{名}_{D}.npz")
                if not os.path.exists(p):
                    subprocess.run([sys.executable, os.path.abspath(__file__), "--build", 名, D, p], check=True, capture_output=True)
            out[名] = 比(名, tmp)
        except Exception as e:
            out[名] = {"跑失败": f"{type(e).__name__}: {e}"}
        print(名, json.dumps(out[名], ensure_ascii=False), flush=True)
        json.dump(out, io.open(结果f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
