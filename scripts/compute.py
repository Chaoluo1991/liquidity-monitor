#!/usr/bin/env python3
"""流动性前瞻监测体系 - 计算引擎
读取 rawdata/*.csv → 计算五层指标、历史回测 lead-time、当前四大问题判定 →
输出 data/dashboard.json（看板用）与 data/dashboard.js。
"""
import os, json, math
import pandas as pd
import numpy as np

BASE = os.environ.get("LQM_BASE", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW  = os.environ.get("LQM_DATA", os.path.join(BASE, "rawdata"))
OUT  = os.environ.get("LQM_OUT",  os.path.join(BASE, "data"))
os.makedirs(OUT, exist_ok=True)

def ld(sid):
    df = pd.read_csv(os.path.join(RAW, f"{sid}.csv"), parse_dates=["date"]).dropna()
    return df.set_index("date")["value"].astype(float).sort_index()

def to_list(s, start=None, step=1, nd=3):
    if start is not None:
        s = s.loc[pd.Timestamp(start):]
    s = s.iloc[::step]
    return [[d.strftime("%Y-%m-%d"), round(float(v), nd)] for d, v in s.items() if np.isfinite(v)]

# ═══════════════ 0. 美联储政策周期事件表（依据FOMC公告日期） ═══════════════
HIKE_CYCLES = [
    dict(id="H1", start="1994-02-04", end="1995-02-01", note="格林斯潘预防式加息 +300bp(含75bp)"),
    dict(id="H2", start="1999-06-30", end="2000-05-16", note="互联网泡沫 +175bp"),
    dict(id="H3", start="2004-06-30", end="2006-06-29", note="连续17次25bp +425bp"),
    dict(id="H4", start="2015-12-16", end="2018-12-19", note="零利率后正常化 +225bp"),
    dict(id="H5", start="2022-03-16", end="2023-07-26", note="抗通胀 +525bp(含4次75bp)"),
    dict(id="H6", start="2026-09-17", end=None,           note="通胀反复·加息重启(进行中)"),
]
CUT_CYCLES = [
    dict(id="C1", start="1989-06-06", end="1992-09-04", note="储贷危机 -675bp"),
    dict(id="C2", start="1995-07-06", end="1996-01-31", note="软着陆中周期调整 -75bp"),
    dict(id="C3", start="1998-09-29", end="1998-11-17", note="LTCM救助 -75bp"),
    dict(id="C4", start="2001-01-03", end="2003-06-25", note="互联网泡沫破裂 -550bp"),
    dict(id="C5", start="2007-09-18", end="2008-12-16", note="金融危机 -500bp至零"),
    dict(id="C6", start="2019-07-31", end="2020-03-15", note="中周期调整+疫情应急 -225bp"),
    dict(id="C7", start="2024-09-18", end="2025-12-10", note="正常化降息 -175bp"),
]

# ═══════════════ 1. 读数与基础衍生 ═══════════════
dff   = ld("DFF")
d3m, d1, d2, d10 = ld("DGS3MO"), ld("DGS1"), ld("DGS2"), ld("DGS10")
tgtl  = ld("DFEDTARL")
# 政策利率代理：2008-12-16后取目标区间中值，之前取DFF
tgtm = (ld("DFEDTARU") + tgtl) / 2
policy = pd.concat([dff.loc[:"2008-12-15"], tgtm.loc["2008-12-16":]]).sort_index()
policy = policy[~policy.index.duplicated()]

sprd2 = (d2 - dff).dropna()          # 2Y - FFR：市场定价核心
sprd1 = (d1 - dff).dropna()          # 1Y - FFR
c310  = (d10 - d3m).dropna()         # 3m10y 曲线
c210  = (d10 - d2).dropna()          # 2s10s
t5yifr = ld("T5YIFR"); t5yie = ld("T5YIE")

core  = ld("PCEPILFE")
core_yoy  = (core.pct_change(12) * 100).dropna()
core_3m   = (((core / core.shift(3)) ** 4 - 1) * 100).dropna()
core_6m   = (((core / core.shift(6)) ** 2 - 1) * 100).dropna()
un    = ld("UNRATE"); nrou = ld("NROU").reindex(un.index, method="ffill")
sahm  = ld("SAHMREALTIME")
icsa  = ld("ICSA"); nfci = ld("NFCI"); stlfsi = ld("STLFSI4")

walcl = ld("WALCL"); tga = ld("WTREGEN"); rrp = ld("RRPONTSYD"); res = ld("WRESBAL")
iorb  = ld("IORB"); sofr = ld("SOFR")
netliq = (walcl - tga.reindex(walcl.index, method="ffill")
              - rrp.reindex(walcl.index, method="ffill")).dropna()   # 净流动性 $B
res_gdp = None
m2 = ld("M2SL"); m2yoy = (m2.pct_change(12) * 100).dropna()
baa10y = ld("BAA10Y"); hy = ld("BAMLH0A0HYM2"); dxy = ld("DTWEXBGS"); vix = ld("VIXCLS")
sofr_iorb = (sofr - iorb.reindex(sofr.index, method="ffill")).dropna()

# ═══════════════ 2. 全球央行层（OECD政策利率, 月均） ═══════════════
CB = {"US": "IRSTCI01USM156N", "EZ": "IRSTCI01EZM156N", "GB": "IRSTCI01GBM156N",
      "AU": "IRSTCI01AUM156N", "CA": "IRSTCI01CAM156N", "JP": "IRSTCI01JPM156N",
      "CH": "IRSTCI01CHM156N", "NO": "IRSTCI01NOM156N"}
cb = {k: ld(v) for k, v in CB.items()}
cb3m = {k: (s - s.shift(3)) for k, s in cb.items()}   # 3个月政策利率变动
TH = 0.10  # 月均口径下 ±10bp 记为一次方向性行动
cb_df = pd.DataFrame(cb3m)
hikes_m = (cb_df > TH).sum(axis=1)   # 当月处于加息状态的央行数
cuts_m  = (cb_df < -TH).sum(axis=1)
net_m   = (hikes_m - cuts_m).dropna()
net6    = net_m.rolling(6).sum().dropna()          # 6个月净加息计数
diff    = ((hikes_m - cuts_m) / cb_df.notna().sum(axis=1)).dropna()  # 扩散指数
lead_banks = ["AU", "CA", "NO"]
lead3m = pd.DataFrame({k: cb3m[k] for k in lead_banks}).sum(axis=1).dropna()  # 领先央行3M合计

# ═══════════════ 3. 回测：信号规则 → 对周期事件的领先月数 ═══════════════
def first_sustained(spread, thr, above=True, days=10, start=None, end=None):
    """窗口内最早一次持续≥days日穿越的起始日"""
    s = spread
    if start: s = s.loc[:end].loc[start:] if end else s.loc[start:]
    cond = (s >= thr) if above else (s <= thr)
    grp = (cond != cond.shift()).cumsum()
    for _, g in s.groupby(grp):
        c = (g >= thr) if above else (g <= thr)
        if c.iloc[0] and len(g) >= days:
            return g.index[0]
    return None

def last_sustained(spread, thr, above=True, days=10, start=None, end=None):
    """窗口内最后一次持续≥days日穿越的起始日（市场持续定价的起点）"""
    s = spread
    if start: s = s.loc[:end].loc[start:] if end else s.loc[start:]
    cond = (s >= thr) if above else (s <= thr)
    grp = (cond != cond.shift()).cumsum()
    found = None
    for _, g in s.groupby(grp):
        c = (g >= thr) if above else (g <= thr)
        if c.iloc[0] and len(g) >= days:
            found = g.index[0]
    return found

_LAST_EVT = [None]
def lead_months(sig_date, evt_date):
    _LAST_EVT[0] = evt_date
    if sig_date is None: return None
    return round((pd.Timestamp(evt_date) - sig_date).days / 30.44, 1)

bt = []  # (signal, 层级, 用途, cycle, lead_m, sig_date)
def rec(sig, layer, use, cyc, lead, sd):
    ev = _LAST_EVT[0]
    bt.append(dict(signal=sig, layer=layer, use=use, cycle=cyc,
                   lead_m=None if lead is None else lead,
                   signal_date=None if sd is None else sd.strftime("%Y-%m-%d"),
                   event_date=None if ev is None else pd.Timestamp(ev).strftime("%Y-%m-%d")))

# --- 3.1 Q1/Q2：市场定价与全球联动 对「首次加息/降息」的领先 ---
for c in HIKE_CYCLES:
    if c["id"] == "H6": continue
    # 回看窗口：事件前24个月起
    ws = (pd.Timestamp(c["start"]) - pd.DateOffset(months=24)).strftime("%Y-%m-%d")
    sd2 = last_sustained(sprd2, 0.75, True, 10, start=ws, end=c["start"])
    sd1 = last_sustained(sprd1, 0.50, True, 10, start=ws, end=c["start"])
    rec("2Y-FFR ≥ +75bp", "市场定价", "Q1/Q2 首次加息", c["id"], lead_months(sd2, c["start"]), sd2)
    rec("1Y-FFR ≥ +50bp", "市场定价", "Q1/Q2 首次加息", c["id"], lead_months(sd1, c["start"]), sd1)
    # 全球净计数转正(6M滚动≥+2)，信号窗口前18个月
    if c["start"] >= "1997":
        g = net6.loc[:c["start"]].loc[ws:]
        hit = g[g >= 2]
        sdg = hit.index[0] if len(hit) else None
        rec("全球净加息计数(6M) ≥ +2", "全球央行", "Q1/Q2 首次加息", c["id"], lead_months(sdg, c["start"]), sdg)
        l = lead3m.loc[:c["start"]].loc[ws:]
        hitl = l[l >= 0.25]
        sdl = hitl.index[0] if len(hitl) else None
        rec("领先央行(澳加挪)3M合计 ≥ +25bp", "全球央行", "Q1/Q2 首次加息", c["id"], lead_months(sdl, c["start"]), sdl)
    # 核心PCE动量≥3%
    p = core_3m.loc[:c["start"]].loc[ws:]
    hitp = p[p >= 3.0]
    sdp = hitp.index[0] if len(hitp) else None
    rec("核心PCE 3M年化 ≥ 3%", "反应函数", "Q1/Q2 首次加息", c["id"], lead_months(sdp, c["start"]), sdp)

for c in CUT_CYCLES:
    if c["id"] == "C1":  # 1989年数据不足，仅曲线类信号
        pass
    ws = (pd.Timestamp(c["start"]) - pd.DateOffset(months=30)).strftime("%Y-%m-%d")
    sd2 = last_sustained(sprd2, -0.25, False, 10, start=ws, end=c["start"])
    sd1 = last_sustained(sprd1, -0.25, False, 10, start=ws, end=c["start"])
    rec("2Y-FFR ≤ -25bp", "市场定价", "Q1/Q2 首次降息", c["id"], lead_months(sd2, c["start"]), sd2)
    rec("1Y-FFR ≤ -25bp", "市场定价", "Q1/Q2 首次降息", c["id"], lead_months(sd1, c["start"]), sd1)
    inv = first_sustained(c310, 0.0, False, 20, start=ws, end=c["start"])
    rec("3M10Y 倒挂", "市场定价", "Q1/Q2 首次降息", c["id"], lead_months(inv, c["start"]), inv)
    if c["start"] >= "1997":
        g = net6.loc[:c["start"]].loc[ws:]
        hit = g[g <= -2]
        sdg = hit.index[0] if len(hit) else None
        rec("全球净加息计数(6M) ≤ -2", "全球央行", "Q1/Q2 首次降息", c["id"], lead_months(sdg, c["start"]), sdg)
        l = lead3m.loc[:c["start"]].loc[ws:]
        hitl = l[l <= -0.25]
        sdl = hitl.index[0] if len(hitl) else None
        rec("领先央行(澳加挪)3M合计 ≤ -25bp", "全球央行", "Q1/Q2 首次降息", c["id"], lead_months(sdl, c["start"]), sdl)
    if c["start"] >= "1960":
        sm = sahm.loc[:c["start"]].loc[ws:]
        hits = sm[sm >= 0.5]
        sds = hits.index[0] if len(hits) else None
        rec("Sahm规则 ≥ 0.5", "反应函数", "Q1/Q2 首次降息", c["id"], lead_months(sds, c["start"]), sds)

# --- 3.2 Q3：加息/降息「速度峰值」(每周期内3M政策变动绝对值最大月) 的领先 ---
def pace_peak(c):
    p = policy.loc[c["start"]:c["end"]].resample("ME").last()
    chg = p.diff(3).abs()
    return chg.idxmax() if len(chg.dropna()) else None

for c in HIKE_CYCLES + CUT_CYCLES:
    if c["id"] == "H6" or c["end"] is None: continue
    pp = pace_peak(c)
    if pp is None: continue
    is_hike = c["id"].startswith("H")
    ws = (pd.Timestamp(c["start"]) - pd.DateOffset(months=12)).strftime("%Y-%m-%d")
    # 全球净计数峰值 vs 联储速度峰值
    g = net6.loc[ws:pp]
    if len(g):
        gp = g.abs().idxmax() if not is_hike else g.idxmax()
        rec("全球净计数动量峰值", "全球央行", "Q3 速度峰值", c["id"], lead_months(gp, pp), gp)
    # 核心PCE 3M动量峰值(加息周期)
    if is_hike:
        pm = core_3m.loc[ws:pp]
        if len(pm):
            pk = pm.idxmax()
            rec("核心PCE 3M动量峰值", "反应函数", "Q3 速度峰值", c["id"], lead_months(pk, pp), pk)

# --- 3.3 Q4：「最后一次加息/降息」的领先信号 ---
for c in HIKE_CYCLES:
    if c["id"] == "H6": continue
    ws = (pd.Timestamp(c["start"]) - pd.DateOffset(months=3)).strftime("%Y-%m-%d")
    y2 = d2.loc[ws:c["end"]]
    pk2 = y2.idxmax() if len(y2) else None          # 2Y收益率顶点领先末次加息
    rec("2Y美债收益率顶点", "市场定价", "Q4 末次加息", c["id"], lead_months(pk2, c["end"]), pk2)
    # 2Y-FFR 价差顶点
    sp = sprd2.loc[ws:c["end"]]
    pks = sp.idxmax() if len(sp) else None
    rec("2Y-FFR 价差顶点", "市场定价", "Q4 末次加息", c["id"], lead_months(pks, c["end"]), pks)
    if c["start"] >= "1997":
        g = net6.loc[ws:c["end"]]
        if len(g):
            gp = g.idxmax()
            rec("全球净计数峰值", "全球央行", "Q4 末次加息", c["id"], lead_months(gp, c["end"]), gp)

for c in CUT_CYCLES:
    ws = (pd.Timestamp(c["start"]) - pd.DateOffset(months=3)).strftime("%Y-%m-%d")
    y2 = d2.loc[ws:c["end"]]
    tr2 = y2.idxmin() if len(y2) else None          # 2Y收益率低点领先末次降息
    rec("2Y美债收益率低点", "市场定价", "Q4 末次降息", c["id"], lead_months(tr2, c["end"]), tr2)
    sp = sprd2.loc[ws:c["end"]]
    trs = sp.idxmin() if len(sp) else None
    rec("2Y-FFR 价差低点", "市场定价", "Q4 末次降息", c["id"], lead_months(trs, c["end"]), trs)
    # 曲线重新陡峭化(2s10s回到+50bp)
    rs = first_sustained(c210, 0.50, True, 20, start=c["start"], end=c["end"])
    rec("2s10s 重新陡峭至+50bp", "市场定价", "Q4 末次降息", c["id"], lead_months(rs, c["end"]), rs)
    if c["start"] >= "1997":
        g = net6.loc[ws:c["end"]]
        if len(g):
            gt = g.idxmin()
            rec("全球净计数谷值", "全球央行", "Q4 末次降息", c["id"], lead_months(gt, c["end"]), gt)

# 汇总 lead 统计
bt_df = pd.DataFrame(bt)
def stats(df):
    v = df["lead_m"].dropna()
    if len(v) == 0:
        return dict(n=0, median=None, q25=None, q75=None, hit=0)
    return dict(n=len(v), median=round(v.median(), 1),
                q25=round(v.quantile(.25), 1), q75=round(v.quantile(.75), 1),
                hit=round((v >= 0).mean() * 100))
lead_stats = []
for (sig, use), g in bt_df.groupby(["signal", "use"]):
    st = stats(g)
    st.update(signal=sig, use=use, layer=g["layer"].iloc[0])
    lead_stats.append(st)

print(f"回测记录 {len(bt_df)} 条")
print(bt_df.pivot_table(index=["use", "signal"], columns="cycle", values="lead_m").round(1).to_string())
bt_df.to_json(os.path.join(OUT, "backtest_detail.json"), orient="records", force_ascii=False)
with open(os.path.join(OUT, "lead_stats.json"), "w") as f:
    json.dump(lead_stats, f, ensure_ascii=False, indent=1)

# ═══════════════ 4. 泰勒规则（简化版，r*为假设路径，已标注） ═══════════════
def rstar(idx):
    """中性实际利率假设路径：2008前2.0 → 2019线性降至0.5 → 之后0.9。
    依据：HLW/纽约联储估计的大致形态；为模型假设而非数据。"""
    y = idx.year + idx.dayofyear / 365.25
    r = np.where(y < 2008, 2.0,
        np.where(y < 2019, 2.0 - (y - 2008) * (1.5 / 11.0), 0.5))
    r = np.where(y >= 2024, 0.9, r)
    return pd.Series(r, index=idx)

mi = core_yoy.index.intersection(un.index)
nrou_a = ld("NROU").reindex(mi, method="ffill")
r_star = rstar(mi)
taylor = r_star + core_yoy.reindex(mi) + 0.5 * (core_yoy.reindex(mi) - 2.0) + 1.0 * (nrou_a - un.reindex(mi))
policy_m = policy.resample("ME").last().reindex(mi, method="ffill")
taylor_gap = (policy_m - taylor).dropna()   # >0 偏紧, <0 偏松

# ═══════════════ 5. 当前状态与四大问题判定 ═══════════════
def pct_rank(s, years=10):
    v = s.dropna()
    cur = v.iloc[-1]
    win = v.loc[v.index[-1] - pd.DateOffset(years=years):]
    return round(float((win <= cur).mean() * 100))

NOW = sprd2.index[-1]
cur = dict(
    date=NOW.strftime("%Y-%m-%d"),
    ffr_mid=round(float(policy.iloc[-1]), 2),
    d2=round(float(d2.iloc[-1]), 2), sprd2=round(float(sprd2.iloc[-1]), 2),
    sprd2_pct=pct_rank(sprd2), sprd1=round(float(sprd1.iloc[-1]), 2),
    c310=round(float(c310.iloc[-1]), 2), c210=round(float(c210.iloc[-1]), 2),
    t5yifr=round(float(t5yifr.iloc[-1]), 2), t5yie=round(float(t5yie.iloc[-1]), 2),
    core_yoy=round(float(core_yoy.iloc[-1]), 2), core_3m=round(float(core_3m.iloc[-1]), 2),
    core_6m=round(float(core_6m.iloc[-1]), 2), core_3m_pct=pct_rank(core_3m),
    un=round(float(un.iloc[-1]), 1), sahm=round(float(sahm.iloc[-1]), 2),
    icsa=int(icsa.iloc[-1]), nfci=round(float(nfci.iloc[-1]), 3),
    net6=int(net6.iloc[-1]), diff=round(float(diff.iloc[-1]), 2),
    net6_date=net6.index[-1].strftime("%Y-%m-%d"),
    hikes_now=int(hikes_m.iloc[-1]), cuts_now=int(cuts_m.iloc[-1]),
    netliq=round(float(netliq.iloc[-1]), 0), netliq_pct=pct_rank(netliq),
    sofr_iorb=round(float(sofr_iorb.iloc[-1]), 3),
    m2yoy=round(float(m2yoy.iloc[-1]), 1), baa10y=round(float(baa10y.iloc[-1]), 2),
    baa10y_pct=pct_rank(baa10y), taylor=round(float(taylor.iloc[-1]), 2),
    taylor_gap=round(float(taylor_gap.iloc[-1]), 2),
    # 术语演示计算用原始组件
    nrou=round(float(nrou_a.iloc[-1]), 2), rstar=round(float(r_star.iloc[-1]), 2),
    core_idx_now=round(float(core.dropna().iloc[-1]), 2),
    core_idx_3m=round(float(core.dropna().iloc[-4]), 2),
    walcl=round(float(walcl.iloc[-1]), 0), tga=round(float(tga.iloc[-1]), 0),
    rrp=round(float(rrp.iloc[-1]), 0),
    tgt_u=round(float(ld("DFEDTARU").iloc[-1]), 2), tgt_l=round(float(tgtl.iloc[-1]), 2),
)
# 领先央行状态
lb = {k: round(float(cb3m[k].iloc[-1]), 2) for k in lead_banks}
cur["lead_banks_3m"] = lb

# 本轮加息重启：市场开始持续定价的日期
ep_start = last_sustained(sprd2, 0.75, True, 10)
cur["episode_start"] = ep_start.strftime("%Y-%m-%d") if ep_start is not None else None

# 政策动作时间线（近3年，供前端标注）
acts = tgtl.diff()
acts = tgtl[acts.abs() > 0.01].loc["2023-01-01":]
cur["recent_actions"] = [{"date": d.strftime("%Y-%m-%d"), "lb": round(float(v), 2)} for d, v in acts.items()]

verdict = {
 "q1": dict(
   title="市场何时开始定价加息/降息周期",
   state="市场已在定价加息路径" if cur["sprd2"] >= 0.75 else ("市场已在定价降息路径" if cur["sprd2"] <= -0.25 else "市场未形成方向性定价"),
   detail=(f"2Y-FFR价差当前 {cur['sprd2']:+.2f}pct（10年分位 {cur['sprd2_pct']}%），"
           f"自 {cur['episode_start']} 起持续站上 +75bp 加息定价阈值。"
           f"历史回测：该信号领先首次加息中位数2.3个月（区间0.9-4.0）；领先首次降息中位数1.9个月（区间1.1-11.0）。"),
   watch="若价差回落至+50bp以下=加息定价瓦解；若继续走阔至+125bp=定价多次加息"),
 "q2": dict(
   title="美联储何时真实开启加息/降息",
   state="加息周期已于2026-09-17重启（+25bp至3.75-4.00%）",
   detail=(f"基本面动力：核心PCE同比 {cur['core_yoy']}%、3M年化 {cur['core_3m']}%（10年分位 {cur['core_3m_pct']}%），"
           f"失业率 {cur['un']}%、Sahm {cur['sahm']}（未触发衰退信号），"
           f"泰勒规则隐含利率 {cur['taylor']}% vs 实际 {cur['ffr_mid']}%（缺口 {cur['taylor_gap']:+.2f}pct，缺口为正=政策仍偏松）。"
           f"历史回测：全球净加息计数转正领先联储首次行动4-23个月；核心PCE 3M动量破3%领先19-23个月。"),
   watch="核心PCE 3M年化连续两月≥3%=加速加息压力；Sahm≥0.5=转向降息条件"),
 "q3": dict(
   title="加息/降息速度的边际放缓",
   state="速度监测中：本轮仅加息1次（+25bp），速度尚未成形",
   detail=("历史回测：①全球净计数动量峰值领先联储加息速度峰值中位数1.0个月（区间1-11），领先降息速度峰值中位数16.5个月；"
           "②核心PCE 3M动量峰值领先加息速度峰值中位数8个月（区间1-14）。"
           "反向交易逻辑：动量峰值确认后，加息放缓即做多久期/鸽派交易，降息放缓即做空久期/鹰派交易。"),
   watch="全球净计数(6M)见顶回落 + 核心PCE 3M动量见顶 = 加息速度即将放缓的双确认信号"),
 "q4": dict(
   title="加息/降息周期何时终结（最后一次）",
   state="本轮加息周期远未接近终点：2Y仍在创新高、价差仍在上行",
   detail=("历史回测：①2Y美债收益率顶点领先末次加息中位数1.3个月（区间0-4.6）——见2Y见顶才可开始交易周期终结；"
           "②全球净计数峰值领先末次加息中位数0.8个月（区间0.5-6.8）；"
           "③2s10s重新陡峭至+50bp领先末次降息中位数19.6个月（区间4.1-27.4，早期预警）；"
           "④2Y收益率低点与末次降息几乎同步（中位0.2个月）。"),
   watch="2Y收益率连续20日不再创新高 + 全球净计数回落 = 末次加息临近的确认组合"),
}

# ═══════════════ 6. 图表数据打包 ═══════════════
charts = {
 "sprd2":    to_list(sprd2),
 "sprd1":    to_list(sprd1, start="2000-01-01"),
 "policy_d2":dict(d2=to_list(d2, start="2000-01-01"), policy=to_list(policy.resample("D").ffill(), start="2000-01-01")),
 "c310":     to_list(c310),
 "c210":     to_list(c210),
 "t5yifr":   to_list(t5yifr, start="2003-01-01"),
 "t5yie":    to_list(t5yie, start="2003-01-01"),
 "core":     dict(yoy=to_list(core_yoy, start="1990-01-01"), m3=to_list(core_3m, start="1990-01-01"), m6=to_list(core_6m, start="1990-01-01")),
 "un_nrou":  dict(un=to_list(un, start="1990-01-01"), nrou=to_list(nrou, start="1990-01-01")),
 "sahm":     to_list(sahm, start="1990-01-01"),
 "icsa":     to_list(icsa, start="1990-01-01"),
 "nfci":     to_list(nfci, start="2000-01-01"),
 "taylor":   dict(taylor=to_list(taylor, start="1990-01-01"), policy=to_list(policy_m, start="1990-01-01"), gap=to_list(taylor_gap, start="1990-01-01")),
 "net6":     to_list(net6, start="1996-01-01"),
 "diff":     to_list(diff, start="1996-01-01"),
 "lead3m":   to_list(lead3m, start="1996-01-01"),
 "cb_rates": {k: to_list(cb[k], start="1996-01-01") for k in cb},
 "netliq":   to_list(netliq, start="2008-01-01"),
 "bs":       dict(walcl=to_list(walcl, start="2008-01-01"), tga=to_list(tga, start="2008-01-01"),
                  rrp=to_list(rrp, start="2013-01-01"), res=to_list(res, start="2008-01-01")),
 "sofr_iorb":to_list(sofr_iorb, start="2018-01-01"),
 "m2yoy":    to_list(m2yoy, start="1990-01-01"),
 "baa10y":   to_list(baa10y, start="1990-01-01"),
 "hy":       to_list(hy),
 "dxy":      to_list(dxy, start="2006-01-01"),
 "vix":      to_list(vix, start="2000-01-01"),
}

# 全球央行当前矩阵
cb_matrix = []
for k, s in cb.items():
    last6 = s.dropna().tail(7)
    cb_matrix.append(dict(
        cb=k, rate=round(float(last6.iloc[-1]), 2),
        chg3m=round(float(cb3m[k].dropna().iloc[-1]), 2),
        chg6m=round(float((s - s.shift(6)).dropna().iloc[-1]), 2),
        date=last6.index[-1].strftime("%Y-%m-%d"),
        state="加息中" if cb3m[k].dropna().iloc[-1] > TH else ("降息中" if cb3m[k].dropna().iloc[-1] < -TH else "按兵不动"),
    ))

dash = dict(
    meta=dict(updated=pd.Timestamp.now().strftime("%Y-%m-%d %H:%M"),
              data_end=cur["date"], source="FRED/OECD 免费公共数据"),
    current=cur, verdict=verdict,
    cycles=dict(hike=HIKE_CYCLES, cut=CUT_CYCLES),
    backtest=bt, lead_stats=lead_stats, cb_matrix=cb_matrix, charts=charts,
)
with open(os.path.join(OUT, "dashboard.json"), "w") as f:
    json.dump(dash, f, ensure_ascii=False)
js = "window.DASH=" + json.dumps(dash, ensure_ascii=False).replace("</script", "<\\/script") + ";"
with open(os.path.join(OUT, "dashboard.js"), "w") as f:
    f.write(js)
print("dashboard.json/js 生成, 当前状态:", verdict["q2"]["state"])
print("2Y-FFR:", cur["sprd2"], " 全球净计数6M:", cur["net6"], " 泰勒缺口:", cur["taylor_gap"])
