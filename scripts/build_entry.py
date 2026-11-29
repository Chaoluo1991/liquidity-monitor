#!/usr/bin/env python3
"""从 assets/index.html 模板生成工程根的在线版入口 index.html（重写两个外链脚本路径）。"""
import os

GSD_BASE = os.environ.get("GSD_BASE", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
tpl = os.path.join(GSD_BASE, "assets", "index.html")
src = open(tpl, encoding="utf-8").read()
assert src.count('<script src="echarts.min.js"></script>') == 1
assert src.count('<script src="../data/dashboard.js"></script>') == 1
out = src.replace('<script src="echarts.min.js"></script>', '<script src="assets/echarts.min.js"></script>')
out = out.replace('<script src="../data/dashboard.js"></script>', '<script src="data/dashboard.js"></script>')
dst = os.path.join(GSD_BASE, "index.html")
open(dst, "w", encoding="utf-8").write(out)
print("entry rebuilt:", dst)
