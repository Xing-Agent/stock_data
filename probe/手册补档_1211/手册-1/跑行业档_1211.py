#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《1033》手册-1：基-4 / 基-5 / 基-6 的「行业做法」那一档（排名前 20%、掉出就卖），引擎外补齐。engine/ 一个字节不改。

大白话：《788》里这三条的行业档没成绩，因为 10 月那一轮配置用的两条规则（「神奇公式排名前 X%」「掉出筛选就卖」）引擎没有。
  现在的做法：
  ① 「掉出就卖」用基本面那一层已有的「不再满足就卖」（fund_rule_fails），检查日上排名不在前 X% 就卖；
  ② 低市盈率、收购者倍数的「后 X%」引擎本来就有（pe_rank_bottom / ev_ebit_rank_bottom）；
  ③ 神奇公式「排名前 X%」在本进程里补一条规则：两个原著指标（资本回报率、盈利收益率）各排名次、名次相加，
     在当天算得出两个指标的票里取最靠前的 X%（和原著那档用的「名次相加」排序是同一套算法）。
  其余（池子、含分红、扣成本、30 只等权、名额不够时按指标排序、只读到 2021-12-31）和《788》完全一样——
  直接借用 probe/手册重写_1206/跑基本面融合_两段_1206.py 的装载和成绩单。
我们填的数：分位 10 / 20 / 30（相邻三档，检查日都按季度）；20% 那档另跑每月、每天检查各一遍。
用法：cd 仓库根 && XING_ROOT=$PWD python3 probe/手册补档_1211/手册-1/跑行业档_1211.py 2015|2009 [--one 名 | --对账]
"""
import io, json, os, sys, time, traceback, subprocess, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sp = importlib.util.spec_from_file_location("R", os.path.join(ROOT, "probe/手册重写_1206/跑基本面融合_两段_1206.py"))
R = importlib.util.module_from_spec(sp); sp.loader.exec_module(R)
R.HERE = HERE                                   # 成绩单写到本目录 out_基本面融合_{段}/

_原装 = R.装
def 装(段, 融合):
    out = _原装(段, 融合)
    from engine import matrices as M
    import numpy as np, pandas as pd
    import 策略零件_1106 as P
    上一层 = M._universe_rule_mask
    def 规则(rule, syms, index):
        if rule.get("type") == "magic_formula_rank_top":
            syms = list(syms)
            roc = P.值面板(M, "roc", syms); ey = P.值面板(M, "ey", syms)
            ok = roc.notna() & ey.notna()
            r1 = roc.where(ok).rank(axis=1, ascending=False); r2 = ey.where(ok).rank(axis=1, ascending=False)
            sc = -(r1 + r2)                                    # 名次相加，越小越好
            top = float((rule.get("params") or {}).get("rank_top_pct", 20)) / 100
            m = (sc.notna() & (sc.rank(axis=1, pct=True) >= 1 - top)).fillna(False)
            return M._as_bool(m.reindex(index=index, columns=syms).fillna(False))
        return 上一层(rule, syms, index)
    M._universe_rule_mask = 规则
    return out
R.装 = 装

def 清单():
    out = []
    for f in sorted(os.listdir(os.path.join(HERE, "configs"))):
        if f.endswith(".yaml"):
            n = f[:-5]; out.append({"臂": n, "配置": os.path.relpath(os.path.join(HERE, "configs", f), ROOT), "覆盖": {}, "档": "②行业做法"})
    return out

if __name__ == "__main__":
    段 = sys.argv[1]; assert 段 in R.段表
    od = os.path.join(HERE, f"out_基本面融合_{段}"); os.makedirs(od, exist_ok=True)
    if "--对账" in sys.argv:          # 用本脚本（含新规则层）复现《788》里德雷曼原著那一点，必须一字不差
        arm = [a for a in R.清单() if a["臂"] == "基-5_德雷曼低市盈率·中位50"][0]
        rec = R.跑一条(段, arm); rec["说明"] = "对账：本脚本复现《788》基-5 中位50"
        json.dump(rec, io.open(os.path.join(od, "对账_基-5_德雷曼低市盈率·中位50.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
        print("对账完", flush=True); sys.exit(0)
    L = 清单()
    if "--one" in sys.argv:
        名 = sys.argv[sys.argv.index("--one") + 1]; arm = [a for a in L if a["臂"] == 名][0]; t = time.time()
        try: rec = R.跑一条(段, arm)
        except Exception as ex_: rec = {"臂": 名, "段": 段, "跑失败": f"{type(ex_).__name__}: {ex_}", "traceback": traceback.format_exc()[-2000:]}
        rec["秒"] = round(time.time() - t, 1)
        json.dump(rec, io.open(os.path.join(od, f"成绩单_{名}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
        print(("FAIL " if "跑失败" in rec else "ok   ") + 段, 名, rec["秒"], flush=True); sys.exit(0)
    only = [x for x in sys.argv[2:] if not x.startswith("--")]
    for a in L:
        if only and a["臂"] not in only: continue
        if os.path.exists(os.path.join(od, f"成绩单_{a['臂']}.json")): continue
        rc = subprocess.run([sys.executable, os.path.abspath(__file__), 段, "--one", a["臂"]], cwd=ROOT, stderr=subprocess.DEVNULL).returncode
        if rc != 0: print("KILLED", 段, a["臂"], rc, flush=True)
    print("DONE", 段, flush=True)
