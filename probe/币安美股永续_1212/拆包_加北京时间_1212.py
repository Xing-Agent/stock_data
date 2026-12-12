# 拆浏览器打的包 → market_ext_1105/币安美股永续_1212/<代码>/<周期>.csv.gz，加一列北京时间；顺手数断档
import sys, gzip, io, os, json, pandas as pd
OUT = 'market_ext_1105/币安美股永续_1212'
STEP = {'5m': 300_000, '15m': 900_000, '1h': 3_600_000, '1d': 86_400_000, '标记价格1h': 3_600_000}
rows = []
for p in sys.argv[1:]:
    b = open(p, 'rb').read(); i = 0
    while i < len(b):
        j = b.index(b'\n', i); name = b[i:j].decode(); k = b.index(b'\n', j + 1); n = int(b[j + 1:k]); data = b[k + 1:k + 1 + n]; i = k + 1 + n
        if name == '_stat.json':
            json.dump(json.loads(data), open('probe/币安美股永续_1212/取数统计_1212.json', 'w'), ensure_ascii=False); continue
        sym, kind = name.split('/')
        df = pd.read_csv(io.BytesIO(gzip.decompress(data)))
        tcol = 'calc_time' if kind == '资金费' else 'open_time'
        if tcol not in df.columns:  # 个别老文件没有表头
            df = pd.read_csv(io.BytesIO(gzip.decompress(data)), header=None)
            df.columns = (['calc_time', 'funding_interval_hours', 'last_funding_rate'] if kind == '资金费' else
                          ['open_time', 'open', 'high', 'low', 'close', 'volume', 'close_time', 'quote_volume', 'count', 'taker_buy_volume', 'taker_buy_quote_volume', 'ignore'][:df.shape[1]])
        df = df.drop_duplicates(tcol).sort_values(tcol)
        df.insert(1, '北京时间', pd.to_datetime(df[tcol], unit='ms', utc=True).dt.tz_convert('Asia/Shanghai').dt.strftime('%Y-%m-%d %H:%M'))
        os.makedirs(f'{OUT}/{sym}', exist_ok=True)
        fn = f'{OUT}/{sym}/{kind}.csv.gz'
        with gzip.GzipFile(fn, 'wb', mtime=0) as fh: fh.write(df.to_csv(index=False).encode())
        gaps = 0; maxgap = 0
        if kind in STEP:
            d = df[tcol].diff().dropna(); st = STEP[kind]
            gaps = int((d > st).sum()); maxgap = float(d.max() / st) if len(d) else 0
        rows.append(dict(代码=sym, 周期=kind, 根数=len(df), 起=df['北京时间'].iloc[0], 止=df['北京时间'].iloc[-1], 断档次数=gaps, 最长断档_根=round(maxgap, 1)))
pd.DataFrame(rows).sort_values(['代码', '周期']).to_csv(f'{OUT}/每个合约每个周期.csv', index=False, encoding='utf-8-sig')
print(len(rows))
