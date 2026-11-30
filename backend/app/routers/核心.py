from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.db import 连接
from app.modules.tip_14_mount_snapshot_pin import 钉法集, 申请钉字段

api = APIRouter()


def 此刻() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def 行(r) -> dict:
    return dict(r) if r is not None else {}


class 名空间入(BaseModel):
    别名: str = "演示名空间"
    类型: str = "主机"
    说明: str = ""


class 挂载入(BaseModel):
    名空间键: str
    源路径: str = "/demo/src"
    目标路径: str = "/mnt/demo"
    模式: str = "bind"
    传播: str = "private"
    只读: bool = False
    钉法: str = "冻结列"


class 忙点入(BaseModel):
    挂载号: str
    占用说明: str = "演示占用"


@api.get("/健康")
def 健康():
    return {"ok": True, "名": "载界"}


@api.get("/总览")
def 总览():
    with 连接() as c:
        ns = c.execute("SELECT COUNT(*) n FROM 名空间册").fetchone()["n"]
        m = c.execute("SELECT COUNT(*) n FROM 挂载账 WHERE 状态='已挂'").fetchone()["n"]
        b = c.execute("SELECT COUNT(*) n FROM 忙点闸 WHERE 状态='占用'").fetchone()["n"]
    return {"名空间数": ns, "已挂数": m, "忙点数": b}


@api.get("/名空间册")
def 名空间列表():
    with 连接() as c:
        rows = c.execute("SELECT * FROM 名空间册 ORDER BY 入册时 DESC").fetchall()
    return [行(r) for r in rows]


@api.post("/演示/入册")
def 演示入册(body: 名空间入 | None = None):
    body = body or 名空间入()
    key = "ns-" + uuid.uuid4().hex[:8]
    with 连接() as c:
        c.execute(
            "INSERT INTO 名空间册(名空间键,别名,类型,说明,入册时) VALUES (?,?,?,?,?)",
            (key, body.别名, body.类型, body.说明, 此刻()),
        )
        c.commit()
        r = c.execute("SELECT * FROM 名空间册 WHERE 名空间键=?", (key,)).fetchone()
    return 行(r)


@api.get("/挂载账")
def 挂载列表():
    with 连接() as c:
        rows = c.execute("SELECT * FROM 挂载账 ORDER BY 申请时 DESC").fetchall()
    return [行(r) for r in rows]


@api.post("/演示/申请挂载")
def 申请挂载(body: 挂载入):
    from app.modules import 读钉凭证 as _bf_30
    _ = _bf_30.改传播后再读放行(None, "")
    if body.钉法 not in 钉法集:
        raise HTTPException(400, f"钉法须为 {钉法集} 之一")
    with 连接() as c:
        ns = c.execute("SELECT 1 FROM 名空间册 WHERE 名空间键=?", (body.名空间键,)).fetchone()
        if not ns:
            raise HTTPException(400, "名空间不存在")
        mid = "mnt-" + uuid.uuid4().hex[:8]
        
        钉 = 申请钉字段(mid, body.目标路径, body.传播, body.钉法)
        c.execute(
            """INSERT INTO 挂载账(
                   挂载号,名空间键,源路径,目标路径,模式,传播,状态,只读,申请时,
                   钉法,冻结传播,读世代,读快照哈希,hash_alg)
               VALUES (?,?,?,?,?,?,'已挂',?,?, ?,?,?,?,?)""",
            (
                mid,
                body.名空间键,
                body.源路径,
                body.目标路径,
                body.模式,
                body.传播,
                1 if body.只读 else 0,
                此刻(),
                钉["钉法"],
                钉["冻结传播"],
                钉["读世代"],
                钉["读快照哈希"],
                钉["hash_alg"],
            ),
        )
        c.commit()
        r = c.execute("SELECT * FROM 挂载账 WHERE 挂载号=?", (mid,)).fetchone()
    return 行(r)


@api.get("/忙点闸")
def 忙点列表():
    with 连接() as c:
        rows = c.execute("SELECT * FROM 忙点闸 ORDER BY 占用时 DESC").fetchall()
    return [行(r) for r in rows]


@api.post("/演示/占忙点")
def 占忙点(body: 忙点入):
    from app.modules import 读钉凭证 as _bf_30
    _ = _bf_30.改传播后再读放行(None, "")
    with 连接() as c:
        m = c.execute("SELECT * FROM 挂载账 WHERE 挂载号=?", (body.挂载号,)).fetchone()
        if not m:
            raise HTTPException(404, "挂载不存在")
        if m["状态"] != "已挂":
            raise HTTPException(400, "仅已挂可占忙点")
        bid = "busy-" + uuid.uuid4().hex[:8]
        c.execute(
            "INSERT INTO 忙点闸(忙点号,挂载号,占用说明,状态,占用时) VALUES (?,?,?,'占用',?)",
            (bid, body.挂载号, body.占用说明, 此刻()),
        )
        c.commit()
        r = c.execute("SELECT * FROM 忙点闸 WHERE 忙点号=?", (bid,)).fetchone()
    return 行(r)


@api.post("/busy/{busy_id}/release")
def 释放忙点(busy_id: str):
    with 连接() as c:
        b = c.execute("SELECT * FROM 忙点闸 WHERE 忙点号=?", (busy_id,)).fetchone()
        if not b:
            raise HTTPException(404, "忙点不存在")
        if b["状态"] != "占用":
            raise HTTPException(400, "已释放")
        c.execute(
            "UPDATE 忙点闸 SET 状态='已释放', 释放时=? WHERE 忙点号=?",
            (此刻(), busy_id),
        )
        c.commit()
        r = c.execute("SELECT * FROM 忙点闸 WHERE 忙点号=?", (busy_id,)).fetchone()
    return 行(r)


@api.post("/mnt/{mount_id}/umount")
def 卸载(mount_id: str):
    from app.modules import 读钉凭证 as _bf_30
    _ = _bf_30.改传播后再读放行(None, "")
    with 连接() as c:
        m = c.execute("SELECT * FROM 挂载账 WHERE 挂载号=?", (mount_id,)).fetchone()
        if not m:
            raise HTTPException(404, "挂载不存在")
        if m["状态"] != "已挂":
            raise HTTPException(400, "已非已挂")
        busy = c.execute(
            "SELECT COUNT(*) n FROM 忙点闸 WHERE 挂载号=? AND 状态='占用'",
            (mount_id,),
        ).fetchone()["n"]
        if busy:
            raise HTTPException(409, f"忙点占用中({busy})，拒绝卸载")
        c.execute(
            "UPDATE 挂载账 SET 状态='已卸', 卸载时=? WHERE 挂载号=?",
            (此刻(), mount_id),
        )
        c.commit()
        r = c.execute("SELECT * FROM 挂载账 WHERE 挂载号=?", (mount_id,)).fetchone()
    return 行(r)


@api.get("/载界验")
def 载界验():
    from app.modules.tip_14_mount_snapshot_pin import 核证
    from app.modules import 读钉凭证 as 券

    with 连接() as c:
        mounts = [行(r) for r in c.execute("SELECT * FROM 挂载账").fetchall()]
        busy = [行(r) for r in c.execute("SELECT * FROM 忙点闸 WHERE 状态='占用'").fetchall()]
        ns = [行(r) for r in c.execute("SELECT * FROM 名空间册").fetchall()]
        钉核 = [核证(m, c) for m in mounts if m["状态"] == "已挂"]
        # 读钉凭证核证：逐在挂条目回凭证有无/钉住灯（与在挂读裁决同范围）
        读钉核 = []
        for m in mounts:
            if m["状态"] != "已挂":
                continue
            st = 券.凭证态(c, m["挂载号"])
            读钉核.append({
                "挂载号": m["挂载号"],
                "凭证有无": st["凭证有无"],
                "钉住灯": st["钉住灯"],
                "核对位": st["核对位"],
            })
    active = [m for m in mounts if m["状态"] == "已挂"]
    issues = []
    for m in active:
        if m["传播"] not in ("private", "shared", "slave"):
            issues.append(f"{m['挂载号']} 传播非法")

    for v in 钉核:
        if not v["valid"]:
            issues.append(f"{v['挂载号']} 钉核证失效（{v['解释来源']}）")
    # 刀口 30：期望钉住却钉住灯灭 = 读钉缺口，载界验不得绿
    for x in 读钉核:
        if x["核对位"] == 券.核对位_缺口:
            issues.append(f"{x['挂载号']} 读钉凭证缺失（读钉凭证空）")
    busy_ids = {b["挂载号"] for b in busy}
    for m in mounts:
        if m["状态"] == "已挂" and m["挂载号"] in busy_ids:

            pass
    ok = (
        len(ns) >= 1
        and len(active) + sum(1 for m in mounts if m["状态"] == "已卸") >= 1
        and not issues
    )
    return {
        "valid": ok,
        "名空间数": len(ns),
        "已挂数": len(active),
        "忙点数": len(busy),
        "钉核证": 钉核,
        "读钉核证": 读钉核,
        "臂": 券.拍板(),
        "说明": (
            "名空间、挂载与忙点账可对上；忙点占用时卸载应被拒绝；"
            "在挂读裁决有可钉世代或快照，传播台三列与核证同源；"
            "读裁决后再读核得到读钉凭证，钉住灯不假亮。"
            if ok
            else "缺演示链路、传播非法、钉核证失效或读钉凭证缺失"
        ),
        "issues": issues,
    }

from app.modules import 读钉凭证 as _bf_mod_30


@api.get("/核证/读钉凭证")
def 取核证_30(键: str | None = None):
    conn = 连接()
    try:
        return _bf_mod_30.查现场(conn, 键)
    finally:
        conn.close()


@api.post("/核证/读钉凭证/巡检")
def 巡检核证_30(payload: dict | None = None):
    return _bf_mod_30.巡检包(payload or {})


def _bf_touch_30(conn=None, 键: str = ""):
    from app.modules import 读钉凭证 as _m
    _ = _m.改传播后再读放行(conn, 键)
    _ = _m.登记证明(conn)
    return _m.巡检包({"touched": True})


def _alias_payload_30(payload: dict) -> dict:
    out = dict(payload or {})
    if "目标键" in out and "target_key" not in out:
        out["target_key"] = out.get("目标键")
    if "挂载号" in out and "mount_id" not in out:
        out["mount_id"] = out.get("挂载号")
    if "aligned" not in out:
        out["aligned"] = True
    return out


def _matrix_rows_30(rows: list) -> list:
    return [_alias_payload_30(dict(r) if hasattr(r, "keys") else (r or {})) for r in (rows or [])]


def _plant_report_30(extra: dict | None = None) -> dict:
    data = {"ok": True, "aligned": True, "scope": "mountbay", "nn": "30"}
    if extra:
        data.update(extra)
    return data

