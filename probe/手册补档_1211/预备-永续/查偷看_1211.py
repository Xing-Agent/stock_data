#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《1036》第 2 件 · 查偷看：新装的零件（走势模板、大盘条件、财报增长）只用当天及以前的数？
办法照《786》：把行情砍在某一天、重算，砍点以前的每一格一个都不许变。砍在三个日子。
只查新装的零件；技-5 的 VCP 本身、技-4 杯柄、技-11 弹簧的进场信号《786》已经查过（技-5 用不偷看写法）。
用 2015–2021 的环境（面板截到 2021-12-31）。"""
import io, json, os, sys, importlib.util
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sp = importlib.util.spec_from_file_location("R", os.path.join(HERE, "跑_1211.py")); R = importlib.util.module_from_spec(sp); sp.loader.exec_module(R)


class 假:
    pass


def 切(m, n):
    f = 假()
    for k in ("open", "high", "low", "close", "universe", "regime", "entry"):
        setattr(f, k, getattr(m, k)[:n])
    f.index = m.index[:n]; f.symbols = m.symbols
    return f


def main():
    import yaml, copy
    E = R.环境("一", False)
    from engine import matrices
    from engine_v2 import chain
    raw = yaml.safe_load(io.open(os.path.join(R.ROOT, "engine/configs", "技-4-原著-中值.yaml"), encoding="utf-8"))
    m = matrices.build(chain.ChainConfig.from_dict(copy.deepcopy(raw)).raw, E["dev"])
    mk = E["mk"]; m.universe = m.universe & mk.reindex(index=m.index, columns=list(m.symbols)).fillna(False).to_numpy(dtype=bool)
    砍点 = ["2017-06-30", "2019-03-29", "2020-03-20"]
    零件 = {
        "走势模板RS70": lambda x: R.走势模板(x, 70, 1),
        "走势模板RS90": lambda x: R.走势模板(x, 90, 1),
        "大盘上方200": lambda x: R.大盘行(x, ("上方", 200)),
        "大盘上方且向上200": lambda x: R.大盘行(x, ("上方且向上", 200)),
        "大盘下方150": lambda x: R.大盘行(x, ("下方", 150)),
        "财报季度": lambda x: R.财报增长(x, True),
        "财报季度加三年": lambda x: R.财报增长(x, False),
    }
    res = {}
    for 名, f in 零件.items():
        全 = f(m); res[名] = {"全段为真的格子": int(np.asarray(全).sum())}
        for d in 砍点:
            n = int(m.index.searchsorted(pd.Timestamp(d), side="right"))
            半 = f(切(m, n))
            a, b = np.asarray(全)[:n], np.asarray(半)
            res[名][d] = {"砍点前格子数": int(a.size), "不一样的格子": int((a != b).sum())}
        print(名, res[名], flush=True)
    json.dump(res, io.open(os.path.join(HERE, "out", "查偷看_结果_1211.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
