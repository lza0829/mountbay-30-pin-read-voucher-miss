
"""tip_14 · 改传播与读裁决并发抢锁（race_prop_read.py）。

真起 uvicorn 子进程打 HTTP，多线程并发「改传播」与「读裁决」：
硬约束——改传播与读并发须失败闭（200 或 409 PIN_LOCKED/PIN_DRIFT，禁 500/串读），
赢家结果必须完整同票，输家不得看见半截新传播。

用法：
    python -I fixtures/14-mount-snapshot-pin/race_prop_read.py [backend_dir]
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import urllib.parse
from pathlib import Path

脚本目录 = Path(__file__).resolve().parent
backend = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else 脚本目录.parents[1] / "backend"
sys.path.insert(0, str(backend))
实证根 = Path(os.environ.get("钉实证目录", 脚本目录))
端口 = os.environ.get("钉竞端口", "12214")
基 = f"http://127.0.0.1:{端口}"

tmp = Path(tempfile.mkdtemp(prefix="pin-race-"))
env = {**os.environ, "数据目录": str(tmp)}
py = sys.executable
日志 = open(tmp / "uvicorn.log", "w", encoding="utf-8")
proc = subprocess.Popen(
    [py, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", 端口],
    cwd=str(backend), env=env,
    stdout=日志, stderr=subprocess.STDOUT, text=True,
)


def 呼(method: str, path: str, body: dict | None = None):
    
    qpath = urllib.parse.quote(path, safe="/")
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(
        基 + qpath, data=data, method=method,
        headers={"Content-Type": "application/json"} if data else {},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as ex:
        return ex.code, json.loads(ex.read().decode())
    except urllib.error.URLError as ex:
        return 0, {"transport": str(ex)}


try:
    
    for _ in range(60):
        try:
            st, _ = 呼("GET", "/健康")
            if st == 200:
                break
        except Exception:
            pass
        time.sleep(0.25)
    else:
        日志.flush()
        raise RuntimeError("后端未就绪：\n" + (tmp / "uvicorn.log").read_text(encoding="utf-8"))

    st, ns = 呼("POST", "/演示/入册", {"别名": "竞"})
    assert st == 200, ns
    st, m = 呼("POST", "/演示/申请挂载",
               {"名空间键": ns["名空间键"], "目标路径": "/race/mnt",
                "传播": "private", "钉法": "读世代"})
    assert st == 200, m
    mid = m["挂载号"]

    结果 = []
    锁 = threading.Lock()

    def 改(i):
        st, body = 呼("POST", f"/mnt/{mid}/prop",
                      {"传播": "shared" if i % 2 else "slave", "升读世代": True})
        with 锁:
            结果.append({"线程": f"改{i}", "status": st, "body": body})

    def 读(i):
        st, body = 呼("GET", f"/mount/pin/{mid}/read")
        with 锁:
            结果.append({"线程": f"读{i}", "status": st, "body": body})

    t = []
    for i in range(6):
        t.append(threading.Thread(target=改, args=(i,)))
        t.append(threading.Thread(target=读, args=(i,)))
    for x in t:
        x.start()
    for x in t:
        x.join()

    
    for r in 结果:
        assert r["status"] in (200, 409), r
        if r["status"] == 409:
            assert r["body"]["detail"]["码"] in ("PIN_LOCKED", "PIN_DRIFT"), r

    赢家 = [r for r in 结果 if r["status"] == 200 and r["线程"].startswith("改")]
    读200 = [r for r in 结果 if r["status"] == 200 and r["线程"].startswith("读")]
    assert 赢家, "至少一笔改传播应抢锁成功"
    
    for r in 赢家:
        b = r["body"]
        assert b["valid"] and b["读快照哈希"].startswith("sha256:"), r
        assert b["当前传播"] in ("shared", "slave"), r
    
    gens = sorted(r["body"]["读世代"] for r in 赢家)
    assert gens == list(range(2, len(赢家) + 2)), gens
    
    提交世代 = set(gens) | {1}
    for r in 读200:
        解 = r["body"]["解释来源"]
        g = int(解.split("读世代")[1].rstrip("）)"))
        assert g in 提交世代, (r, 提交世代)
        assert r["body"]["hash_alg"] == "sha256", r

    st, 终 = 呼("GET", f"/mount/pin/{mid}")
    assert st == 200 and 终["valid"] and 终["读世代"] == len(赢家) + 1, (st, 终, gens)

    
    
    import sqlite3  

    import app.db as dbm  

    竞库 = tmp / "竞锁.db"
    原库路径 = dbm.库路径
    dbm.库路径 = 竞库
    try:
        ca = dbm.连接()
        ca.execute("BEGIN IMMEDIATE")  
        cb = dbm.连接()
        try:
            cb.execute("BEGIN IMMEDIATE")
            raise AssertionError("B 不该抢到锁")
        except sqlite3.OperationalError as ex:
            assert "locked" in str(ex).lower(), str(ex)
            锁证 = {"因": str(ex), "结论": "预留锁在握时并发方失败闭，路由映射 PIN_LOCKED"}
        cb.rollback()
        ca.rollback()
        ca.close()
        cb.close()
    finally:
        dbm.库路径 = 原库路径

    d = 实证根 / "live_read_epoch"
    d.mkdir(parents=True, exist_ok=True)
    (d / "05_并发抢锁.json").write_text(
        json.dumps({"并发结果": 结果, "终态核证": 终, "锁失败闭": 锁证,
                    "结论": "改/读并发失败闭，赢家同票完整，输家无半截可读"},
                   ensure_ascii=False, indent=2),
        encoding="utf-8")
    print(f"RACE PROP/READ OK · {len(结果)} 线程，成功改 {len(赢家)} 笔，"
          f"成功读 {len(读200)} 笔，终世代 {终['读世代']}，无500无半截")
finally:
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
    日志.close()
    shutil.rmtree(tmp, ignore_errors=True)
