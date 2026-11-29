# -*- coding: utf-8 -*-
"""建新池子的流动性掩膜（低/中/高），先用同一段代码在旧面板上重建一遍、和库里旧掩膜逐格比，对上了才算数。
再出每年计数：池子里多少只、新加进来多少只、其中破产清零 / 被收购各多少；和主 chat 的 1,469 对账。
用法：python3 probe/补退市池_1129/建掩膜和计数_1129.py 旧|新
"""
import io, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np, pandas as pd
import 环境2004补退市_1129 as E

池 = sys.argv[1]
env = E.install(池); dev = env["dev"]
out = {"池": 池, "dev只数": len(dev), "折算": env["折算"], "拿掉只数": len(env["拿掉"])}
for 档 in ("低", "中", "高"):
    mask, info = E.流动性池(dev, 档)
    out[档] = info
    if 池 == "旧":
        old = E.掩膜("旧", 档)
        a = mask.reindex(index=old.index, columns=old.columns).fillna(False)
        out[档]["和库里旧掩膜逐格比_不一样的格子"] = int((a.to_numpy() != old.to_numpy()).sum())
        out[档]["列一样"] = list(mask.columns) == list(old.columns)
    else:
        mask.to_parquet(E.路["新"]["掩膜"](档))
    print(档, out[档], flush=True)
io.open(os.path.join(HERE, f"掩膜_{池}_自证_1129.json"), "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=1))
