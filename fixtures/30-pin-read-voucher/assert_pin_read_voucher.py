"""刀口 30 · 读钉凭证（挂载快照钉之后的再读闸）· 全量断言。

快照钉主路径（tip_14 冻结列 / 读世代）保留；本刀补「读钉凭证」：
读裁决成功同票写下挂载号/解释摘要/读世代/凭证时刻，其后改传播再读必须先碰到凭证。

用法（在仓库根或 backend/ 下均可）：
    python -I fixtures/30-pin-read-voucher/assert_pin_read_voucher.py [backend_dir]

活夹具（脚本跑库生成实证，不预置结果）：
- 读钉同票匣/  正例：读裁决 → 改传播 → 再读，凭证同票推进、钉住灯不假亮、
               拔凭证后再读整拒漂值（同票读钉臂）。
- 漂读缺口匣/  负例：缺口漂读臂下拔凭证后再读可触达但钉读钉缺口、熄灭钉住灯；
               拔凭证后改传播须按拍板臂收口；半截凭证卷回窗口前读世代。

夹具分匣；断言核对改传播后旧读；双写真相负例废（本刀只允许钉一侧）。
全程独立临时库，不碰 data-live；钉实证目录 环境变量可改输出。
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


tmp = Path(tempfile.mkdtemp(prefix="pin-voucher-"))
os.environ["数据目录"] = str(tmp)
os.environ.pop("载界_读钉臂", None)  # 默认拍中同票读钉臂

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

with TestClient(app) as c:
    ns = c.post("/演示/入册", json={"别名": "读钉凭证断言"}).json()
    ns键 = ns["名空间键"]

    # ===================== 读钉同票匣（正例） =====================
    e = c.post(
        "/演示/申请挂载",
        json={"名空间键": ns键, "源路径": "/v/src", "目标路径": "/v/e",
              "传播": "private", "钉法": "读世代"},
    ).json()
    eid = e["挂载号"]
    断言(e["读世代"] == 1 and e["读钉摘要"] == "", "申请时读钉凭证期望侧为空", e)

    # 读裁决成功：同票写下凭证时刻/解释摘要/读世代，钉住灯亮
    r1 = c.get(f"/mount/pin/{eid}/read").json()
    断言(r1["裁决传播"] == "private" and r1["凭证有无"] and r1["钉住灯"],
         "读裁决成功同票立读钉凭证，钉住灯亮", r1)
    断言(bool(r1["解释摘要"]) and r1["核对位"] == "ok",
         "读裁决回写解释摘要且核对位 ok", r1)
    pin1 = c.get(f"/mount/pin/{eid}").json()
    断言(pin1["凭证有无"] and pin1["钉住灯"] and bool(pin1["凭证时刻"]),
         "核证口交回凭证有无/钉住灯/凭证时刻", pin1)
    断言(pin1["解释摘要"] == r1["解释摘要"], "核证解释摘要与读裁决同源一致", pin1)
    存("读钉同票匣", "01_读裁决立凭证.json", {"读裁决": r1, "核证": pin1})

    # 改传播：凭证同票推进到新世代，钉住灯仍绿
    ch = c.post(f"/mnt/{eid}/prop", json={"传播": "slave", "升读世代": True}).json()
    断言(ch["读世代"] == 2 and ch["凭证有无"] and ch["钉住灯"],
         "改传播同票推进读钉凭证到新世代", ch)
    断言(ch["解释摘要"] != pin1["解释摘要"],
         "改传播后解释摘要随读世代更新（同票重钉）", {"前": pin1["解释摘要"], "后": ch["解释摘要"]})

    # 改传播后再读必须先碰凭证：核得到、值一致、钉住灯不假亮
    r2 = c.get(f"/mount/pin/{eid}/read").json()
    断言(r2["裁决传播"] == "slave" and r2["读世代"] == 2 and r2["凭证有无"] and r2["钉住灯"],
         "改传播后再读核得到读钉凭证且吐钉住值", r2)
    断言(r2["解释摘要"] == ch["解释摘要"],
         "改传播后再读解释摘要与凭证同笔（不漂）", {"读": r2["解释摘要"], "证": ch["解释摘要"]})
    存("读钉同票匣", "02_改传播再读核到凭证.json", {"改传播": ch, "再读": r2})

    # 传播牌三列与读接口同源：核证/读裁决/凭证态对拍
    pin2 = c.get(f"/mount/pin/{eid}").json()
    断言(pin2["当前传播"] == r2["裁决传播"] == "slave" and pin2["读世代"] == r2["读世代"] == 2,
         "传播牌当前列/读世代与读接口同源", {"核证": pin2, "读": r2})
    断言(pin2["解释摘要"] == r2["解释摘要"] and pin2["钉住灯"],
         "传播牌凭证态与读接口同源（不分裂）", pin2)

    # 拔凭证后同票读钉臂：再读整拒漂值，钉住灯不得假亮
    pv = c.post(f"/mount/pin/{eid}/pull-voucher").json()
    断言(pv["拔除行数"] == 1 and not pv["凭证有无"] and not pv["钉住灯"] and pv["核对位"] == "缺口",
         "拔凭证后核证立即缺口，钉住灯熄灭", pv)
    rr = c.get(f"/mount/pin/{eid}/read")
    断言(rr.status_code == 409 and rr.json()["detail"]["码"] == "读钉凭证空",
         "同票读钉臂拔凭证后再读整拒漂值（错码读钉凭证空）", rr.json())
    # 拔凭证后改传播同样撞凭证
    rc = c.post(f"/mnt/{eid}/prop", json={"传播": "shared", "升读世代": True})
    断言(rc.status_code == 409 and rc.json()["detail"]["码"] == "读钉凭证空",
         "同票读钉臂拔凭证后改传播亦撞读钉凭证空", rc.json())
    存("读钉同票匣", "03_拔凭证整拒.json",
      {"拔": pv, "再读": rr.json(), "再改": rc.json(),
       "结论": "同票读钉臂：无凭证不得漂读并宣称仍钉住"})

    # 错码不得与转移见证空混用
    断言(rr.json()["detail"]["码"] == "读钉凭证空" and "转移见证" not in rr.json()["detail"]["码"],
         "错码读钉凭证空与转移见证空不混用", rr.json())

    # ===================== 冻结列臂：只钉一侧，改当前列不重钉冻结侧 =====================
    f = c.post(
        "/演示/申请挂载",
        json={"名空间键": ns键, "源路径": "/v/src", "目标路径": "/v/f",
              "传播": "private", "钉法": "冻结列"},
    ).json()
    fid = f["挂载号"]
    rf1 = c.get(f"/mount/pin/{fid}/read").json()
    断言(rf1["裁决传播"] == "private" and rf1["凭证有无"] and rf1["钉住灯"],
         "冻结臂读裁决立凭证钉冻结侧", rf1)
    chf = c.post(f"/mnt/{fid}/prop", json={"传播": "shared"}).json()
    rf2 = c.get(f"/mount/pin/{fid}/read").json()
    断言(rf2["裁决传播"] == "private" and rf2["解释摘要"] == rf1["解释摘要"]
         and rf2["钉住灯"],
         "冻结臂改当前列后旧读结果不变、凭证不被当前列重钉", {"首": rf1, "再": rf2})

    # 钉位双开负例：读钉证据只许钉一侧，强行按另一侧验证须拒
    from app.modules import 读钉凭证 as 券  # noqa: E402
    from app.db import 连接 as 建连  # noqa: E402

    with 建连() as cc:
        双开拒 = False
        try:
            券.铸造凭证(cc, fid, "x", 0, 券.钉侧_世代, "shared")  # 冻结臂挂载按世代侧立凭证
        except 券.凭证异常:
            双开拒 = True
        cc.rollback()
    断言(双开拒, "钉位双开即破不变量：冻结臂挂载拒绝按世代侧立凭证")
    存("读钉同票匣", "04_只钉一侧.json",
      {"冻结首读": rf1, "改当前列再读": rf2, "双开拒": True,
       "结论": "读钉证据只许钉一侧，钉位双开即拒"})

    # ===================== 半截凭证卷回窗口前读世代 =====================
    h = c.post(
        "/演示/申请挂载",
        json={"名空间键": ns键, "目标路径": "/v/h", "传播": "private", "钉法": "读世代"},
    ).json()
    hid = h["挂载号"]
    c.get(f"/mount/pin/{hid}/read")  # 立凭证
    before = c.get(f"/mount/pin/{hid}").json()
    os.environ["钉_注入_回滚"] = hid
    ri = c.post(f"/mnt/{hid}/prop", json={"传播": "private", "升读世代": True})
    del os.environ["钉_注入_回滚"]
    after = c.get(f"/mount/pin/{hid}").json()
    断言(ri.status_code == 409 and ri.json()["detail"]["码"] == "PIN_DRIFT",
         "半截凭证注入票据失败", ri.json())
    for 键 in ("读世代", "解释摘要", "凭证时刻", "钉住灯", "核对位"):
        断言(before[键] == after[键],
             f"半截凭证卷回窗口前读世代（{键}不半截）", {"前": before[键], "后": after[键]})
    # 窗口前读世代：注入失败后传播/世代均回到票前，凭证仍可复核
    断言(after["当前传播"] == before["当前传播"] and after["读世代"] == before["读世代"],
         "半截凭证回滚后传播与读世代回到票前值", {"前": before, "后": after})
    存("漂读缺口匣", "01_半截凭证卷回.json", {"拒": ri.json(), "票前": before, "票后": after})

    # ===================== 邻挂读钉凭证隔离 =====================
    n2 = c.post(
        "/演示/申请挂载",
        json={"名空间键": ns键, "目标路径": "/v/邻", "传播": "private", "钉法": "读世代"},
    ).json()
    nid = n2["挂载号"]
    断言(n2["读钉摘要"] == "" and n2["读钉世代"] == 0,
         "邻挂申请时凭证期望侧独立为空", n2)
    rn = c.get(f"/mount/pin/{nid}/read").json()
    断言(rn["读世代"] == 1 and rn["解释摘要"] != pin2["解释摘要"],
         "邻挂读钉凭证各自独立（不串邻居凭证）", {"邻": rn, "前": pin2})
    存("读钉同票匣", "05_邻挂凭证隔离.json",
      {"邻挂": rn, "本挂载凭证摘要": pin2["解释摘要"]})

    # ===================== 核证口六字段齐备 =====================
    vv = c.get("/载界验").json()
    断言("读钉核证" in vv and vv["臂"] == "同票读钉", "载界验同源交回读钉核证与拍板臂", vv)
    断言(any(x["核对位"] == "缺口" for x in vv["读钉核证"]),
         "载界验如实展示读钉缺口（拔凭证挂载）", vv["读钉核证"])
    csv = c.get("/核证/读钉凭证").json()
    必备 = {"挂载号", "解释摘要", "读世代", "凭证有无", "钉住灯", "核对位"}
    断言(必备.issubset(set(csv["核对"][0].keys())), "读钉凭证核证口六字段齐备", csv["核对"][0])
    断言(csv["错码"] == "读钉凭证空", "核证口交回专用错码读钉凭证空", csv)
    存("读钉同票匣", "06_核证口六字段.json",
      {"核对首行": csv["核对"][0], "错码": csv["错码"], "臂": csv["臂"]})

# ===================== 漂读缺口匣（切换拍板臂） =====================
tmp2 = Path(tempfile.mkdtemp(prefix="pin-voucher-gap-"))
os.environ["数据目录"] = str(tmp2)
os.environ["载界_读钉臂"] = "缺口漂读"

# 重新加载 app（模块级 拍板 每票读环境变量，无需重导入）
with TestClient(app) as c:
    ns = c.post("/演示/入册", json={"别名": "缺口臂断言"}).json()
    ns键 = ns["名空间键"]
    e = c.post(
        "/演示/申请挂载",
        json={"名空间键": ns键, "目标路径": "/g/e", "传播": "private", "钉法": "读世代"},
    ).json()
    eid = e["挂载号"]
    c.get(f"/mount/pin/{eid}/read")
    c.post(f"/mnt/{eid}/prop", json={"传播": "slave", "升读世代": True})
    钉 = c.get(f"/mount/pin/{eid}/read").json()
    断言(钉["钉住灯"], "缺口臂切换前钉住灯亮", 钉)

    pv = c.post(f"/mount/pin/{eid}/pull-voucher").json()
    断言(not pv["钉住灯"] and pv["核对位"] == "缺口", "缺口臂拔凭证后核证缺口", pv)

    # 缺口漂读臂：再读允许触达，但必须钉读钉缺口、熄灭钉住宣称
    rr = c.get(f"/mount/pin/{eid}/read")
    断言(rr.status_code == 200, "缺口漂读臂拔凭证后再读允许触达", rr.json())
    b = rr.json()
    断言(b["缺口"] is True and not b["钉住灯"] and not b["凭证有无"],
         "缺口漂读臂再读钉读钉缺口、熄灭钉住宣称", b)
    # 无凭证不得维持钉住绿却吐未钉值 → 核证/载界验都不得绿
    pin = c.get(f"/mount/pin/{eid}").json()
    断言(pin["核对位"] == "缺口" and not pin["钉住灯"],
         "缺口后核证不得假亮（不吐未钉值冒充钉住）", pin)
    # 缺口不因再读触达而自愈
    rr2 = c.get(f"/mount/pin/{eid}/read").json()
    断言(rr2["核对位"] == "缺口" and not rr2["钉住灯"],
         "缺口漂读臂再读不自愈钉住灯", rr2)
    # 拔凭证后改传播仍须按选定臂收口（读钉凭证空失败闭）
    rc = c.post(f"/mnt/{eid}/prop", json={"传播": "private", "升读世代": True})
    断言(rc.status_code == 409 and rc.json()["detail"]["码"] == "读钉凭证空",
         "缺口臂拔凭证后改传播仍撞读钉凭证空失败闭", rc.json())
    存("漂读缺口匣", "02_缺口漂读静止.json",
      {"拔": pv, "再读": b, "核证": pin, "再改": rc.json(),
       "结论": "缺口漂读臂：可触达但钉读钉缺口熄灭钉住灯，改传播失败闭"})

shutil.rmtree(tmp, ignore_errors=True)
shutil.rmtree(tmp2, ignore_errors=True)
os.environ.pop("载界_读钉臂", None)

print(f"ASSERT PIN READ VOUCHER OK · {len(通过)} 条断言全过：")
for n in 通过:
    print("  -", n)
print("实证目录：", 实证根)
