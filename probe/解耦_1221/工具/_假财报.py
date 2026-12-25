"""估值、财报测试用的一家假公司 ZZZ：1 亿股。mk(n=15) 是每年大约增长 15%；loss=True 是最近四季亏损。返回（数据集，最近四季净利润（亿美元））。"""
import datetime


def mk(n=15, loss=False, pe=22):
    qs = [datetime.date(2026, 9, 30)]
    while len(qs) < 12:
        d = qs[-1]; m = d.month - 3; y = d.year
        if m <= 0:
            m += 12; y -= 1
        qs.append((datetime.date(y + (m == 12), m % 12 + 1, 1)) - datetime.timedelta(1))
    g = (1 + n / 100.0) ** .25
    rev = [2000e6 / g ** i for i in range(12)]
    ni = [r * (.2 if not (loss and i < 4) else -.05) for i, r in enumerate(rev)]
    R = lambda b, ds, v: [dict(basis=b, period_end=str(d), value=str(round(x))) for d, x in zip(ds, v)]
    fq = {"fields": {"Revenue": R("quarterly", qs, rev), "NetIncome": R("quarterly", qs, ni)}}
    ys = [datetime.date(2025 - i, 12, 31) for i in range(4)]
    yr = [sum(rev[3:7]) / (1 + n / 100.0) ** i for i in range(4)]
    fa = {"fields": {"Revenue": R("annual", ys, yr), "NetIncome": R("annual", ys, [x * .2 for x in yr]) + [dict(basis="ttm", period_end=str(qs[0]), value=str(round(sum(ni[:4]))))],
                     "DilutedEPS": [dict(basis="annual", period_end=str(d), value=str(round(x * .2 / 100e6, 2))) for d, x in zip(ys, yr)]}}
    t = sum(ni[:4]); px = abs(t) / 100e6 * pe
    d, bars = datetime.date(2023, 12, 20), []
    while d <= datetime.date(2026, 12, 22):
        if d.weekday() < 5:
            bars.append(dict(date=str(d), open=px, high=px * 1.01, low=px * .99, close=px, volume=2e6))
        d += datetime.timedelta(1)
    return {"fin_ZZZ": fa, "finq_ZZZ": fq, "market_ZZZ": {"symbol": "ZZZ", "bars": bars}}, t / 1e8
