
"""tip_14 挂载快照钉路由：改传播/读裁决/核证/抹世代/混读负例/审计流水。

真相源唯一：挂载账同行。传播台三列、核证、载界验都从该行 SELECT，无第二套解释。
"""
from __future__ import annotations

import sqlite3

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.db import 连接
from app.modules.tip_14_mount_snapshot_pin import (
    钉异常,
    码_锁闭,
    改传播事务,
    核证,
    读裁决,
    记失败审计,
    混读拒,
    抹世代,
)

api = APIRouter()


class 钉传播入(BaseModel):
    传播: str = Field(description="private|shared|slave")
    升读世代: bool = Field(default=False, description="读世代臂必须 true，同票升世代并重钉哈希")


def _拒(e: 钉异常) -> HTTPException:
    return HTTPException(409, detail={"码": e.码, "因": e.因})


def _锁拒() -> HTTPException:
    return HTTPException(409, detail={"码": 码_锁闭, "因": "改传播与读裁决抢锁冲突，失败闭"})


@api.post("/mnt/{mount_id}/prop")
def 设传播(mount_id: str, body: 钉传播入):
    try:
        with 连接() as c:
            落 = 改传播事务(c, mount_id, body.传播, body.升读世代)
            c.commit()
            return 核证(落, c)
    except 钉异常 as e:
        记失败审计(mount_id, "改传播拒", e, 申请传播=body.传播)
        raise _拒(e)
    except sqlite3.OperationalError as e:
        if "locked" in str(e).lower():
            记失败审计(mount_id, "改传播锁闭", 钉异常(码_锁闭, str(e)), 申请传播=body.传播)
            raise _锁拒()
        raise


@api.get("/mount/pin/{mount_id}")
def 钉核证(mount_id: str):
    """核证：回挂载号、冻结传播、当前传播、读世代、valid（另附钉法/哈希/解释来源/hash_alg）。"""
    with 连接() as c:
        r = c.execute("SELECT * FROM 挂载账 WHERE 挂载号=?", (mount_id,)).fetchone()
        if not r:
            raise HTTPException(404, detail={"码": "PIN_DRIFT", "因": "挂载不存在"})
        return 核证(r, c)


@api.get("/mount/pin/{mount_id}/read")
def 钉读(mount_id: str):
    """在挂读裁决：冻结臂只咬冻结列，世代臂只咬当前列+钉世代，永不双列混读。"""
    try:
        with 连接() as c:
            裁 = 读裁决(c, mount_id)
            c.commit()
            return 裁
    except 钉异常 as e:
        记失败审计(mount_id, "读裁决拒", e)
        raise _拒(e)
    except sqlite3.OperationalError as e:
        if "locked" in str(e).lower():
            记失败审计(mount_id, "读裁决锁闭", 钉异常(码_锁闭, str(e)))
            raise _锁拒()
        raise


@api.get("/mount/pin/{mount_id}/mix")
def 钉混读负例(mount_id: str):
    """双列混读负例（pin_mix/）：同时参考冻结列与当前列 → 双解，恒红 PIN_DRIFT。"""
    try:
        with 连接() as c:
            混读拒(c, mount_id)
            c.commit()
    except 钉异常 as e:
        记失败审计(mount_id, "双列混读拒", e)
        raise _拒(e)
    except sqlite3.OperationalError as e:
        if "locked" in str(e).lower():
            raise _锁拒()
        raise
    
    e = 钉异常("PIN_DRIFT", "双列混读：冻结列与当前列双解，拒绝出读结果")
    记失败审计(mount_id, "双列混读拒", e)
    raise _拒(e)


@api.post("/mount/pin/{mount_id}/wipe-epoch")
def 钉抹世代(mount_id: str):
    """演练：抹世代后再改传播必须整票失败，读侧失败闭。"""
    try:
        with 连接() as c:
            落 = 抹世代(c, mount_id)
            c.commit()
            return 核证(落, c)
    except 钉异常 as e:
        记失败审计(mount_id, "抹世代拒", e)
        raise _拒(e)
    except sqlite3.OperationalError as e:
        if "locked" in str(e).lower():
            raise _锁拒()
        raise


@api.post("/mount/pin/{mount_id}/pull-voucher")
def 钉拔凭证(mount_id: str):
    """负例演练：拔掉读钉凭证后再改传播/再读，须按拍板臂收口。"""
    from app.modules import 读钉凭证 as 券

    with 连接() as c:
        r = c.execute("SELECT * FROM 挂载账 WHERE 挂载号=?", (mount_id,)).fetchone()
        if not r:
            raise HTTPException(404, detail={"码": "PIN_DRIFT", "因": "挂载不存在"})
        删 = 券.拔凭证(c, mount_id)
        c.commit()
        核 = 核证(r, c)
        核["拔除行数"] = 删
        核["臂"] = 券.拍板()
        return 核


@api.get("/钉审计")
def 钉审计流水():
    with 连接() as c:
        rows = c.execute("SELECT * FROM 钉审计 ORDER BY 时 ASC, 流水号 ASC").fetchall()
    return [dict(r) for r in rows]
