# -*- coding: utf-8 -*-
"""池子里每只票的 SEC 行业码（SIC）。来源：universe_1107 的 cik → SEC submissions 的 sic。
退市重名票（X__年月）取那个年月以前最近一年的 cik。注意：SIC 是 SEC 现在登记的码（公司改过行业的会用最后一个），是个已知的小偷看。"""
import os, glob, gzip, json, numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
def 行业码(syms):
    sic = {}
    for f in ["sec_submissions_4028_1103.json.gz", "sec_submissions_new394_1104.json.gz"]:
        for k, v in json.load(gzip.open(os.path.join(ROOT, "probe/fund_expand_1103/raw", f))).items(): sic[int(k)] = v.get("sic") or None
    uu = pd.concat([pd.read_csv(f, usecols=["year", "ticker", "cik"]) for f in sorted(glob.glob(os.path.join(ROOT, "universe_1107/universe_20*.csv.gz")))]).dropna()
    uu = uu[uu.year <= 2021]; g = {k: v.sort_values("year") for k, v in uu.groupby("ticker")}
    out = []
    for s in syms:
        s = str(s); base, yr = (s.split("__")[0], int(s.split("__")[1][:4])) if "__" in s else (s, 9999)
        v = g.get(base); c = None
        if v is not None:
            v = v[v.year <= yr]
            if len(v): c = int(v.cik.iloc[-1])
        x = sic.get(c) if c else None
        out.append(int(x) if x and str(x).isdigit() and int(x) > 0 else -1)
    return np.array(out)
if __name__ == "__main__":
    for seg in "一二":
        syms = np.load(os.path.join(ROOT, f"probe/大盘强弱换尺子_1201/数_{seg}.npz"), allow_pickle=True)["syms"]
        s = 行业码(syms); dl = np.array(["__" in str(x) for x in syms])
        ev = pd.read_parquet(os.path.join(ROOT, f"probe/大盘强弱换尺子_1201/突破_{seg}.parquet"))
        print(seg, "票", len(s), "有码", (s > 0).mean().round(3), "退市票有码", (s[dl] > 0).mean().round(3) if dl.any() else "-", "事件有码", (s[ev.j.to_numpy()] > 0).mean().round(3))
