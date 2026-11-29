
"""tip_14 挂载快照钉 · 全量断言。

用法（在仓库根或 backend/ 下均可）：
    python -I fixtures/14-mount-snapshot-pin/assert_pin_epoch.py [backend_dir]

活夹具：实证 JSON 写入 live_freeze_col/、live_read_epoch/、pin_mix/、drift/。
全程独立临时库，不碰 data-live；fixtures 目录只读挂载时可用 钉实证目录 环境变量改输出。
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path


脚本目录 = Path(__file__).resolve().parent
backend = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else 脚本目录.parents[1] / "backend"
sys.path.insert(0, str(backend))

实证根 = Path(os.environ.get("钉实证目录", 脚本目录))
通过 = []


def 断言(cond: bool, 名: str, 实证: dict | None = None) -> None:
    if not cond:
        raise AssertionError(f"断言失败：{名} {json.dumps(实证 or {}, ensure_ascii=False)}")
    通过.append(名)


def 存(子目录: str, 名: str, 负载: dict) -> None:
    d = 实证根 / 子目录
    d.mkdir(parents=True, exist_ok=True)
    (d / 名).write_text(json.dumps(负载, ensure_ascii=False, indent=2), encoding="utf-8")


tmp = Path(tempfile.mkdtemp(prefix="pin-assert-"))
os.environ["数据目录"] = str(tmp)

from fastapi.testclient import TestClient  

from app.main import app  

with TestClient(app) as c:
    ns = c.post("/演示/入册", json={"别名": "钉断言"}).json()
    ns键 = ns["名空间键"]

    
    f = c.post(
        "/演示/申请挂载",
        json={"名空间键": ns键, "源路径": "/f/src", "目标路径": "/f/mnt",
              "传播": "private", "钉法": "冻结列"},
    ).json()
    fid = f["挂载号"]
    断言(f["钉法"] == "冻结列" and f["冻结传播"] == "private" and f["hash_alg"] == "sha256",
         "冻结臂-申请瞬间写入不可变冻结传播与hash_alg", f)
    存("live_freeze_col", "01_申请.json", f)

    pin0 = c.get(f"/mount/pin/{fid}").json()
    断言(pin0["valid"] and pin0["冻结传播"] == pin0["当前传播"] == "private",
         "核证五字段齐备且申请即valid", pin0)

    
    ch = c.post(f"/mnt/{fid}/prop", json={"传播": "shared"}).json()
    断言(ch["当前传播"] == "shared" and ch["冻结传播"] == "private" and ch["valid"],
         "冻结臂-改当前列不得污染冻结字段", ch)
    rd = c.get(f"/mount/pin/{fid}/read").json()
    断言(rd["裁决传播"] == "private" and rd["解释来源"] == "冻结传播列",
         "冻结臂-改传播后旧读结果必须不变", rd)
    pin1 = c.get(f"/mount/pin/{fid}").json()
    断言(pin1["冻结传播"] == "private" and pin1["当前传播"] == "shared" and pin1["valid"],
         "冻结臂-核证冻结/当前分列对拍", pin1)
    存("live_freeze_col", "02_改当前列后读.json",
      {"改后核证": pin1, "读裁决": rd, "结论": "当前列漂→shared，读仍咬冻结private"})

    
    断言(f["冻结传播"] == pin1["冻结传播"] == f["传播"],
         "申请瞬间冻结值与核证冻结传播对拍一致")

    
    e = c.post(
        "/演示/申请挂载",
        json={"名空间键": ns键, "源路径": "/e/src", "目标路径": "/e/mnt",
              "传播": "private", "钉法": "读世代"},
    ).json()
    eid = e["挂载号"]
    断言(e["钉法"] == "读世代" and e["读世代"] == 1 and e["冻结传播"] == ""
         and e["读快照哈希"].startswith("sha256:"), "世代臂-申请即首代钉快照", e)
    存("live_read_epoch", "01_申请.json", e)

    
    before = c.get(f"/mount/pin/{eid}").json()
    r = c.post(f"/mnt/{eid}/prop", json={"传播": "slave", "升读世代": False})
    断言(r.status_code == 409 and r.json()["detail"]["码"] == "PIN_DRIFT",
         "世代臂-缺升世代则改传播整票失败(PIN_DRIFT)", r.json())
    after = c.get(f"/mount/pin/{eid}").json()
    断言(after["当前传播"] == before["当前传播"] == "private"
         and after["读世代"] == before["读世代"] == 1,
         "世代臂-失败票不留半截，传播与世代均未动", {"before": before, "after": after})
    存("live_read_epoch", "02_缺升世代被拒.json",
      {"拒": r.json(), "票后核证": after, "结论": "导航下拉冒充升世代被拒"})

    
    ok = c.post(f"/mnt/{eid}/prop", json={"传播": "slave", "升读世代": True}).json()
    断言(ok["当前传播"] == "slave" and ok["读世代"] == 2 and ok["valid"],
         "世代臂-同票升读世代并重钉哈希", ok)
    rde = c.get(f"/mount/pin/{eid}/read").json()
    断言(rde["裁决传播"] == "slave" and rde["解释来源"] == "当前传播列@读世代2",
         "世代臂-读咬当前列且带钉世代", rde)
    存("live_read_epoch", "03_同票升世代.json", {"核证": ok, "读裁决": rde})

    
    ok2 = c.post(f"/mnt/{eid}/prop", json={"传播": "shared", "升读世代": True}).json()
    断言(ok2["读世代"] == 3 and ok2["当前传播"] == "shared", "读世代号单调递增", ok2)

    
    断言(c.get(f"/mount/pin/{fid}/read").json()["裁决传播"] == "private",
         "区分点A-冻结臂旧读结果不变")
    断言(c.get(f"/mount/pin/{eid}/read").json()["裁决传播"] == "shared",
         "区分点B-世代臂旧读结果随同票升代而变")

    
    w = c.post(f"/mount/pin/{eid}/wipe-epoch").json()
    断言(w["读世代"] == 0 and w["读快照哈希"] == "" and w["valid"] is False,
         "抹世代后核证立即invalid", w)
    rw = c.post(f"/mnt/{eid}/prop", json={"传播": "private", "升读世代": True})
    断言(rw.status_code == 409 and rw.json()["detail"]["码"] == "PIN_DRIFT",
         "抹世代后再改传播必须失败(PIN_DRIFT)", rw.json())
    rr = c.get(f"/mount/pin/{eid}/read")
    断言(rr.status_code == 409 and rr.json()["detail"]["码"] == "PIN_DRIFT",
         "抹世代后读裁决失败闭，不吐半截传播", rr.json())
    存("drift", "01_抹世代再改再读.json",
      {"抹后": w, "再改": rw.json(), "再读": rr.json()})
    
    rwf = c.post(f"/mount/pin/{fid}/wipe-epoch")
    断言(rwf.status_code == 409 and rwf.json()["detail"]["码"] == "PIN_DRIFT",
         "区分点C-冻结臂抹世代被拒，两臂行为可区分", rwf.json())

    
    for mid in (fid, eid):
        rm = c.get(f"/mount/pin/{mid}/mix")
        断言(rm.status_code == 409 and rm.json()["detail"]["码"] == "PIN_DRIFT",
             f"双列混读负例必须红 PIN_DRIFT（{mid}）", rm.json())
        存("pin_mix", f"混读拒_{mid}.json",
           {"端点": f"/mount/pin/{mid}/mix", "响应": rm.json(),
            "结论": "同时参考冻结列与当前列=双解，拒绝出读结果"})

    
    e2 = c.post(
        "/演示/申请挂载",
        json={"名空间键": ns键, "目标路径": "/e2/mnt", "传播": "private", "钉法": "读世代"},
    ).json()
    断言(e2["读世代"] == 1, "邻挂载世代从1独立起代，不串邻居的3", {"邻": e2, "前": ok2})
    存("live_read_epoch", "04_邻挂载世代隔离.json",
       {"本挂载世代": ok2["读世代"], "邻挂载世代": e2["读世代"]})

    
    os.environ["钉_注入_回滚"] = fid
    ri = c.post(f"/mnt/{fid}/prop", json={"传播": "slave"})
    del os.environ["钉_注入_回滚"]
    断言(ri.status_code == 409 and ri.json()["detail"]["码"] == "PIN_DRIFT",
          "注入失败票返回PIN_DRIFT", ri.json())
    pf = c.get(f"/mount/pin/{fid}").json()
    断言(pf["当前传播"] == "shared" and pf["冻结传播"] == "private" and pf["valid"],
          "半截改传播整笔回滚，当前列恢复票前值", pf)
    存("live_freeze_col", "03_半截回滚.json", {"拒": ri.json(), "回滚后核证": pf})

    
    aud = c.get("/钉审计").json()
    断言(any(a["事件"] == "读裁决" and a["解释来源"] == "冻结传播列" for a in aud),
          "审计留痕-冻结臂读裁决解释来源")
    断言(any(a["事件"] == "双列混读拒" and "PIN_DRIFT" in a["结果"] for a in aud),
          "审计留痕-混读拒绝入账")
    断言(any(a["事件"] == "改传播拒" and "PIN_DRIFT" in a["结果"] for a in aud),
          "审计留痕-缺升世代的失败票可追溯")
    断言(any(a["事件"] == "读裁决拒" and "PIN_DRIFT" in a["结果"] for a in aud),
          "审计留痕-抹世代后读失败闭可追溯")
    断言(all(a["挂载号"] for a in aud), "审计每行可回溯挂载号")
    存("drift", "02_审计流水.json", {"流水": aud})

    
    rows = c.get("/挂载账").json()
    台账 = {r["挂载号"]: r for r in rows}
    for mid in (fid, eid):
        p = c.get(f"/mount/pin/{mid}").json()
        t = 台账[mid]
        断言(p["冻结传播"] == t["冻结传播"] and p["当前传播"] == t["传播"]
             and p["读世代"] == t["读世代"],
             f"传播台三列与核证同源（{mid}）", {"核证": p, "台账": {
                 "冻结传播": t["冻结传播"], "传播": t["传播"], "读世代": t["读世代"]}})

    
    v = c.get("/载界验").json()
    核 = {x["挂载号"]: x for x in v["钉核证"]}
    断言(fid in 核 and 核[fid]["解释来源"] == "冻结传播列" and 核[fid]["valid"],
          "载界验展示冻结臂解释来源", 核[fid])
    断言(eid in 核 and 核[eid]["valid"] is False and "读世代0" in 核[eid]["解释来源"],
          "载界验如实展示抹世代臂invalid", 核[eid])

    
    um = c.post(f"/mnt/{fid}/umount")
    断言(um.status_code == 200 and um.json()["状态"] == "已卸", "冻结臂可正常卸载")
    ru = c.get(f"/mount/pin/{fid}/read")
    断言(ru.status_code == 409 and ru.json()["detail"]["码"] == "PIN_DRIFT",
          "已卸条目不参与在挂读裁决", ru.json())

shutil.rmtree(tmp, ignore_errors=True)
print(f"ASSERT PIN EPOCH OK · {len(通过)} 条断言全过：")
for n in 通过:
    print("  -", n)
print("实证目录：", 实证根)
