#!/usr/bin/env python3
"""流动性前瞻监测体系 - 数据采集管线
全部免费公共源：FRED(fredgraph.csv，免key) + OECD经FRED的各国央行政策利率。
每个任务独立 try/except，失败不阻塞，输出 rawdata/<id>.csv (date,value)。
"""
import os, sys, time, io, csv, subprocess
from concurrent.futures import ThreadPoolExecutor

BASE = os.environ.get("LQM_BASE", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW  = os.environ.get("LQM_DATA", os.path.join(BASE, "rawdata"))
os.makedirs(RAW, exist_ok=True)

FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"

# (series_id, 说明, 频率)
FRED_SERIES = [
    # ── 层1：市场定价 ──
    ("DFF",        "联邦基金有效利率", "d"),
    ("DFEDTARU",   "FFR目标区间上限", "d"),
    ("DFEDTARL",   "FFR目标区间下限", "d"),
    ("DGS3MO",     "3个月美债收益率", "d"),
    ("DGS1",       "1年期美债收益率", "d"),
    ("DGS2",       "2年期美债收益率", "d"),
    ("DGS10",      "10年期美债收益率", "d"),
    ("T5YIE",      "5年期盈亏平衡通胀", "d"),
    ("T5YIFR",     "5y5y远期通胀预期", "d"),
    # ── 层2：联储反应函数 ──
    ("PCEPILFE",   "核心PCE物价指数的", "m"),
    ("PCEPI",      "PCE价格指数", "m"),
    ("CPILFESL",   "核心CPI", "m"),
    ("UNRATE",     "失业率", "m"),
    ("NROU",       "自然失业率(CBO)", "m"),
    ("SAHMREALTIME","Sahm规则实时值", "m"),
    ("ICSA",       "初请失业金人数", "w"),
    ("PAYEMS",     "非农就业人数", "m"),
    ("NFCI",       "芝加哥联储金融条件指数", "w"),
    ("GDPPOT",     "潜在GDP(CBO)", "q"),
    ("JTSJOL",     "职位空缺数", "m"),
    # ── 层3/4：流动性数量与价格 ──
    ("WALCL",      "美联储总资产", "w"),
    ("WTREGEN",    "财政部TGA余额", "d"),
    ("RRPONTSYD",  "隔夜逆回购ON RRP", "d"),
    ("WRESBAL",    "银行准备金余额", "w"),
    ("IORB",       "准备金利率IORB", "d"),
    ("SOFR",       "SOFR", "d"),
    ("M2SL",       "M2货币存量", "m"),
    ("BAA10Y",     "穆迪Baa-10Y国债利差", "d"),
    ("STLFSI4",    "圣路易斯联储金融压力指数", "w"),
    ("BAMLH0A0HYM2","高收益债OAS利差(仅近3年)", "d"),
    ("BAMLC0A0CM", "投资级债OAS利差", "d"),
    ("DTWEXBGS",   "广义美元指数", "d"),
    ("VIXCLS",     "VIX波动率", "d"),
    # ── 层3：全球央行政策利率(OECD, 月均) ──
    ("IRSTCI01USM156N", "美国央行政策利率", "m"),
    ("IRSTCI01EZM156N", "欧元区政策利率", "m"),
    ("IRSTCI01GBM156N", "英国政策利率", "m"),
    ("IRSTCI01AUM156N", "澳大利亚政策利率", "m"),
    ("IRSTCI01CAM156N", "加拿大政策利率", "m"),
    ("IRSTCI01JPM156N", "日本政策利率", "m"),
    ("IRSTCI01CHM156N", "瑞士政策利率", "m"),
    ("IRSTCI01NOM156N", "挪威政策利率", "m"),
]

def fetch_fred(sid):
    url = FRED_URL.format(sid=sid)
    r = subprocess.run(["curl", "-sL", "-m", "90", url],
                       capture_output=True, text=True, timeout=100)
    text = r.stdout
    rows = []
    rdr = csv.reader(io.StringIO(text))
    header = next(rdr)
    for row in rdr:
        if len(row) < 2:
            continue
        d, v = row[0].strip(), row[1].strip()
        if v in (".", "", "NaN"):
            continue
        try:
            float(v)
        except ValueError:
            continue
        rows.append((d, v))
    return rows

def save(sid, rows):
    path = os.path.join(RAW, f"{sid}.csv")
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "value"])
        w.writerows(rows)
    return len(rows)

def _one(t):
    sid, desc, freq = t
    rows = fetch_fred(sid)
    if not rows:
        raise RuntimeError("empty")
    n = save(sid, rows)
    return sid, desc, n, rows[-1][0]

def main():
    ok, fail = 0, []
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(_one, t): t[0] for t in FRED_SERIES}
        for fut in futs:
            sid = futs[fut]
            try:
                sid, desc, n, last = fut.result()
                ok += 1
                print(f"[OK] {sid:16s} {desc:14s} {n:6d}行  最新:{last}")
            except Exception as e:
                fail.append(sid)
                print(f"[FAIL] {sid}: {e}")
    print(f"\n完成: {ok} 成功, {len(fail)} 失败 {fail}")

if __name__ == "__main__":
    main()
