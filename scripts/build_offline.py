#!/usr/bin/env python3
"""构建单文件离线版：内联 echarts.min.js + dashboard.js 到 index.html"""
import os, re

BASE = os.environ.get("LQM_BASE", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT  = os.path.join(BASE, "流动性前瞻监测体系_单文件离线版.html")

html = open(os.path.join(BASE, "assets/index.html"), encoding="utf-8").read()
echarts = open(os.path.join(BASE, "assets/echarts.min.js"), encoding="utf-8").read()
dash = open(os.path.join(BASE, "data/dashboard.js"), encoding="utf-8").read()

echarts = echarts.replace("</script", "<\\/script")
dash = dash.replace("</script", "<\\/script")

old1 = '<script src="echarts.min.js"></script>'
old2 = '<script src="../data/dashboard.js"></script>'
assert html.count(old1) == 1 and html.count(old2) == 1
html = html.replace(old1, "<script>\n" + echarts + "\n</script>")
html = html.replace(old2, "<script>\n" + dash + "\n</script>")

# 离线版隐藏更新按钮逻辑：fetch 会失败自动隐藏，无需改动
open(OUT, "w", encoding="utf-8").write(html)
print("built:", OUT, f"{os.path.getsize(OUT)/1e6:.1f}MB")
