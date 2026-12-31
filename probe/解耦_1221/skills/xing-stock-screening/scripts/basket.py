"""照八套里的 ②③④⑤ 挑完股票以后，写「买哪几只、每只几股、分几次、以后怎么办」。V0.33.66（Lin 12-30：办法说买一篮子不设止损，挑票却给三只带止损，前后是两个人在说话）
数据：market_<代码> 日线（一年，8～10 只），bench = SPY 日线（两年，看大盘开关）。
params：set "2"/"3"/"4"/"5"；capital 本金（没说不放，按 10 万举例）；names {"代码":"做什么的，几个字"}；order ["代码",…] 名单先后"""
import json


def _bars(d):
    rs = (d or {}).get("bars") or (d or {}).get("data") or []
    ac = (d or {}).get("actions") or []
    ac = ac if isinstance(ac, list) else ac.get("events") or []
    out = []
    for b in rs:
        try:
            out.append([str(b.get("date") or b.get("timestamp") or b.get("time"))[:10]] + [float(b[k]) for k in ("open", "high", "low", "close")] + [float(b.get("volume") or 0)])
        except (KeyError, TypeError, ValueError):
            continue
    out.sort(key=lambda x: x[0])
    for e in ac:
        try:
            k, day = float(e.get("split_coefficient") or 0), str(e.get("effective_date"))[:10]
        except (TypeError, ValueError, AttributeError):
            continue
        if k and k != 1 and e.get("action_type") == "split":
            i = next((i for i, b in enumerate(out) if b[0] >= day), None)
            if i and out[i - 1][4] / out[i][1] > (1 + k) / 2 > 1 or i and k < 1 and out[i - 1][4] / out[i][1] < (1 + k) / 2:      # 已经复权过的不再折一遍
                for b in out[:i]:
                    for j in (1, 2, 3, 4):
                        b[j] /= k
                    b[5] *= k
    return out


def _r(x):
    return ("%.2f" % x).rstrip("0").rstrip(".")


def _day(s):
    return "%d 月 %d 日" % (int(s[5:7]), int(s[8:10]))

def _later(s, n):
    """从 s 往后 n 个月，写到上中下旬：用户要的是「哪天再买、哪天再看」（C-1231-32、37）。"""
    y, m, d = int(s[:4]), int(s[5:7]) + n, int(s[8:10])
    y, m = y + (m - 1) // 12, (m - 1) % 12 + 1
    return "%d 年 %d 月%s" % (y, m, "上旬" if d <= 10 else "中旬" if d <= 20 else "下旬")


#      叫什么           一共要几只      每只占几成  分几次  隔多久
SET = {"2": ("便宜又会赚钱", "二三十只", .05, 2, "两个月后"),
       "3": ("又便宜又在涨", "三十只以上", .03, 1, ""),
       "4": ("好公司长期拿", "八到十五只", .10, 3, "隔一两个月买一次"),
       "5": ("好公司加大盘开关", "八到十五只", .10, 3, "隔一两个月买一次")}


_FOREIGN = set("ABEV ABVX AEG AMX ARGX ASML ASR ASX ATAT BABA BBD BBVA BCE BCS BEKE BIDU BILI BMO BNS BNTX BSBR BTI BUD CHT CIG CM CNH CNI CNQ CP CRTO CVE DB E EDU ELP ENB ERIC FMX FTS FUTU GDS GGB GIB GSK HDB HIMX HMC HSAI HTHT IBN ING IQ ITUB IX JD KB KC KEP KOF KT LI LPL LU LYG MFC MFG MNSO MUFG NGG NIO NMR NOK NTES NVO NWG OMAB ONON ORIX PAC PDD PHG PKX PSO QFIN QGEN RACE RDY RELX RY SAN SAP SBS SHG SKM SLF SMFG SNY SONY SPOT STLA STM SU SUZ TAK TAL TCOM TD TM TME TRP TSM TU TV UL UMC VIPS WB WF WIT WPP XPEV YUMC ZTO".split())


_NOFIN = set("EIX WTRG DUK SO NEE AEP EXC XEL ED PEG SRE D PCG PPL FE ETR WEC ES DTE AEE CMS CNP NI LNT EVRG PNW ATO AWK OGE IDA POR UGI SWX SR NJR OGS BKH ALE NWE AVA HE NFG CWT AWR SJW AES "      # 水电
             "JPM BAC WFC C USB PNC TFC COF MTB FITB HBAN RF KEY CFG ZION CMA EWBC WAL FHN SSB PNFP BOKF CFR WBS ALLY SYF GS MS SCHW RJF LPLA IBKR HOOD SF JEF STT NTRS BK "      # 银行、券商
             "BRK.A BRK.B ALL PGR TRV CB AIG MET PRU AFL HIG ACGL RNR EG WRB CINF L LNC UNM PFG GL AIZ RGA RLI KNSL ERIE AFG ORI FNF FAF AXS ESGR THG KMPR PRI EQH CRBG JXN VOYA BHF MCY GNW".split())      # 保险


_ACCT = {"SMCI", "NVDA"}      # 账被查过、内控有重大缺陷还没查清的，不放进「好公司」名单（NVDA：2026-12-09 10-Q 披露重大内控缺陷；查清了就拿掉）


_SKIP2 = set("CTVA PLD AMT EQIX CCI SPG PSA O WELL DLR VICI AVB EQR EXR INVH MAA ARE VTR SBAC WY ESS KIM REG UDR HST CPT BXP DOC IRM GLPI WPC LAMR CBRE JLL CSGP Z OPEN COMP CWK NLY AGNC STWD RITM BXMT "
             "AXP COF DFS BX KKR APO ARES CG OWL TPG BLK BEN IVZ TROW AMP TW MKTX VIRT CBOE CME ICE NDAQ KGC B GFI AU HMY SBSW PAAS AEM WPM FNV".split())      # 地产、金融、刚分拆的、国外矿


def _m(x):
    return "{:,.0f}".format(x)


def main(data, params):
    p = json.loads(params) if isinstance(params, str) else dict(params or {})
    k = str(p.get("set") or "2").strip()
    if k not in SET:
        return {"error": "set 只能填 2、3、4、5", "怎么办": "强势成长、没说要哪种的，用 multi_levels 的 best；第 6 套要他给一只票；第 8 套不用挑。"}
    nm, need, w, times, gap = SET[k]
    said = p.get("capital") not in (None, "", 0)
    cap = float(p.get("capital") or 100000)
    names = p.get("names") or {}
    have = [x[7:] for x in data if x.startswith("market_")]
    rk = [str(x).upper() for x in p.get("rank") or []] if isinstance(p.get("rank"), list) else []      # V0.33.96（《1784》）：中英文同一时刻，7 只里只有 4 只一样；收哪几只由程序按名次点
    if rk:
        nd, seen = [str(x).upper() for x in p.get("nodata") or []], []
        sn = [str(x).upper() for x in p.get("seen") or []]      # 「接着再挑一批」：前面给过的放这里
        for x in rk:
            if x in _FOREIGN or x in _NOFIN or x in _ACCT or x in _SKIP2 or x in nd or x in sn or (x == "GOOGL" and "GOOG" in rk) or (x == "FOXA" and "FOX" in rk) or (x == "NWSA" and "NWS" in rk):
                continue
            seen.append(x)
        want = seen[:10]
        if [x for x in want if x not in have]:
            return {"🔴 先别回答，收的票和名次对不上": "这一次只放这 %d 只，按这个次序，一只不换：%s（再加 bench）。新调一次；有哪只平台说取不到，就写进 params_json 的 \"nodata\" 里再调。" % (len(want), "、".join(want))}
        have = want
    order = [str(x).upper() for x in p.get("order") or [] if str(x).upper() in have] or have
    order += [x for x in have if x not in order]
    spy = _bars(data.get("bench"))
    on = line = None
    if len(spy) >= 200:
        line = sum(b[4] for b in spy[-200:]) / 200; on = spy[-1][4] > line
    if k == "5" and on is None:
        return {"error": "没收到 SPY 的日线，开关看不了", "怎么办": "datasets 里带上 bench：SPY 日线，起点放两年前。"}
    each = cap * w; one = each / times
    rows, day = [], ""
    for s in [x for x in order if x not in _FOREIGN and x not in _NOFIN and x not in _ACCT][:14]:      # 财报不是美元的，平台算的市盈率靠不住，不放
        b = _bars(data.get("market_" + s))
        if not b:
            continue
        px = b[-1][4]; day = max(day, b[-1][0])
        n1, n = int(one // px), int(each // px)
        if n < 1:
            continue                                   # 一股都买不起的不列
        rows.append((s, str(names.get(s) or names.get(s.lower()) or ""), px, max(1, n1), n))
    if len(rows) < 3:
        return {"error": "能列的不到 3 只", "怎么办": "名单放宽一点再筛，或者本金太少：每只的钱连一股都不够，告诉他换第 8 套。"}
    N = len(rows); f = rows[0]
    ex = "" if said else "先按 10 万美元举例，"
    off = k == "5" and not on
    head = "| 股票 | 做什么的 | 最近收盘 | %s | 总共最多买 |\n|---|---|---|---|---|" % ("开关开了先买" if off else "这次先买" if times > 1 else "买多少")
    tab = "\n".join("| **%s** | %s | %s | %d 股 | %d 股 |" % (s, a or "（由你填，几个字）", _r(px), n1 if times > 1 else n, n) for s, a, px, n1, n in rows)
    sp = "标普 %s收盘 %s，最近 200 天平均 %s，在它%s %.1f%%。" % (_day(spy[-1][0]), _r(spy[-1][4]), _r(line), "上面" if on else "下面", abs(spy[-1][4] / line - 1) * 100) if line else ""
    o = []
    if off:
        o += ["**今天先不买，名单先备着。** 大盘开关是关的：%s 标普重新站上去，再照下面买。这笔钱先放短期国债（SGOV）。" % sp, ""]
    elif times > 1:
        o += ["**先买这 %d 只的第一笔，每只约 %s 美元。** %s剩下的钱%s再买。%s" % (N, _m(one), ex, gap if k == "2" else "分两次，每次隔一两个月", ("大盘开关是开的：" + sp) if k == "5" else ""), ""]
    else:
        o += ["**先买这 %d 只，每只约 %s 美元。** %s凑够三十只再停，只买几只，这套不灵。" % (N, _m(each), ex), ""]
    o += ["**名单**（用的是「%s」这套，%s收盘价）" % (nm, _day(day)), head, tab, ""]
    o += ["**怎么买**", "- **每只一样多：** 单只最多占 %d%%，也就是 %s 美元。" % (round(w * 100), _m(each))]
    if k == "2":
        o += ["- **分两次：** 这个月买一半，两个月后（%s）再买另一半。" % _later(day, 2), "- **还差几只：** 这套要买够%s，这里先给 %d 只。剩下的钱先放短期国债（SGOV），下个月再挑一批。" % (need, N)]
    elif k == "3":
        o += ["- **还差几只：** 这套要买够三十只，这里先给 %d 只，其余的接着挑。钱不够买三十只，就别用这套。" % N]
    else:
        o += ["- **分三次：** 隔一两个月买一次，不一天买完。", "- **剩下的钱：** 放短期国债（SGOV），等第二次、第三次再用。"]
    if on is False and k in ("2", "3", "4"):
        o += ["- **现在大盘偏弱：** %s第一笔可以买，后面几笔别提前。" % sp]
    sell = {"2": "一年查一次，掉出名单就换；公司开始亏钱，或者账做得不对，提前卖。", "3": "三个月查一次，掉出前三成就换。", "4": "一年看一次财报，赚钱的本事变差了才卖。", "5": "每天收盘看一眼标普，跌到 200 天平均价下面，第二天全卖，换成 SGOV；站回去再买回来。"}[k]
    tried = {"2": "2015～2021 每年约赚 13.6%，最深跌过 41%。只试了这七年", "3": "2015～2021 拿 50 只，每年约赚 15.4%，最深跌过 58%。只拿 15 只，每年只赚 2%，所以只数不能少",
             "4": "2015～2021 每年约赚 14.5%，最深跌过 39%。只算到 2019 年底，每年只有 6.6%", "5": "2015～2021，2020 年 3 月那次大跌，从最深亏四成变成只亏几个点；代价是每年少赚 5 到 14 个点"}[k]
    o += ["", "**我们试过这套：** " + tried + "。", "", "**什么时候卖：** " + sell, "**跌了怎么办：** " + ("看标普那条线，不看单只。" if k == "5" else "不设止损，靠买得散来扛，所以不能只买两三只。"), "",
          "**怎么挑的：** " + {"2": "大公司、去年赚钱，用本钱赚钱的本事强（100 块本钱一年赚 15 块以上），按市盈率从低到高排。银行、保险、水电不算。",
                            "3": "赚钱、市盈率低，又已经开始涨的，按半年涨幅排。",
                            "4": "大公司，100 块本钱一年赚 15 块以上，每卖 100 块能留下 10 块以上，价钱没贵得离谱。",
                            "5": "大公司，100 块本钱一年赚 15 块以上，每卖 100 块能留下 10 块以上，价钱没贵得离谱。"}[k] + "这里筛的条件，比试的时候简单一点，成绩会有出入。"]
    q1 = ("**现在先别买，开关是关的。** %s等标普站上去，%s 先买 %d 股。" % (sp, f[0], f[3])) if off else \
         "**能买，先买 %d 股，约 %s 美元。** %s 最近收盘 %s。这套不等跌回来，也不设止损，靠买得散、分几次买。总共最多 %d 股，别超过账户的 %d%%。" % (f[3] if times > 1 else f[4], _m((f[3] if times > 1 else f[4]) * f[2]), f[0], _r(f[2]), f[4], round(w * 100))
    return {"回答就照这个写（整份照抄，表里「由你填」的填上，几个字）": "\n".join(o),
            "最后给这几条下一步（照抄）": "→ 第一只现在能买吗？买多少？\n→ 要是买完就跌，怎么办？\n→ " + ("开关什么时候会开？" if off else "接着再挑一批，凑够数？" if said else "按 5 万美元，重新算一遍？"),
            "这段对话后面都按这套答，不换成等回踩、带止损的那种买法": {
                "他问第一只能不能买、买多少（别的一只，换成表里那一行的数）": q1,
                "他问跌了怎么办": "**不用动。** " + ("只看标普那条线：标普没跌破，个股跌了也拿着；跌破了，全卖。" if k == "5" else "这套本来就不设止损，一只最多占 %d%%，它跌掉一半，整个账户也只少 %.1f%%。" % (round(w * 100), w * 50)) + ("要动，只有一种情况：公司开始亏钱，或者账有问题。" if k in ("2", "3") else "要动，只有一种情况：赚钱的本事变差了。" if k == "4" else ""),
                "🔴 他说买好了，记完账，下面这几行一行不少照抄（放在「→ 」前面）": "\n".join(
                    (["- **下次哪天买：** %s，每只再买另一半；另外 %s，再挑一批，凑够%s。" % (_later(day, 2), _later(day, 1), need)] if k == "2" else
                     ["- **下次哪天买：** 尽快把三十只凑够，没凑够这套不灵。"] if k == "3" else
                     ["- **下次哪天买：** 第二份 %s，第三份 %s。" % (_later(day, 1), _later(day, 3))]) +
                    ["- **下次哪天看：** " + {"2": "%s，查一次名单，掉出去的换掉；中间只看公司有没有开始亏钱、账有没有问题。" % _later(day, 12),
                                             "3": "%s，掉出前三成的换掉。" % _later(day, 3),
                                             "4": "%s，看一次年报，赚钱的本事变差了才卖。" % _later(day, 12),
                                             "5": "每天收盘看一眼标普，跌破最近 200 天的平均价，第二天全卖。"}[k],
                     "- **剩下的钱：** 先放短期国债（SGOV）。"])}}
