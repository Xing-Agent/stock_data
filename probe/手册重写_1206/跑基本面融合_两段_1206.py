#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《785》第一步 2：基本面 23 条（能跑的 11 条 + 5 个旧版本）、融合 3 条，分两段各出一遍（引擎外脚本，engine/ 一个字节不改）。

大白话：照旧册那一轮（probe/含分红重出_1116/基本面融合_带流水_1118.py）的跑法——研发池里成交额靠前的大中盘（large_mid）、
含分红、扣成本、引擎原样——只把时间段换成两段，并且每条把三个参数点（配置里「扫参」那三档，标了 ①原著 / ②行业 / ③我们的）都跑。
  段「2015」：2015-01-01 → 2021-12-31。面板 = probe/newpool_1106（已截到 2021-12-31），套数据组 11-18 的按表折算（和技术面 2015 段同一套）。
  段「2009」：财报库只从 2009 年才有数，所以基本面这一段只能从 2009-01-01 起，到 2014-12-31（不到 6 年，只当方向）。
             面板 = 并池2004修接缝（probe/基本面跑批_1106/并池2004修接缝_1108/），套 11-23 的坏点修正，剔掉《875》那 5 只票的那几段。
             融合 3 条是纯技术，不需要财报，这一段从 2005-01-03 起跑满十年。
每条出：每年赚、最深亏、利润因子、胜率、笔数、平均仓位、随机进场 5 次（同样的进场日、拿同样天数、同样仓位，只把买哪只换成当天可选的随机一只）。
留出池不碰。2022 年以后不读。一条一个子进程，跑过的跳过。
用法：cd 仓库根 && XING_ROOT=$PWD python3 probe/手册重写_1206/跑基本面融合_两段_1206.py 2015|2009 [--one 名·点]
"""
import copy, glob, io, json, os, subprocess, sys, time, traceback, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
DIRS = ["probe/基本面跑批_1106/configs", "probe/fundamental_buildout_1030/configs_1030", "probe/新策略_1106/configs"]
END_ALL = "2021-12-31"
段表 = {"2015": ("2015-01-01", "2021-12-31"), "2009": ("2009-01-01", "2014-12-31")}
剔875 = {"WEX": "2013-04-12", "MS": "2006-01-13", "T": "2005-11-30", "MGM": "2005-04-29", "RBC": "2014-12-31"}
sys.path.insert(0, ROOT)
for d in ("probe/基本面跑批_1106", "probe/含分红重出_1116", "probe/成绩单_1122", "probe/流动性池_1114"):
    sys.path.insert(0, os.path.join(ROOT, d))

def mod(name, path):
    sp = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m

def 清单():
    import yaml
    out = []
    for d in DIRS:
        for f in sorted(glob.glob(os.path.join(ROOT, d, "*.yaml"))):
            b = os.path.basename(f)[:-5]
            if b.startswith(("_TEMPLATE", "buy_and_hold")): continue
            raw = yaml.safe_load(io.open(f, encoding="utf-8"))
            pts = raw.get("扫参") or [{"名": "唯一点", "档": "", "覆盖": {}}]
            for p in pts:
                out.append({"臂": f"{b}·{p['名']}", "配置": os.path.relpath(f, ROOT), "覆盖": p.get("覆盖") or {}, "档": p.get("档", "")})
    return out

def _设(d, path, v):
    ks = path.split("."); cur = d
    for k in ks[:-1]: cur = cur[int(k)] if isinstance(cur, list) else cur[k]
    if isinstance(cur, list): cur[int(ks[-1])] = v
    else: cur[ks[-1]] = v

def 装(段, 融合):
    import pandas as pd, numpy as np
    try: pd.set_option("future.infer_string", False)   # pandas 3 默认把文字列存成 Arrow 字符串，读财报时内存翻好几倍；旧那一轮用的 pandas 2 没有这个
    except Exception: pass
    from engine import cache, data
    if 段 == "2015":
        B = mod("B", os.path.join(ROOT, "probe/基本面跑批_1106/跑基本面_1106.py")); RC, _ = B.装层()
        import 补分红_1107 as DIV; DIV.install()
        import 按表折算_1118 as FIX; FIX.install()
        cache._PANEL = {k: v.loc[:END_ALL] for k, v in cache._PANEL.items()}
        scope = B.SCOPE; 修 = ("按表折算", FIX.拿掉)
    else:
        B9 = mod("B9", os.path.join(ROOT, "probe/基本面跑批_1106/跑基本面_2009.py"))
        B9.PERF_START = "2005-01-03" if 融合 else 段表["2009"][0]; B9.PERF_END = 段表["2009"][1]
        RC, _ = B9.装层()
        X = mod("X", os.path.join(ROOT, "probe/成绩单_1122/跑手册全套_修坏点_1123.py")); log = X.修面板()
        scope = mod("B", os.path.join(ROOT, "probe/基本面跑批_1106/跑基本面_1106.py")).SCOPE; 修 = (f"11-23 坏点修正 {len(log)} 条", None)
    # 引擎读财报时每只票每个科目都缓存、永不释放（上限 16384 条），2000 多只票在这台机器上会撑爆内存 —— 在本进程里把缓存上限调小（只影响快慢，不影响数）
    import functools
    from engine import fundamentals as _F, data as _D
    _改 = 0
    for _mn, _mod in list(sys.modules.items()):
        if _mod is None or not (_mn.startswith("engine") or getattr(_mod, "__file__", "") and "/probe/" in (_mod.__file__ or "")): continue
        for _n, _fn in list(vars(_mod).items()):
            _mx = _fn.cache_parameters().get("maxsize") or 10**9 if isinstance(_fn, functools._lru_cache_wrapper) else None
            _新 = {"_读": 96, "quarterly": 512, "ttm": 512, "quarter_frame": 256}.get(_n, 384)
            if _mx and _mx > _新 and _n not in ("_cal",):
                setattr(_mod, _n, functools.lru_cache(maxsize=_新)(_fn.__wrapped__)); _改 += 1
    # effective_date 每次都把交易日历整个转一遍 numpy，几百万次调用很慢 —— 换成同一算法的快版（结果完全一样：受理日之后的下一个交易日）
    _calnp = _F._cal().to_numpy(); _calidx = _F._cal()
    @functools.lru_cache(maxsize=None)
    def _eff(filing_ts):
        d = pd.Timestamp(filing_ts).tz_localize(None).normalize()
        pos = int(np.searchsorted(_calnp, np.datetime64(d), side="right"))
        return _calidx[pos] if pos < len(_calidx) else None
    _F.effective_date = _eff
    print(f"[缓存] 调小了 {_改} 个", file=sys.stderr, flush=True)
    s, e = 段表[段]
    if 段 == "2009" and 融合: s = "2005-01-03"
    data.PERF_START, data.PERF_END = s, e
    pm0 = cache.panel_meta
    def pm(*a, **k):
        m = pm0(*a, **k).copy()
        if "zero_bar" in m:
            z = pd.to_datetime(m["zero_bar"], errors="coerce"); m.loc[z > pd.Timestamp(e), "zero_bar"] = None
        return m
    cache.panel_meta = pm
    return RC, scope, 修, s, e

def _rss(tag):
    import resource; print(f"[内存] {tag}: {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1e6:.2f} GB", file=sys.stderr, flush=True)

def 跑一条(段, arm):
    import yaml, numpy as np, pandas as pd
    _rss("开始")
    融合 = os.path.basename(arm["配置"]).startswith("融-")
    RC, SCOPE, 修, s, e = 装(段, 融合); _rss("装完")
    from engine import matrices, cache
    from engine_v2 import chain
    import 成绩单_1122 as cj
    hold = json.load(io.open(os.path.join(ROOT, "probe/新策略_1106/holdout_newpool_1106.json"), encoding="utf-8"))
    hs = set(hold["留出池名单"])
    has = cache._PANEL["close"].loc[:e].notna().any()
    dev = [x for x in cache._PANEL["close"].columns if bool(has.get(x, False)) and x not in hs] if 段 == "2009" else [x for x in hold["研发池名单"]]
    raw = yaml.safe_load(io.open(os.path.join(ROOT, arm["配置"]), encoding="utf-8")); raw = copy.deepcopy(raw)
    for k, v in arm["覆盖"].items(): _设(raw, k, v)
    m = matrices.build(chain.ChainConfig.from_dict(copy.deepcopy(raw)).raw, dev); _rss("建完矩阵")
    RC.apply_scope(m, SCOPE)
    剔 = 0
    if 修[1] is not None: 剔 = 修[1](m)
    if 段 == "2009":
        for t, d in 剔875.items():
            if t in m.col:
                rows = m.index <= pd.Timestamp(d); m.universe[rows, m.col[t]] = False; 剔 += 1
    res = chain.run_chain(chain.ChainConfig.from_dict(copy.deepcopy(raw)), dev, s, e, m=m, total_return=True)
    L = res.ledger; _rss("跑完")
    if len(L) and (set(L["symbol"].astype(str)) & hs): raise RuntimeError("留出池漏进来")
    idx = m.index; perf = idx[(idx >= pd.Timestamp(s)) & (idx <= pd.Timestamp(e))]
    eq = res.equity.reindex(perf).ffill(); ex = res.exposure.reindex(perf).fillna(0)
    od = os.path.join(HERE, f"out_基本面融合_{段}"); os.makedirs(od, exist_ok=True)
    pd.DataFrame({"eq": eq, "expo": ex}).to_parquet(os.path.join(od, f"日线_{arm['臂']}.parquet")); L.to_csv(os.path.join(od, f"流水_{arm['臂']}.csv"), index=False)
    first = None
    if len(L): first = str(pd.to_datetime(L["entry_date"]).min().date())
    eq2 = eq.loc[first:] if first else eq
    one = {"策略": cj.成绩单(eq, L, ex), "从第一笔进场算起": cj.成绩单(eq2, L, ex) if first and len(eq2) > 260 else None}
    if len(L):
        C = cache._PANEL["close"].reindex(columns=list(m.symbols)).astype(float); U = pd.DataFrame(m.universe, index=m.index, columns=list(m.symbols))
        rs = [cj.成绩单(cj.随机进场(L, C, U, eq, 种子=k)) for k in range(5)]
        one["随机进场_5次中位"] = {k: float(np.median([x[k] for x in rs])) for k in ("每年赚pct", "最深亏损pct", "每年赚除以最深亏损", "最差一年pct")}
        one["随机进场_每年赚pct_5次"] = sorted(x["每年赚pct"] for x in rs)
    return {"臂": arm["臂"], "档": arm["档"], "配置": arm["配置"], "段": 段, "窗口": f"{perf[0].date()} → {perf[-1].date()}", "第一笔进场": first,
            "池": f"研发池内 {SCOPE}（留出池不碰）", "修正": 修[0], "剔掉的": 剔, "票数": len(dev), "结果": one}

if __name__ == "__main__":
    段 = sys.argv[1]; assert 段 in 段表
    od = os.path.join(HERE, f"out_基本面融合_{段}"); os.makedirs(od, exist_ok=True)
    L = 清单()
    if "--list" in sys.argv: print(len(L), [a["臂"] for a in L]); sys.exit(0)
    if "--one" in sys.argv:
        名 = sys.argv[sys.argv.index("--one") + 1]; arm = [a for a in L if a["臂"] == 名][0]; t = time.time()
        try: rec = 跑一条(段, arm)
        except Exception as ex_: rec = {"臂": 名, "段": 段, "跑失败": f"{type(ex_).__name__}: {ex_}", "traceback": traceback.format_exc()[-2000:]}
        rec["秒"] = round(time.time() - t, 1)
        json.dump(rec, io.open(os.path.join(od, f"成绩单_{名}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
        print(("FAIL " if "跑失败" in rec else "ok   ") + 段, 名, rec["秒"], flush=True); sys.exit(0)
    for a in L:
        if os.path.exists(os.path.join(od, f"成绩单_{a['臂']}.json")): continue
        rc = subprocess.run([sys.executable, os.path.abspath(__file__), 段, "--one", a["臂"]], cwd=ROOT).returncode
        if not os.path.exists(os.path.join(od, f"成绩单_{a['臂']}.json")):
            json.dump({"臂": a["臂"], "段": 段, "跑失败": f"子进程退出码 {rc}（多半是内存不够被杀）"}, io.open(os.path.join(od, f"成绩单_{a['臂']}.json"), "w", encoding="utf-8"), ensure_ascii=False)
            print("KILLED", 段, a["臂"], rc, flush=True)
    print("DONE", 段, flush=True)
