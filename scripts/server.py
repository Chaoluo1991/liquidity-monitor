#!/usr/bin/env python3
"""流动性监测看板 - 在线动态版服务
GET  /            看板
POST /api/refresh 重新采集+计算+重建单文件
GET  /api/status  状态
GET  /download    下载单文件离线版HTML
每日 06:30 自动刷新（容器/服务器时区）。
"""
import os, sys, json, subprocess, threading, time, datetime
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

BASE = os.environ.get("LQM_BASE", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(BASE)
STATE = {"last": None, "ok": None, "log": ""}
LOCK = threading.Lock()

def run_pipeline():
    with LOCK:
        log = []
        for step in ["scripts/refresh_daily.py", "scripts/compute.py", "scripts/make_xlsx.py", "scripts/build_offline.py"]:
            r = subprocess.run([sys.executable, step], capture_output=True, text=True, cwd=BASE)
            log.append(f"== {step} rc={r.returncode}\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}")
            if r.returncode != 0:
                STATE.update(last=str(datetime.datetime.now()), ok=False, log="\n".join(log))
                return False
        STATE.update(last=str(datetime.datetime.now()), ok=True, log="\n".join(log))
        return True

def scheduler():
    while True:
        now = datetime.datetime.now()
        nxt = now.replace(hour=6, minute=30, second=0, microsecond=0)
        if nxt <= now:
            nxt += datetime.timedelta(days=1)
        time.sleep((nxt - now).total_seconds())
        run_pipeline()

class H(SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path == "/":
            self.path = "/assets/index.html"
        elif self.path == "/api/status":
            return self._json({"online": True, **{k: STATE[k] for k in ("last", "ok")}})
        elif self.path == "/download":
            p = os.path.join(BASE, "流动性前瞻监测体系_单文件离线版.html")
            if os.path.exists(p):
                data = open(p, "rb").read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Disposition", "attachment; filename*=UTF-8''%E6%B5%81%E5%8A%A8%E6%80%A7%E5%89%8D%E7%9E%BB%E7%9B%91%E6%B5%8B%E4%BD%93%E7%B3%BB.html")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                return self.wfile.write(data)
            return self._json({"error": "not built"}, 404)
        return super().do_GET()
    def do_POST(self):
        if self.path == "/api/refresh":
            threading.Thread(target=run_pipeline, daemon=True).start()
            time.sleep(0.2)
            return self._json({"ok": True, "started": True})
        self._json({"error": "404"}, 404)
    def _json(self, obj, code=200):
        data = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

if __name__ == "__main__":
    threading.Thread(target=scheduler, daemon=True).start()
    port = int(os.environ.get("PORT", 8000))
    print(f"Serving on http://0.0.0.0:{port}")
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
