"""刀口 30 · 改传播与再读并发抢锁（race_prop_reread_voucher.py）。

真起 uvicorn 子进程打 HTTP，多线程并发「改传播」与「读钉再读」：
硬约束——改传播与再读并发须失败闭（200 或 409 PIN_LOCKED/PIN_DRIFT/读钉凭证空，
禁 500/串读/半截凭证），赢家必须同票完整，且赢后的读钉凭证必须可核到。

用法：
    python -I fixtures/30-pin-read-voucher/race_prop_reread_voucher.py [backend_dir]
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
import urllib.parse
import urllib.request
from pathlib import Path

脚本目录 = Path(__file__).resolve().parent
backend = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else 脚本目录.parents[1] / "backend"
sys.path.insert(0, str(backend))
实证根 = Path(os.environ.get("钉实证目录", 脚本目录))
端口 = os.environ.get("钉竞端口", "12230")
基 = f"http://127.0.0.1:{端口}"

tmp = Path(tempfile.mkdtemp(prefix="pin-voucher-race-"))
env = {**os.environ, "数据目录": str(tmp)}
env.pop("载界_读钉臂", None)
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

    st, ns = 呼("POST", "/演示/入册", {"别名": "竞读钉"})
    assert st == 200, ns
    st, m = 呼("POST", "/演示/申请挂载",
               {"名空间键": ns["名空间键"], "目标路径": "/race/v",
                "传播": "private", "钉法": "读世代"})
    assert st == 200, m
    mid = m["挂载号"]
    # 先立一笔凭证，保证并发撞的是「已有钉」的再读
    st, 初读 = 呼("GET", f"/mount/pin/{mid}/read")
    assert st == 200 and 初读["钉住灯"], 初读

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

    ts = []
    for i in range(6):
        ts.append(threading.Thread(target=改, args=(i,)))
        ts.append(threading.Thread(target=读, args=(i,)))
    for x in ts:
        x.start()
    for x in ts:
        x.join()

    for r in 结果:
        assert r["status"] in (200, 409), r
        if r["status"] == 409:
            assert r["body"]["detail"]["码"] in ("PIN_LOCKED", "PIN_DRIFT", "读钉凭证空"), r

    赢家 = [r for r in 结果 if r["status"] == 200 and r["线程"].startswith("改")]
    读200 = [r for r in 结果 if r["status"] == 200 and r["线程"].startswith("读")]
    assert 赢家, "至少一笔改传播应抢锁成功"

    # 赢家同票完整：改传播的核证必带钉住灯
    for r in 赢家:
        b = r["body"]
        assert b["valid"] and b["读快照哈希"].startswith("sha256:"), r
        assert b["凭证有无"] and b["钉住灯"], r

    gens = sorted(r["body"]["读世代"] for r in 赢家)
    assert gens == list(range(2, len(赢家) + 2)), gens

    # 赢后的再读必须核得到凭证、钉住灯不假亮，且世代落在已提交集
    提交世代 = set(gens) | {1}
    for r in 读200:
        b = r["body"]
        assert b["凭证有无"] and b["钉住灯"], r
        assert b["读世代"] in 提交世代, (r, 提交世代)

    st, 终 = 呼("GET", f"/mount/pin/{mid}")
    assert st == 200 and 终["valid"] and 终["钉住灯"] and 终["凭证有无"], (st, 终)
    assert 终["读世代"] == len(赢家) + 1, (终, gens)

    # 半截凭证无残留：凭证表里该挂载恰一行，且摘要等于挂载账期望侧
    st, csv = 呼("GET", "/核证/读钉凭证")
    assert st == 200 and csv["valid"], csv
    行 = [x for x in csv["证明"] if x.get("挂载号") == mid]
    assert len(行) == 1, 行
    assert 行[0]["解释摘要"] == 终["解释摘要"] and 行[0]["状态"] == "在钉", (行, 终)

    d = 实证根 / "读钉同票匣"
    d.mkdir(parents=True, exist_ok=True)
    (d / "07_并发改传播再读.json").write_text(
        json.dumps({"并发结果": 结果, "终态核证": 终,
                    "凭证行": 行, "提交世代": sorted(提交世代),
                    "结论": "改/再读并发失败闭，赢家同票完整且凭证可核，无半截凭证"},
                   ensure_ascii=False, indent=2),
        encoding="utf-8")
    print(f"RACE PROP/REREAD OK · {len(结果)} 线程，成功改 {len(赢家)} 笔，"
          f"成功读 {len(读200)} 笔，终世代 {终['读世代']}，凭证一行无半截")
finally:
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
    日志.close()
    shutil.rmtree(tmp, ignore_errors=True)
