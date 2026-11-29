
"""tip_14 端到端 HTTP 验收（手工核对用，不属自动化断言集）：

1. 复制旧版 data-live 库启动，验证 ALTER 迁移与回填不破坏既有数据；
2. 精确核对 GET /mount/pin/{挂载号} 字段：挂载号/冻结传播/当前传播/读世代/valid；
3. 两臂区分、PIN_DRIFT、审计同源全链路走真实 HTTP。
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(os.environ.get("WORKSPACE", "/workspace"))
backend = ROOT / "backend"
端口 = "12215"
基 = f"http://127.0.0.1:{端口}"


def 呼(method, path, body=None):
    q = urllib.parse.quote(path, safe="/")
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(
        基 + q, data=data, method=method,
        headers={"Content-Type": "application/json"} if data else {},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())
    except urllib.error.URLError:
        return 0, {"transport": "未就绪"}


tmp = Path(tempfile.mkdtemp(prefix="pin-e2e-"))

旧库 = backend / "data-live" / "载界.db"
if 旧库.exists():
    (tmp / "data-live").mkdir()
    shutil.copy2(旧库, tmp / "data-live" / "载界.db")
env = {**os.environ, "数据目录": str(tmp / "data-live")}
日志 = open(tmp / "uvicorn.log", "w", encoding="utf-8")
p = subprocess.Popen(
    [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", 端口],
    cwd=str(backend), env=env, stdout=日志, stderr=subprocess.STDOUT,
)
try:
    for _ in range(60):
        st, _ = 呼("GET", "/健康")
        if st == 200:
            break
        time.sleep(0.25)
    else:
        raise RuntimeError((tmp / "uvicorn.log").read_text(encoding="utf-8"))

    
    rows = 呼("GET", "/挂载账")[1]
    for r in rows:
        assert r["钉法"] == "冻结列" and r["冻结传播"] == r["传播"] and r["hash_alg"] == "sha256", r
    v = 呼("GET", "/载界验")[1]
    assert v["valid"], v
    print(f"迁移 OK：旧库 {len(rows)} 行回填钉列，载界验 valid={v['valid']}")

    ns = 呼("POST", "/演示/入册", {"别名": "e2e"})[1]
    f = 呼("POST", "/演示/申请挂载",
           {"名空间键": ns["名空间键"], "目标路径": "/e2e/f", "传播": "private", "钉法": "冻结列"})[1]
    e = 呼("POST", "/演示/申请挂载",
           {"名空间键": ns["名空间键"], "目标路径": "/e2e/e", "传播": "shared", "钉法": "读世代"})[1]

    
    pf = 呼("GET", f"/mount/pin/{f['挂载号']}")[1]
    必备 = {"挂载号", "冻结传播", "当前传播", "读世代", "valid"}
    assert 必备.issubset(pf.keys()), pf.keys()
    assert (pf["挂载号"], pf["冻结传播"], pf["当前传播"], pf["读世代"], pf["valid"]) == (
        f["挂载号"], "private", "private", 0, True)
    assert pf["hash_alg"] == "sha256" and pf["读快照哈希"].startswith("sha256:")
    print("核证精确字段 OK：", {k: pf[k] for k in 必备})

    
    呼("POST", f"/mnt/{f['挂载号']}/prop", {"传播": "shared"})
    assert 呼("GET", f"/mount/pin/{f['挂载号']}/read")[1]["裁决传播"] == "private"
    
    assert 呼("POST", f"/mnt/{e['挂载号']}/prop", {"传播": "slave", "升读世代": False})[0] == 409
    呼("POST", f"/mnt/{e['挂载号']}/prop", {"传播": "slave", "升读世代": True})
    assert 呼("GET", f"/mount/pin/{e['挂载号']}/read")[1]["裁决传播"] == "slave"
    
    呼("POST", f"/mount/pin/{e['挂载号']}/wipe-epoch")
    assert 呼("POST", f"/mnt/{e['挂载号']}/prop", {"传播": "private", "升读世代": True})[1]["detail"]["码"] == "PIN_DRIFT"
    
    assert 呼("GET", f"/mount/pin/{f['挂载号']}/mix")[1]["detail"]["码"] == "PIN_DRIFT"
    
    aud = 呼("GET", "/钉审计")[1]
    assert any(a["事件"] == "双列混读拒" for a in aud) and any(a["事件"] == "读裁决" for a in aud)
    print("E2E OK：两臂区分、PIN_DRIFT、抹世代闭、审计同源全部通过")
finally:
    p.terminate()
    try:
        p.wait(timeout=10)
    except subprocess.TimeoutExpired:
        p.kill()
    日志.close()
    shutil.rmtree(tmp, ignore_errors=True)
