#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《1033》要求的查偷看：把行情砍在某一天 D、重建一遍「能不能选 / 排队先买谁 / 离场信号」，砍点以前每一格都该一模一样。
办法同《786》（一个砍点一个子进程，免得引擎里的缓存串）。三条行业档（前 20%、按季检查）+ 神奇公式每天检查那一版。只读到 2021-12-31。"""
import copy, io, json, os, subprocess, sys, importlib.util
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
砍 = ["2017-06-28", "2019-10-31"]; END = "2021-12-31"; TMP = "/home/claude/work/偷看_行业档"
名单 = ["基-4-行业-前20pct-quarterly", "基-4-行业-前20pct-daily", "基-5-行业-前20pct-quarterly", "基-5-行业-前20pct-daily", "基-6-行业-前20pct-quarterly"]
字段 = ["universe", "rank_score", "exit_sig", "entry"]

def 建(名, D, 存):
    sp = importlib.util.spec_from_file_location("H", os.path.join(HERE, "跑行业档_1211.py")); H = importlib.util.module_from_spec(sp)
    sys.argv = [sys.argv[0], "2015"]; sp.loader.exec_module(H)
    import yaml, pandas as pd
    R = H.R; RC, SCOPE, 修, s, e = R.装("2015", False)
    from engine import cache, matrices
    from engine_v2 import chain
    cache._PANEL = {k: v.loc[:D] for k, v in cache._PANEL.items()}
    pm0 = cache.panel_meta
    def pm(*a_, **k_):
        mm = pm0(*a_, **k_).copy(); z = pd.to_datetime(mm["zero_bar"], errors="coerce"); mm.loc[z > pd.Timestamp(D), "zero_bar"] = None; return mm
    cache.panel_meta = pm
    hold = json.load(io.open(os.path.join(ROOT, "probe/新策略_1106/holdout_newpool_1106.json"), encoding="utf-8")); dev = hold["研发池名单"]
    raw = yaml.safe_load(io.open(os.path.join(HERE, "configs", 名 + ".yaml"), encoding="utf-8"))
    m = matrices.build(chain.ChainConfig.from_dict(copy.deepcopy(raw)).raw, dev); RC.apply_scope(m, SCOPE)
    if 修[1] is not None: 修[1](m)
    d = {f: np.asarray(getattr(m, f)) for f in 字段 if getattr(m, f, None) is not None}
    np.savez_compressed(存, idx=np.asarray([str(x.date()) for x in m.index]), syms=np.asarray(m.symbols), **d)

def 比(名):
    F = np.load(os.path.join(TMP, f"{名}_{END}.npz"), allow_pickle=True); fs = list(F["syms"]); res = {}
    for D in 砍:
        Dd = np.load(os.path.join(TMP, f"{名}_{D}.npz"), allow_pickle=True); n = len(Dd["idx"])
        assert (F["idx"][:n] == Dd["idx"]).all(); cj = [fs.index(x) for x in Dd["syms"]]; 差 = {}
        for f in 字段:
            if f not in F or f not in Dd: continue
            a, b = F[f], Dd[f]; a = a[:n] if a.ndim == 1 else a[:n][:, cj]
            ok = ((a == b) | (np.isnan(a) & np.isnan(b))) if a.dtype.kind == "f" else (a == b)
            bad = np.argwhere(~ok)
            if len(bad):
                rows = sorted(set(int(r[0]) for r in bad))
                差[f] = {"不一样的格子": int(len(bad)), "最早一天": str(Dd["idx"][rows[0]]), "离砍点几个交易日": int(n - 1 - rows[0])}
        res[D] = 差 or "一模一样"
    return res

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--build":
        建(sys.argv[2], sys.argv[3], sys.argv[4]); sys.exit(0)
    os.makedirs(TMP, exist_ok=True); out = {}
    for 名 in 名单:
        try:
            for D in [END] + 砍:
                p = os.path.join(TMP, f"{名}_{D}.npz")
                if not os.path.exists(p):
                    subprocess.run([sys.executable, os.path.abspath(__file__), "--build", 名, D, p], check=True, cwd=ROOT, stderr=subprocess.DEVNULL)
            out[名] = 比(名)
        except Exception as e:
            out[名] = {"跑失败": f"{type(e).__name__}: {e}"}
        print(名, json.dumps(out[名], ensure_ascii=False), flush=True)
    json.dump(out, io.open(os.path.join(HERE, "查偷看_结果_1211.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
