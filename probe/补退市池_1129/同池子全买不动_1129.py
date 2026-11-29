# -*- coding: utf-8 -*-
"""背景尺子：同一个池子「季度等权全买、季内不动」的成绩，旧池 / 新池（照抄 环境2004_1120.宽基()）。新补的票没有分红记录，只算价格。"""
import io, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "probe/两段时间_1120"))
import 环境2004补退市_1129 as E, 环境2004_1120 as OLD
out = {}
for 池 in ("旧", "新"):
    env = E.install(池); mk = E.掩膜(池, "中"); dev = [s for s in env["dev"] if s in mk.columns]
    eq, b = OLD.宽基(dev, mk[dev]); out[池] = b; print(池, b, flush=True)
    import pandas as pd; yr = eq.resample("YE").last().pct_change(); yr.iloc[0] = eq.resample("YE").last().iloc[0] - 1
    out[池]["每年"] = {str(k.year): round(float(v) * 100, 1) for k, v in yr.items()}
io.open(os.path.join(HERE, "out_四道检查", "同池子全买不动_新旧.json"), "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=1))
