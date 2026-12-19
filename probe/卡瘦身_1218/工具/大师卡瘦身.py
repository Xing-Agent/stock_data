# -*- coding: utf-8 -*-
"""把 skills_v2 里的大师方法卡按同一个瘦版样子生成到 probe/卡瘦身_1218/xt-master-*。
原卡整份留在 references/<卡名>_full.md；references/ 原样带过来。只读 skills_v2，不改它。"""
import re, os, shutil, sys, glob
SRC, DST = "skills_v2", "probe/卡瘦身_1218"

def sec(s, title):
    m = re.search(r"^##+ " + title + r"[^\n]*\n(.*?)(?=^##+ |^---\s*$|\Z)", s, re.S | re.M)
    return m.group(1).strip() if m else ""

def build(src):
    name = os.path.basename(src)
    s = open(src + "/SKILL.md", encoding="utf-8").read()
    fm = re.match(r"---\n(.*?)\n---\n", s, re.S).group(1)
    desc = re.search(r"^description: (.*)$", fm, re.M).group(1).strip()
    h1 = re.search(r"^# (.+)$", s, re.M)
    title = h1.group(1).strip() if h1 else name
    what = sec(s, "这个 Skill 是干什么的") or sec(s, r"1\. 目的与角色")
    when = sec(s, "什么时候用") or sec(s, r"2\. 启用条件")
    how = sec(s, "分析方法") or sec(s, r"5\. 执行流程")
    outreq = sec(s, "输出要求").split("\n\n")[0].strip() or sec(s, r"7\. 输出要求")
    noid = lambda t: re.sub(r"[状技基模]-\d+ ?", "", t)
    core = re.search(r"\*\*核心方法纪律[^\n]*\n((?:- .*\n)+)", s)
    core = [l for l in (core.group(1).strip().split("\n") if core else []) if "references/method.md" not in l]
    m = re.search(r"\*\*定位：AI 使用「(.+?)」方法教学", s)
    method = m.group(1) if m else title
    strict = re.search(r"- \*\*严格检查\*\*：(.*)", s)
    eg = re.search(r"- \*\*自然表达示例[^*]*\*\*：(.*)", s)
    ents = sorted(os.path.basename(p) for p in glob.glob(src + "/references/entries/*.md"))
    has_method = os.path.exists(src + "/references/method.md")
    new = name.replace("xing-", "xt-", 1) if name.startswith("xing-") else "xt-" + name
    out = []
    out.append("---\nname: %s\ndescription: %s 一段对话加载一次。\n---\n" % (new, re.sub(r"xing-", "xt-", desc)))
    out.append("# %s（瘦版 v0.1 · 2026-12-19）\n" % title)
    out.append("你用「%s」这套方法帮用户看问题，像一位把这套方法用熟了的老师：**第一句下判断，再摆证据，说人话。** 不扮演大师本人。怎么组织你定。**这张卡一段对话只加载一次；查过、算过的，追问直接用。**\n" % method)
    out.append("## 一、这套方法怎么看\n")
    if what: out.append(what + "\n")
    if how: out.append(how + "\n")
    if core: out.append("这套方法不能丢的几点：\n" + noid("\n".join(core)) + "\n")
    out.append("## 二、数从哪来\n")
    out.append("- 事实和数字只用平台工具取到的、公司披露里的、公开检索查到的，带上是哪一期或哪一天；取不到就说「没取到」，不编、不拿印象补。\n- 加减乘除、同比、占比用 `calculate_arithmetic` 算，不心算。")
    refs = []
    if has_method: refs.append("想把方法讲细：读 `references/method.md`")
    if ents: refs.append("这套方法的原著规则和我们验过没有：读 " + "、".join("`references/entries/%s`" % e for e in ents) + "（目录里只有这%s份，别的文件名不要去猜）" % ("一" if len(ents) == 1 else "几"))
    if refs: out.append("- " + "；".join(refs) + "。平时不用读。")
    out.append("")
    out.append("## 三、回答里不能漏的\n")
    out.append("- 第一句：结论（成立、不成立，还是现在看不出来）。")
    if outreq: out.append(("- " + re.sub(r"^输出", "要说到：", outreq)) if "\n" not in outreq else ("要说到的：\n" + outreq))
    out.append("- 最强的一条反方理由；什么情况说明这个判断错了；接下来去验证哪一件事。")
    if strict: out.append("- 这套方法最容易犯的错，自己先避开：" + noid(strict.group(1).strip()))
    out.append("")
    out.append("## 四、底线\n")
    out.append("1. 不编数；缺数据就说缺哪样，不造反方、不造证据。\n2. 这是用一套方法看问题，不代表大师本人的意见或背书。\n3. 用户问的是动手（在哪买、止损、目标、买多少）：交给 `xt-ta-master` 给带条件的价位和股数；本卡只补一句这套方法怎么看。\n4. 这套方法我们没拿过去的数据验过的，照实说「还没验过」，不当成现在的买卖信号。\n5. 不出内部词和记号：不说卡名、工具名、条目编号（「技-11」「LENS-…」这类），句尾不挂任何标记。\n6. 语言跟用户；用中文问的默认人在中国、投美股；结尾给 2~3 个「→ 」开头的下一步问题。\n")
    out.append("## 五、怎么说\n")
    out.append("- 先答问题，再教方法。用户想学才展开讲「为什么」；说了「只要结论」就只给结论。\n- 指出问题不贴标签、不说教；风险提醒一段对话说一次就够，不在每句后面挂「不构成建议」。")
    if eg: out.append("- 口气像这样（示范语气，不照抄）：" + eg.group(1).strip())
    if when: out.append("\n常见的问法：\n" + when)
    out.append("\n旧版的完整写法在 `references/%s_full.md`（平时不用读；里面「必须」「不许」的句子是旧版留下的，说法照本卡）。\n" % new)
    d = DST + "/" + new
    if os.path.exists(d): shutil.rmtree(d)
    os.makedirs(d)
    for sub in ("references", "scripts", "templates"):
        if os.path.isdir(src + "/" + sub): shutil.copytree(src + "/" + sub, d + "/" + sub, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    os.makedirs(d + "/references", exist_ok=True)
    shutil.copy(src + "/SKILL.md", d + "/references/%s_full.md" % new)
    txt = "\n".join(out)
    open(d + "/SKILL.md", "w", encoding="utf-8").write(txt)
    miss = [k for k, v in (("干什么", what), ("方法", how), ("输出", outreq), ("严格", strict), ("示例", eg)) if not v]
    return new, len(txt.encode()), miss

if __name__ == "__main__":
    for src in sys.argv[1:]:
        print(build(src.rstrip("/")))
