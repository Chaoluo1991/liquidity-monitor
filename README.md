# 流动性前瞻监测体系

美联储与全球央行周期仪表盘：四层指标体系（市场定价 / 联储反应函数 / 全球央行 / 流动性数量），回答四个问题——市场何时定价、联储何时行动、速度何时放缓、周期何时终结。全部信号基于 1994 年以来的 5 轮加息、7 轮降息周期回测。

## 在线站点

本仓库由 GitHub Pages 托管，站点地址：`https://chaoluo1991.github.io/liquidity-monitor/`

页面右上角“↻ 刷新数据”按钮会从本仓库拉取最新 `data/dashboard.js` 并重绘全站；数据由 GitHub Actions 每日自动刷新（北京时间 06:30、工作日 15:45），也可在 Actions 页面手动触发“每日数据刷新”工作流。

## 目录结构

- `index.html` —— 站点入口（首次工作流运行后由 `scripts/build_entry.py` 自动生成完整看板）
- `assets/` —— 页面模板与 echarts（模板以 `index.html.gz.b64` 形式入库，首次工作流运行时解码为 `assets/index.html`；echarts 由工作流从 CDN 下载）
- `data/` —— 计算产物（`dashboard.js` 是页面直接加载的数据文件，由工作流生成）
- `rawdata/` —— 41 个原始序列 CSV（FRED + OECD，全部免费公共数据，每次全量重建）
- `scripts/` —— 数据管线：refresh_daily（采集）→ compute（指标+回测+判定）→ make_xlsx / build_entry / build_offline（产物）
- `.github/workflows/daily-refresh.yml` —— 每日自动刷新

## 本地运行

```bash
pip install pandas numpy openpyxl
python3 scripts/refresh_daily.py
python3 scripts/compute.py
python3 scripts/make_xlsx.py
python3 scripts/build_entry.py
python3 scripts/build_offline.py
```

自托管动态版（带服务端刷新按钮与离线下载）：`python3 scripts/server.py`。

数据源：FRED（圣路易斯联储）+ OECD 央行政策利率，免 API key。本仓库为研究工具，不构成投资建议。
