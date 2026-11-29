#!/usr/bin/env python3
"""生成《流动性前瞻监测体系.xlsx》"""
import os, json
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

BASE = os.environ.get("LQM_BASE", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT  = os.environ.get("LQM_OUT", os.path.join(BASE, "data"))
RAW  = os.environ.get("LQM_DATA", os.path.join(BASE, "rawdata"))
XLSX = os.environ.get("LQM_XLSX", os.path.join(BASE, "流动性前瞻监测体系.xlsx"))

dash = json.load(open(os.path.join(OUT, "dashboard.json")))
bt   = pd.read_json(os.path.join(OUT, "backtest_detail.json"))
lead = pd.DataFrame(json.load(open(os.path.join(OUT, "lead_stats.json"))))

NAVY = "1F3864"; BLUE = "2E75B6"; LGREY = "F2F2F2"; GREEN="C6EFCE"; RED="FFC7CE"; AMBER="FFEB9C"
thin = Border(*[Side(style="thin", color="BFBFBF")]*4)

def style_header(ws, row, ncol):
    for c in range(1, ncol + 1):
        cell = ws.cell(row=row, column=c)
        cell.font = Font(bold=True, color="FFFFFF", size=10)
        cell.fill = PatternFill("solid", fgColor=NAVY)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = thin

def autofit(ws, widths):
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w

wb = Workbook()

# ── Sheet1 当前判定 ──
ws = wb.active; ws.title = "①当前判定"
ws["A1"] = "流动性前瞻监测体系 · 当前判定"; ws["A1"].font = Font(bold=True, size=14, color=NAVY)
ws["A2"] = f"数据截至 {dash['meta']['data_end']}　|　生成 {dash['meta']['updated']}　|　来源：{dash['meta']['source']}"
ws["A2"].font = Font(size=9, color="808080")
rows = [
 ["问题", "当前状态", "数据依据与历史回测依据", "下一步盯什么"],
]
for q in ["q1", "q2", "q3", "q4"]:
    v = dash["verdict"][q]
    rows.append([v["title"], v["state"], v["detail"], v["watch"]])
for r in rows:
    ws.append(r)
style_header(ws, 4, 4)
for r in range(5, 9):
    for c in range(1, 5):
        cell = ws.cell(row=r, column=c)
        cell.alignment = Alignment(vertical="top", wrap_text=True)
        cell.border = thin
        if r % 2 == 0: cell.fill = PatternFill("solid", fgColor=LGREY)
    ws.cell(row=r, column=2).font = Font(bold=True, color=BLUE)
autofit(ws, [30, 34, 80, 48])
for r in range(5, 9): ws.row_dimensions[r].height = 92

# ── Sheet2 指标字典 ──
ws = wb.create_sheet("②指标字典与预测区间")
DICT_ROWS = [
 ["层级", "指标", "构造/定义", "信号规则", "验证对象", "领先月数中位数", "领先月数区间(IQR)", "命中周期数", "当前读数", "10年分位", "当前状态"],
]
sigmap = {}
for _, r in lead.iterrows():
    sigmap[(r["signal"], r["use"])] = r
def L(sig, use):
    r = sigmap.get((sig, use))
    if r is None or r["n"] == 0: return ("—", "—", "0")
    return (r["median"], f"{r['q25']} ~ {r['q75']}", int(r["n"]))
c = dash["current"]
IND = [
 ["一、市场定价层（Q1：市场何时开始定价）", "", "", "", "", "", "", "", "", "", ""],
 ["市场定价", "2Y美债−FFR价差", "2年期美债收益率减联邦基金有效利率。2Y是市场对未来2年政策路径的加权定价，价差=市场定价的方向与幅度", "≥+75bp持续10日=定价加息；≤−25bp持续10日=定价降息", "首次加息", *L("2Y-FFR ≥ +75bp", "Q1/Q2 首次加息"), f"{c['sprd2']:+.2f}pct", f"{c['sprd2_pct']}%", "定价加息" if c['sprd2']>=0.75 else ("定价降息" if c['sprd2']<=-0.25 else "中性")],
 ["市场定价", "1Y美债−FFR价差", "同上， horizon更短、更贴近下次FOMC", "≥+50bp / ≤−25bp 持续10日", "首次加息", *L("1Y-FFR ≥ +50bp", "Q1/Q2 首次加息"), f"{c['sprd1']:+.2f}pct", "—", "定价加息" if c['sprd1']>=0.5 else "中性"],
 ["市场定价", "3M10Y曲线", "10Y−3M期限利差，倒挂=市场定价未来降息（衰退预期）", "<0持续20日=降息预警", "首次降息", *L("3M10Y 倒挂", "Q1/Q2 首次降息"), f"{c['c310']:+.2f}pct", "—", "未倒挂" if c['c310']>0 else "倒挂"],
 ["市场定价", "5y5y远期通胀预期", "TIPS隐含的5年后5年期通胀预期，联储信誉锚", ">2.5%失锚上行=被迫加息；<1.8%=通缩担忧", "—（背景指标）", "—", "—", "—", f"{c['t5yifr']}%", "—", "锚定" if 1.8<=c['t5yifr']<=2.5 else "失锚"],
 ["二、联储反应函数层（Q2：联储何时真行动）", "", "", "", "", "", "", "", "", "", ""],
 ["反应函数", "核心PCE 3个月年化", "联储最看重通胀口径的近期动量，过滤基数效应", "≥3%=加息压力积聚；<2%=降息空间打开", "首次加息", *L("核心PCE 3M年化 ≥ 3%", "Q1/Q2 首次加息"), f"{c['core_3m']}%", f"{c['core_3m_pct']}%", "高于3%阈值" if c['core_3m']>=3 else "低于3%"],
 ["反应函数", "Sahm规则", "失业率3M均值−前12月低点，≥0.5=衰退开始=降息必要条件", "≥0.5触发", "首次降息", *L("Sahm规则 ≥ 0.5", "Q1/Q2 首次降息"), f"{c['sahm']}", "—", "未触发" if c['sahm']<0.5 else "已触发"],
 ["反应函数", "泰勒规则缺口", "政策利率−泰勒规则隐含利率（r*为假设路径已标注）", "缺口>0=政策过紧（加息近终点）；<−1=显著偏松（仍有加息空间）", "—（状态指标）", "—", "—", "—", f"{c['taylor_gap']:+.2f}pct", "—", "政策偏松" if c['taylor_gap']<0 else "政策偏紧"],
 ["反应函数", "金融条件指数NFCI", "芝加哥联储105指标加权，0=历史平均；负=宽松", "快速上行至−0.2以上=紧缩传导到位", "—（状态指标）", "—", "—", "—", f"{c['nfci']}", "—", "宽松" if c['nfci']<-0.3 else "中性"],
 ["三、全球央行层（Q1/Q2/Q3：前瞻联动）", "", "", "", "", "", "", "", "", "", ""],
 ["全球央行", "全球净加息计数(6M)", "G8央行(美欧英澳加日瑞挪)月度政策利率3M变动±10bp记为行动，净计数6个月滚动求和", "≥+2=全球加息潮启动；≤−2=全球降息潮；峰值回落=联储速度拐点前瞻", "首次加息/速度峰值", f"{sigmap.get(('全球净加息计数(6M) ≥ +2','Q1/Q2 首次加息'),{}).get('median','—')}", "—", "—", f"{c['net6']}", "—", "全球加息潮" if c['net6']>=2 else ("全球降息潮" if c['net6']<=-2 else "分化")],
 ["全球央行", "领先央行组合(澳加挪)", "资源型/小型开放经济体对全球周期最敏感，天然先行", "3M合计变动±25bp=全球周期转向信号", "首次加息", *L("领先央行(澳加挪)3M合计 ≥ +25bp", "Q1/Q2 首次加息"), f"澳{c['lead_banks_3m']['AU']:+.2f}/加{c['lead_banks_3m']['CA']:+.2f}/挪{c['lead_banks_3m']['NO']:+.2f}", "—", "—"],
 ["四、流动性数量层（背景与确认）", "", "", "", "", "", "", "", "", "", ""],
 ["流动性", "净流动性", "联储总资产−TGA−ON RRP=银行体系真实可用流动性(十亿美元)", "同比转负=流动性收缩拖累风险资产", "—（背景指标）", "—", "—", "—", f"{c['netliq']:.0f}B", f"{c['netliq_pct']}%", "—"],
 ["流动性", "SOFR−IORB", "货币市场利率对准备金利率的溢价，>0且走阔=准备金趋紧(QT极限信号)", ">+10bp持续=流动性紧张", "—（状态指标）", "—", "—", "—", f"{c['sofr_iorb']:+.3f}pct", "—", "—"],
 ["流动性", "Baa−10Y信用利差", "穆迪Baa企业债−10Y国债，信用风险定价", ">2.5%=信用压力积聚（加息终点约束）", "—（状态指标）", "—", "—", "—", f"{c['baa10y']}%", f"{c['baa10y_pct']}%", "—"],
]
for r in IND: ws.append(r)
style_header(ws, 1, 11)
for i, r in enumerate(IND, 2):
    if r[1] == "":
        ws.merge_cells(start_row=i, start_column=1, end_row=i, end_column=11)
        cell = ws.cell(row=i, column=1)
        cell.font = Font(bold=True, color="FFFFFF"); cell.fill = PatternFill("solid", fgColor=BLUE)
    else:
        for cc in range(1, 12):
            cell = ws.cell(row=i, column=cc)
            cell.alignment = Alignment(vertical="top", wrap_text=True); cell.border = thin
            if i % 2 == 0: cell.fill = PatternFill("solid", fgColor=LGREY)
autofit(ws, [10, 20, 46, 38, 12, 12, 14, 9, 20, 9, 12])
ws.freeze_panes = "A2"

# ── Sheet3 回测统计 ──
ws = wb.create_sheet("③回测统计")
ws.append(["信号规则", "验证对象", "层级", "命中周期数", "领先中位数(月)", "IQR下界", "IQR上界", "领先为正占比%"])
for _, r in lead.sort_values(["use", "signal"]).iterrows():
    ws.append([r["signal"], r["use"], r["layer"], int(r["n"]),
               r["median"] if r["n"] else "—",
               r["q25"] if r["n"] else "—", r["q75"] if r["n"] else "—",
               r["hit"] if r["n"] else "—"])
style_header(ws, 1, 8)
for r in range(2, ws.max_row + 1):
    for cc in range(1, 9):
        ws.cell(row=r, column=cc).border = thin
        if r % 2 == 0: ws.cell(row=r, column=cc).fill = PatternFill("solid", fgColor=LGREY)
autofit(ws, [30, 18, 10, 10, 13, 9, 9, 13])
ws.freeze_panes = "A2"

# ── Sheet4 回测明细 ──
ws = wb.create_sheet("④回测明细")
ws.append(["信号规则", "验证对象", "周期", "信号日期", "领先月数"])
cycnote = {c["id"]: c["note"] for c in dash["cycles"]["hike"] + dash["cycles"]["cut"]}
for _, r in bt.iterrows():
    ws.append([r["signal"], r["use"], f"{r['cycle']}（{cycnote.get(r['cycle'],'')}）",
               r["signal_date"], r["lead_m"] if pd.notna(r["lead_m"]) else "未触发"])
style_header(ws, 1, 5)
for r in range(2, ws.max_row + 1):
    for cc in range(1, 6):
        ws.cell(row=r, column=cc).border = thin
autofit(ws, [32, 16, 42, 12, 10])
ws.freeze_panes = "A2"

# ── Sheet5 周期事件表 ──
ws = wb.create_sheet("⑤联储周期事件表")
ws.append(["周期", "类型", "首次行动", "末次行动", "时长(月)", "累计幅度", "备注"])
def months_between(a, b):
    return round((pd.Timestamp(b) - pd.Timestamp(a)).days / 30.44, 1)
for c in dash["cycles"]["hike"] + dash["cycles"]["cut"]:
    ws.append([c["id"], "加息" if c["id"].startswith("H") else "降息",
               c["start"], c["end"] or "进行中",
               months_between(c["start"], c["end"]) if c["end"] else "—",
               "—", c["note"]])
style_header(ws, 1, 7)
for r in range(2, ws.max_row + 1):
    for cc in range(1, 8):
        ws.cell(row=r, column=cc).border = thin
        if r % 2 == 0: ws.cell(row=r, column=cc).fill = PatternFill("solid", fgColor=LGREY)
autofit(ws, [8, 8, 12, 12, 10, 10, 40])

# ── Sheet6 全球央行矩阵 ──
ws = wb.create_sheet("⑥全球央行矩阵")
ws.append(["央行", "当前政策利率%", "近3月变动", "近6月变动", "状态", "数据截至"])
for r in dash["cb_matrix"]:
    ws.append([r["cb"], r["rate"], r["chg3m"], r["chg6m"], r["state"], r["date"]])
style_header(ws, 1, 6)
for r in range(2, ws.max_row + 1):
    st = ws.cell(row=r, column=5).value
    fill = RED if st == "加息中" else (GREEN if st == "降息中" else LGREY)
    for cc in range(1, 7):
        ws.cell(row=r, column=cc).border = thin
    ws.cell(row=r, column=5).fill = PatternFill("solid", fgColor=fill)
autofit(ws, [8, 13, 11, 11, 11, 12])

# ── Sheet7 关键序列月度快照(近24月) ──
ws = wb.create_sheet("⑦关键序列快照")
def ld(sid):
    df = pd.read_csv(os.path.join(RAW, f"{sid}.csv"), parse_dates=["date"]).dropna()
    return df.set_index("date")["value"].astype(float)
snap = pd.DataFrame({
    "FFR中值%": ((ld("DFEDTARU") + ld("DFEDTARL")) / 2).resample("ME").last(),
    "2Y%": ld("DGS2").resample("ME").last(),
    "10Y%": ld("DGS10").resample("ME").last(),
    "2Y-FFR": (ld("DGS2") - ld("DFF")).resample("ME").last(),
    "全球净计数6M": None,
})
# 全球净计数重算(月度)
CB = {"US":"IRSTCI01USM156N","EZ":"IRSTCI01EZM156N","GB":"IRSTCI01GBM156N","AU":"IRSTCI01AUM156N",
      "CA":"IRSTCI01CAM156N","JP":"IRSTCI01JPM156N","CH":"IRSTCI01CHM156N","NO":"IRSTCI01NOM156N"}
cb_df = pd.DataFrame({k: (ld(v) - ld(v).shift(3)) for k, v in CB.items()})
net6 = ((cb_df > 0.10).sum(axis=1) - (cb_df < -0.10).sum(axis=1)).rolling(6).sum()
snap["全球净计数6M"] = net6
snap = snap.dropna(how="all").tail(30).round(2)
ws.append(["月份"] + list(snap.columns))
for d, r in snap.iterrows():
    ws.append([d.strftime("%Y-%m")] + [None if pd.isna(v) else v for v in r])
style_header(ws, 1, len(snap.columns) + 1)
autofit(ws, [10] + [12] * len(snap.columns))

wb.save(XLSX)
print("saved:", XLSX)
