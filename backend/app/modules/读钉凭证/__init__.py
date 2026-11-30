"""读钉凭证（刀口 30：挂载快照钉之后的再读闸）。

快照钉主路径（tip_14 冻结列 / 读世代）原样保留；本刀只补「读钉凭证」：

- 读裁决成功须**同票**写下：挂载号、钉住的解释摘要、读世代、凭证时刻（凭证号）。
- 其后改传播再读必须先**碰到凭证**；无凭证即按「拍板」的选定臂收口，
  绝不漂读未钉解释却宣称仍钉住（错码：读钉凭证空）。
- 读钉证据**只许钉一侧**（钉侧由钉法定死：冻结侧 / 世代侧），
  钉位双开（同时钉冻结列与当前列）即破不变量，一律拒绝。
- 凭证只服务挂载快照钉之后的再读；与「转移见证」无关，
  错码「读钉凭证空」不得与转移见证空混用。

两臂（须拍板，默认同票读钉）：

1. 同票读钉臂：再读与凭证同笔；拔凭证后再读**整拒漂值**，钉住灯不得假亮。
2. 缺口漂读臂：允许再读触达，但必须钉读钉缺口并熄灭钉住宣称；
   无凭证不得维持钉住绿却吐未钉值。

真相源：挂载账同行保存「钉住的解释摘要 / 读世代 / 凭证时刻」作为期望，
读钉凭证表保存可核的外部凭证。二者同票更新；凭证行被拔即暴露缺口。
"""
from __future__ import annotations

import hashlib
import json
import os
import uuid
from datetime import datetime, timezone

# —— 错码（专用于读钉缺口，禁止与转移见证空混用）——
错码_凭证空 = "读钉凭证空"

# —— 两臂与拍板 ——
臂_同票读钉 = "同票读钉"
臂_缺口漂读 = "缺口漂读"
默认臂 = 臂_同票读钉
# 「须拍板」：本刀默认拍中同票读钉臂；可用环境变量切换以验另一臂。
臂环境键 = "载界_读钉臂"

# —— 钉侧（只许钉一侧）——
钉侧_冻结 = "冻结侧"
钉侧_世代 = "世代侧"

# —— 凭证状态 ——
状态_在钉 = "在钉"
状态_缺口 = "缺口"

# —— 缺口哨兵（挂载账 读钉时刻 列留此值标记「已钉读钉缺口」）——
哨兵_缺口 = "gap"

# —— 核对位 ——
核对位_ok = "ok"
核对位_缺口 = "缺口"
核对位_空 = "空"

启用 = True

_表 = "读钉凭证表"


def 表名() -> str:
    return _表


def _utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def 拍板() -> str:
    """当前拍中的收口臂。"""
    臂 = os.environ.get(臂环境键) or 默认臂
    return 臂 if 臂 in (臂_同票读钉, 臂_缺口漂读) else 默认臂


def 钉侧_for(钉法: str) -> str:
    """读钉证据只许钉一侧：冻结列臂钉冻结侧，读世代臂钉世代侧。"""
    return 钉侧_冻结 if 钉法 == "冻结列" else 钉侧_世代


def 摘要(解释来源: str, 裁决传播: str, 读世代: int, 钉侧: str) -> str:
    """把读裁决的解释折叠成可钉摘要；只作为核证字段「解释摘要」的取值。"""
    canon = json.dumps(
        {"解释来源": 解释来源, "裁决传播": 裁决传播, "读世代": int(读世代), "钉侧": 钉侧},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return "pin:" + hashlib.sha256(canon).hexdigest()[:16]


# ———————————————————————— 落库 ————————————————————————

def 初始化(conn) -> None:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS 读钉凭证表 ("
        "编号 INTEGER PRIMARY KEY AUTOINCREMENT, "
        "挂载号 TEXT NOT NULL DEFAULT '', "
        "解释摘要 TEXT NOT NULL DEFAULT '', "
        "读世代 TEXT NOT NULL DEFAULT '', "
        "凭证号 TEXT NOT NULL DEFAULT '', "
        "状态 TEXT NOT NULL DEFAULT '', "
        "钉侧 TEXT NOT NULL DEFAULT '', "
        "裁决传播 TEXT NOT NULL DEFAULT '', "
        "时刻 TEXT NOT NULL DEFAULT '', "
        "载荷 TEXT NOT NULL DEFAULT '{}')"
    )
    既有 = {r["name"] for r in conn.execute("PRAGMA table_info(读钉凭证表)").fetchall()}
    for 列, 声明 in (
        ("挂载号", "TEXT NOT NULL DEFAULT ''"),
        ("解释摘要", "TEXT NOT NULL DEFAULT ''"),
        ("读世代", "TEXT NOT NULL DEFAULT ''"),
        ("凭证号", "TEXT NOT NULL DEFAULT ''"),
        ("状态", "TEXT NOT NULL DEFAULT ''"),
        ("钉侧", "TEXT NOT NULL DEFAULT ''"),
        ("裁决传播", "TEXT NOT NULL DEFAULT ''"),
        ("时刻", "TEXT NOT NULL DEFAULT ''"),
        ("载荷", "TEXT NOT NULL DEFAULT '{}'"),
    ):
        if 列 not in 既有:
            conn.execute(f"ALTER TABLE 读钉凭证表 ADD COLUMN {列} {声明}")
    conn.execute(
        "CREATE INDEX IF NOT EXISTS ix_读钉凭证_挂载号 ON 读钉凭证表(挂载号)"
    )


def 取凭证(conn, 挂载号: str) -> dict | None:
    """取某挂载当前唯一读钉凭证；无则 None。邻挂载凭证互不串用。"""
    if conn is None:
        return None
    try:
        r = conn.execute(
            "SELECT * FROM 读钉凭证表 WHERE 挂载号=? ORDER BY 编号 DESC LIMIT 1",
            (挂载号,),
        ).fetchone()
    except Exception:
        return None
    if not r:
        return None
    d = dict(r)
    try:
        d["读世代"] = int(d.get("读世代") or 0)
    except (TypeError, ValueError):
        d["读世代"] = 0
    return d


def _校验单侧(conn, 挂载号: str, 钉侧: str) -> None:
    """钉位双开即破不变量：请求钉侧与挂载账定死的钉法必须一致。"""
    r = conn.execute("SELECT 钉法 FROM 挂载账 WHERE 挂载号=?", (挂载号,)).fetchone()
    if not r:
        raise 凭证异常(错码_凭证空, "挂载不存在，无法立读钉凭证")
    应钉 = 钉侧_for(r["钉法"])
    if 钉侧 != 应钉:
        raise 凭证异常(错码_凭证空, f"钉位双开：{r['钉法']} 只许钉 {应钉}，请求 {钉侧}")


class 凭证异常(Exception):
    def __init__(self, 码: str, 因: str):
        super().__init__(f"{码}: {因}")
        self.码 = 码
        self.因 = 因


def 铸造凭证(
    conn,
    挂载号: str,
    解释摘要: str,
    读世代: int,
    钉侧: str,
    裁决传播: str,
    状态: str = 状态_在钉,
    时刻: str | None = None,
) -> dict:
    """同票铸造/刷新某挂载的唯一读钉凭证。钉位只许一侧。"""
    _校验单侧(conn, 挂载号, 钉侧)
    时刻 = 时刻 or _utc()
    凭证号 = "rv-" + uuid.uuid4().hex[:12]
    载荷 = json.dumps(
        {"挂载号": 挂载号, "解释摘要": 解释摘要, "读世代": int(读世代),
         "钉侧": 钉侧, "裁决传播": 裁决传播, "状态": 状态},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    conn.execute("DELETE FROM 读钉凭证表 WHERE 挂载号=?", (挂载号,))
    conn.execute(
        "INSERT INTO 读钉凭证表(挂载号,解释摘要,读世代,凭证号,状态,钉侧,裁决传播,时刻,载荷)"
        " VALUES (?,?,?,?,?,?,?,?,?)",
        (挂载号, 解释摘要, str(int(读世代)), 凭证号, 状态, 钉侧, 裁决传播, 时刻, 载荷),
    )
    return 取凭证(conn, 挂载号) or {}


def 拔凭证(conn, 挂载号: str) -> int:
    """拔掉某挂载的读钉凭证（负例演练）；返回删除行数。"""
    cur = conn.execute("DELETE FROM 读钉凭证表 WHERE 挂载号=?", (挂载号,))
    return cur.rowcount or 0


def 记挂牌(
    conn, 挂载号: str, 解释摘要: str, 读世代: int, 时刻: str, 凭证号: str
) -> None:
    """把钉住的解释摘要/读世代/凭证时刻同票写回挂载账同行（期望侧）。"""
    conn.execute(
        "UPDATE 挂载账 SET 读钉摘要=?, 读钉世代=?, 读钉时刻=?, 读钉凭证号=? WHERE 挂载号=?",
        (解释摘要, int(读世代), 时刻, 凭证号, 挂载号),
    )


def 凭证态(conn, 挂载号: str, 当前摘要: str | None = None) -> dict:
    """核对读钉凭证：态 ∈ {在钉, 缺口, 空}。

    - 空：从未读过、也无凭证；
    - 缺口：期望钉住（挂载账留摘要）但凭证缺失/失配，或凭证被标缺口；
    - 在钉：凭证存在、状态在钉、且与期望摘要（及给定当前摘要）一致。
    """
    r = 取凭证(conn, 挂载号)
    期望 = ""
    哨兵 = ""
    try:
        m = conn.execute(
            "SELECT 读钉摘要, 读钉时刻 FROM 挂载账 WHERE 挂载号=?", (挂载号,)
        ).fetchone()
        if m:
            期望 = (m["读钉摘要"] or "")
            哨兵 = (m["读钉时刻"] or "")
    except Exception:
        期望 = ""
        哨兵 = ""

    # 已钉读钉缺口（缺口漂读臂触达后留下的哨兵）恒为缺口，直到显式补钉。
    if 哨兵 == 哨兵_缺口 and not r:
        态 = 核对位_缺口
    elif not 期望 and not r:
        态 = 核对位_空
    elif not r:
        态 = 核对位_缺口
    elif r.get("状态") != 状态_在钉:
        态 = 核对位_缺口
    elif 期望 and r.get("解释摘要") != 期望:
        态 = 核对位_缺口
    elif 当前摘要 is not None and r.get("解释摘要") != 当前摘要:
        态 = 核对位_缺口
    else:
        态 = 核对位_ok

    return {
        "态": 态,
        "核对位": 态,
        "凭证有无": 态 == 核对位_ok,
        "钉住灯": 态 == 核对位_ok,
        "凭证": r,
        "期望摘要": 期望,
    }


def 钉住灯(conn, 挂载号: str, 当前摘要: str | None = None) -> bool:
    return 凭证态(conn, 挂载号, 当前摘要)["钉住灯"]


# ———————————————————————— 闸口（兼容既有调动） ————————————————————————

def 改传播后再读放行(conn, 键: str = "") -> bool:
    """改传播后再读的凭证闸口。

    conn 为空或键为空时是其它路由的无害探针（保持旧签名）。真实闸口在
    读裁决里对具体挂载逐笔核券；此函数只回「同票臂是否放行」。
    """
    if conn is None or not 键:
        return True
    try:
        态 = 凭证态(conn, 键)["态"]
    except Exception:
        return True
    if 态 == 核对位_缺口 and 拍板() == 臂_同票读钉:
        return False
    return True


def 登记证明(conn, **kwargs) -> str:
    """兼容占位：显式登记走 铸造凭证。无 conn 时返回空串。"""
    return ""


# ———————————————————————— 核证口 ————————————————————————

def 查现场(conn, 键: str | None = None) -> dict:
    """读钉凭证核证口：逐挂载回挂载号/解释摘要/读世代/凭证有无/钉住灯/核对位。"""
    证明: list[dict] = []
    核对: list[dict] = []
    if conn is not None:
        try:
            rows = [dict(r) for r in conn.execute(
                "SELECT * FROM 读钉凭证表 ORDER BY 编号 DESC LIMIT 200"
            )]
        except Exception:
            rows = []
        if 键:
            rows = [r for r in rows if 键 in str(r.values())]
        证明 = rows
        try:
            mounts = [dict(r) for r in conn.execute(
                "SELECT 挂载号,钉法,读钉摘要,读钉世代,读钉时刻 FROM 挂载账 ORDER BY 申请时 DESC"
            )]
        except Exception:
            mounts = []
        for m in mounts:
            st = 凭证态(conn, m["挂载号"])
            v = st["凭证"] or {}
            核对.append({
                "挂载号": m["挂载号"],
                "钉法": m.get("钉法", ""),
                "解释摘要": v.get("解释摘要") or st["期望摘要"] or "",
                "读世代": v.get("读世代", m.get("读钉世代", 0)),
                "凭证有无": st["凭证有无"],
                "钉住灯": st["钉住灯"],
                "核对位": st["核对位"],
                "凭证时刻": v.get("时刻", ""),
            })
    return {
        "臂": 拍板(),
        "错码": 错码_凭证空,
        "证明": 证明,
        "核对": 核对,
        "凭证表": _表,
        "闸口": "改传播后再读先碰凭证",
        "接写": True,
        "nn": "30",
        "kind": "pin-read",
        "valid": all((x["钉住灯"] or x["核对位"] == 核对位_空) for x in 核对),
    }


def 巡检包(payload: dict | None = None) -> dict:
    base = {
        "kind": "pin-read",
        "nn": "30",
        "臂": 拍板(),
        "错码": 错码_凭证空,
        "linked": True,
        "enforce": 拍板() == 臂_同票读钉,
        "table": _表,
    }
    if payload:
        base.update(payload)
    return base


def 现场摘要() -> dict:
    return {
        "nn": "30",
        "mod": "读钉凭证",
        "table": _表,
        "臂": 拍板(),
        "两臂": [臂_同票读钉, 臂_缺口漂读],
        "错码": 错码_凭证空,
    }
