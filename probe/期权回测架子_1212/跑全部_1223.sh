S=SPY,QQQ,AAPL,MSFT,NVDA,TSLA,AMZN,META,AMD,JPM; D=/home/claude/stock_data/market_ext_期权_1212
for z in 1000000 100000; do for p in 中 低 高; do
  n=$([ $z = 1000000 ] && echo 100万 || echo 10万)
  python 跑真数据.py --数据 $D --标的 $S --资金 $z --价差档 $p --出 out_真_10只_${p}_${n} > log_10_${p}_${n}.txt 2>&1
done; done
python 跑真数据.py --数据 $D --标的 $S --资金 1000000 --价差档 中 --不要放量 --出 out_真_10只_中_100万_不要放量 > log_10_中_100万_不要放量.txt 2>&1
python 跑真数据.py --数据 $D --标的 $S --资金 1000000 --价差档 中 --次日成交 --出 out_真_10只_中_100万_次日成交 > log_10_中_100万_次日成交.txt 2>&1
echo ALLDONE > 全部跑完.txt
