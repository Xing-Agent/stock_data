# -*- coding: utf-8 -*-
"""跑批-6 · 样机（只为证明方案行得通，不进卡）：key_levels.main 照常全算，最后按「这题是哪一类」只把用得上的几项交给模型。
算数一个字没动 —— 先整份算完，再挑；留下来的每一项和整份输出里的同一项逐字相同（自测里逐项比过）。

params 里多两个（主-策略要是采用，就写进卡里那三行模板的 params_json）：
  need  这题是哪一类：buy（能不能买 / 做多）、short（能不能空）、stop（拿着多单问止损放哪）、price（只问现在多少钱、涨跌多少）、
        levels（问支撑压力在哪）、full（全要，和现在一样）。没给或认不出 → full，和现在完全一样，不会少东西。
  lang  zh（默认）只给中文那一份；en 只给英文；both 两份都给（和现在一样）。
每次都一样的写法说明（「回答照这个顺序写」「先看这一句」「怎么写」）不再随输出给，改写进卡里一次（样机里用 keep_fixed=true 可以留着）。
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "skills_v2", "xing-ta-master", "scripts"))
import key_levels as K

# 每类题要哪几块（按 key 的开头认）
总是要 = ("现价这一句", "数据到", "最新收盘", "ATR14", "数据提醒", "数据指纹")
要 = {
    "buy":    总是要 + ("日线行情", "主做", "大周期体检", "下跌行情里用户问", "计划:long"),
    "short":  总是要 + ("日线行情", "主做", "大周期体检", "计划:short"),
    "stop":   总是要 + ("日线行情", "上方阻力", "下方支撑", "用户拿着多单问"),
    "price":  总是要 + ("涨跌",),
    "levels": 总是要 + ("日线行情", "主做", "箱体", "上方阻力", "下方支撑"),
}
固定说明 = ("回答照这个顺序写", "先看这一句", "怎么写")


def _lang(x, lang):
    if lang == "both":
        return x
    drop = "English" if lang == "zh" else "中文"
    if isinstance(x, dict):
        return {k: _lang(v, lang) for k, v in x.items() if k != drop}
    if isinstance(x, list):
        return [_lang(v, lang) for v in x]
    return x


def _drop_fixed(x):
    if isinstance(x, dict):
        return {k: _drop_fixed(v) for k, v in x.items() if not k.startswith(固定说明)}
    if isinstance(x, list):
        return [_drop_fixed(v) for v in x]
    return x


def main(data, params=None):
    p = K._as_params(params)
    need = str(p.pop("need", "full")).lower(); lang = str(p.pop("lang", "zh")).lower(); keep_fixed = bool(p.pop("keep_fixed", False))
    full = K.main(data, p)
    if "error" in full:
        return full                       # 报错原样给，不挑
    if need not in 要:
        out = dict(full)                  # 认不出这题是哪类 → 全给，和现在一样
    else:
        out = {}
        for k, v in full.items():
            if k == "计划":
                sides = {s: pv for s, pv in v.items() if ("计划:" + s) in 要[need]}
                if sides:
                    out[k] = sides
            elif k.startswith(要[need]):
                out[k] = v
    if lang in ("zh", "en"):
        out = _lang(out, lang)
    if not keep_fixed:
        out = _drop_fixed(out)
    return out
