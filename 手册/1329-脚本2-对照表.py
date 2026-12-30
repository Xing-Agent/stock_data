# 1329 第二步：照 Gemini 的定义、去掉一条、最宽、随便哪天，列成对照表（读 1329-脚本.py 存的每天表）
import pandas as pd, numpy as np
OUT = '手册/1329-输出/'
rows = []
for name, f in [('TQQQ 永续', '永续_TQQQ_每天.csv'), ('SOXL 永续', '永续_SOXL_每天.csv'), ('QQQ 永续', '永续_QQQ_每天.csv'), ('QQQ 现货 16-21', '现货QQQ_2016_2021_每天.csv')]:
    x = pd.read_csv(OUT + f)
    a = x.atr
    x['pre_rng'] = (x.pre_h - x.pre_l) / a                      # 只看 04:00-09:30
    x['h1_eff'] = (x.h1_c - x.h1_o).abs() / (x.h1_h - x.h1_l)   # 开盘首小时走得直不直
    x['rvol'] = x.obs_vol / x.obs_vol.rolling(20).median().shift()
    G = {
        '照 Lin 的前提（碰支撑 0.25ATR 内、守住）': x.touch & x.hold,
        '照 Gemini 的定义（碰支撑 0.1ATR 内、收在支撑上、缩量）': (x.obs_l <= x.sup + 0.1 * a) & (x.obs_c >= x.sup) & (x.rvol < 0.85),
        '去掉「守住」（只要碰了支撑）': x.touch,
        '去掉「缩量」（Gemini 定义不看量）': (x.obs_l <= x.sup + 0.1 * a) & (x.obs_c >= x.sup),
        '最宽（离支撑 0.5ATR 内就算）': (x.obs_l <= x.sup + 0.5 * a),
        '在中间晃（Gemini 的对照 A）': x.mid,
        '随便哪天': pd.Series(True, index=x.index),
    }
    for g, m in G.items():
        y = x[m.fillna(False)]
        if len(y) == 0: rows.append(dict(票=name, 组=g, 次数=0)); continue
        rows.append(dict(票=name, 组=g, 次数=len(y),
                         盘前04到0930振幅_ATR=round(y.pre_rng.median(), 2),
                         整个观察窗振幅_ATR=round(y.obs_rng.median(), 2),
                         开盘首小时振幅_ATR=round(y.h1_rng.median(), 2),
                         首小时走得直不直=round(y.h1_eff.median(), 2),
                         开盘后走出方向=f'{y.dir_after.mean():.0%}',
                         收红=f'{y.up_after.mean():.0%}'))
t = pd.DataFrame(rows); t.to_csv(OUT + '对照表.csv', index=False); print(t.to_string())
