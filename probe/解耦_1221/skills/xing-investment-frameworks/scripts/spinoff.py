# -*- coding: utf-8 -*-
"""分拆 / 并购「各值多少」：调 calc_valuation 的分拆估值，再把回答的骨架一起写好。模型把「中文」原样放进回答，再往骨架里填事实。
用法：main(data, params)，params 和 calc_valuation 的 sotp 一样（segments、unit、shares、debt、cash……），另外可给：
  company 公司名；new_companies 拆成哪几家（["A","B"]）
脚本没算出数时，「中文」只说没算出来、缺什么，并写明不能拿市值顶替。
"""
import calc_valuation

FORCED = ("【谁可能被迫卖】① 指数基金：拆出来的新公司要是不在原来的指数里、或者市值太小，跟踪那个指数的基金只能卖掉；"
          "② 只拿大盘股或只拿某个行业的机构：新公司不合它的规矩，也只能卖；③ 不想要新股的老股东：分到的股票当成零头卖掉。"
          "这些卖压和公司好坏没关系，通常集中在分拆刚生效的那一段（具体多久看这次的公告和指数调整日期）。")
RELEASE = "【价值靠什么释放】（填：管理层更专注、各自的倍数重估、被迫卖压结束；再写一句什么情况释放不了：比如新公司负债太重、拆完各自没竞争力）"
STRUCT = "【交易结构】（填：拆成哪几家、各带走什么业务和负债、时间、每股老股换几股新股；查不到的标「待核实」）"


def main(data=None, params=None):
    p = dict(params or {}); p["tool"] = "sotp"
    name = p.pop("company", None) or "这家公司"; news = p.pop("new_companies", None)
    try:
        r = calc_valuation.main(data, p)
    except Exception as e:
        r = {"error": str(e)}
    val = r.get("中文") if isinstance(r, dict) else None
    if not val or r.get("error") or "一块都算不了" in val or "要传 segments" in val:
        why = (r.get("原因") or r.get("error") or val or "脚本没返回结果") if isinstance(r, dict) else "脚本没返回结果"
        zh = ("【估值】这次分拆估值没算出来（%s）。所以这次不给「各值多少」的区间；现在的市值不是估值，不能拿来顶替。" % why)
    else:
        zh = "【估值】" + val
    zh = "\n".join([STRUCT if not news else STRUCT.replace("拆成哪几家", "拆成 %s" % "、".join(map(str, news))), FORCED, RELEASE, zh])
    out = {"中文": zh, "English": (r.get("English") if isinstance(r, dict) else "") or "SOTP not computed.", "算出来的": r.get("算出来的") if isinstance(r, dict) else None}
    return out
