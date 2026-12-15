# -*- coding: utf-8 -*-
"""样机自测：留下来的每一项和整份输出里同一项逐字相同（同样去掉英文、去掉固定说明后比）；报每类题读多少字。"""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import 关键位输出_量一量 as M
import 关键位_按题瘦身_样机 as S

def data(sym, asof):
    dd, acts = M.daily(sym)
    return {"market": {"bars": [b for b in dd if b["date"] <= asof], "actions": acts}, "intraday": {"bars": [b for b in M.m5(sym) if b["date"][:10] <= asof]}}

def sub_ok(small, big):
    if isinstance(small, dict):
        return isinstance(big, dict) and all(k in big and sub_ok(v, big[k]) for k, v in small.items())
    return small == big

bad = 0; rows = []
for sym, asof, tag in M.CASES[:4]:
    d = data(sym, asof); full = M.K.main(json.loads(json.dumps(d)), {"symbol": sym, "as_of": asof})
    ref = S._drop_fixed(S._lang(full, "zh"))
    sizes = {"现在（整份）": len(json.dumps(full, ensure_ascii=False))}
    for need in ("buy", "short", "stop", "price", "levels", "full", "乱写"):
        o = S.main(json.loads(json.dumps(d)), {"symbol": sym, "as_of": asof, "need": need})
        ok = sub_ok(o, ref); bad += not ok
        sizes[need] = len(json.dumps(o, ensure_ascii=False))
    o = S.main(json.loads(json.dumps(d)), {"symbol": sym, "as_of": asof, "need": "full", "lang": "both", "keep_fixed": True})
    same_full = o == full; bad += not same_full
    rows.append((sym, asof, tag, sizes, same_full))
print("| 例子 | 现在（整份） | buy | short | stop | price | levels | full（只去英文和固定说明） | 认不出的 need | need=full+both+keep_fixed 和现在逐字相同 |")
print("|---|---|---|---|---|---|---|---|---|---|")
for sym, asof, tag, s, same in rows:
    print("| %s %s（%s） | %s | %s | %s |" % (sym, asof, tag, "{:,}".format(s["现在（整份）"]), " | ".join("{:,}".format(s[k]) for k in ("buy", "short", "stop", "price", "levels", "full", "乱写")), "是" if same else "否"))
print("\n留下的每一项和整份里同一项逐字相同：", "全部对上" if not bad else "有 %d 处对不上" % bad)
