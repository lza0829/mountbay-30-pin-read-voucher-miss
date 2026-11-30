
"""刀口 14：挂载快照钉（mount snapshot pin）。

两种读传播钉法，互斥且只服务在挂读裁决：

1. 冻结列臂（钉法='冻结列'）：申请瞬间把传播写入不可变「冻结传播」字段，
   读裁决只咬冻结列；当前传播列仅审计展示，改当前列不得改变已钉读结果。
2. 读世代臂（钉法='读世代'）：读咬当前传播列，但每次改传播必须同票升读世代
   并重钉读快照哈希；缺升世代或世代已抹则改传播整票失败闭，读侧看不见半截新传播。

任何读逻辑同时参考冻结列与当前列即双解，统一拒绝（PIN_DRIFT，见 pin_mix/ 负例）。
本刀口禁止写入 umount_snap 或 echo- 卸载史。
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone

HASH_ALG = "sha256"
钉法集 = ("冻结列", "读世代")
臂_冻结 = "冻结列"
臂_世代 = "读世代"

码_漂移 = "PIN_DRIFT"
码_锁闭 = "PIN_LOCKED"


class 钉异常(Exception):
    def __init__(self, 码: str, 因: str):
        super().__init__(f"{码}: {因}")
        self.码 = 码
        self.因 = 因


def _utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _canon(payload: dict) -> bytes:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sha(payload: dict) -> str:
    return f"{HASH_ALG}:{hashlib.sha256(_canon(payload)).hexdigest()}"


def 冻结快照哈希(挂载号: str, 目标路径: str, 冻结传播: str) -> str:
    return _sha(
        {
            "挂载号": 挂载号,
            "目标路径": 目标路径,
            "钉法": 臂_冻结,
            "冻结传播": 冻结传播,
        }
    )


def 世代快照哈希(挂载号: str, 目标路径: str, 当前传播: str, 读世代: int) -> str:
    return _sha(
        {
            "挂载号": 挂载号,
            "目标路径": 目标路径,
            "钉法": 臂_世代,
            "当前传播": 当前传播,
            "读世代": 读世代,
        }
    )


def 申请钉字段(挂载号: str, 目标路径: str, 传播: str, 钉法: str) -> dict:
    """申请瞬间定死钉法与首代钉字段。冻结值此写入后只读。"""
    if 钉法 not in 钉法集:
        raise 钉异常(码_漂移, f"钉法须为 {钉法集} 之一")
    if 钉法 == 臂_冻结:
        return {
            "钉法": 臂_冻结,
            "冻结传播": 传播,
            "读世代": 0,
            "读快照哈希": 冻结快照哈希(挂载号, 目标路径, 传播),
            "hash_alg": HASH_ALG,
        }
    return {
        "钉法": 臂_世代,
        "冻结传播": "",
        "读世代": 1,
        "读快照哈希": 世代快照哈希(挂载号, 目标路径, 传播, 1),
        "hash_alg": HASH_ALG,
    }


def 记审计(c: sqlite3.Connection, 挂载号: str, 事件: str, 行: sqlite3.Row | dict | None,
           解释来源: str, 结果: str, 申请传播: str = "") -> None:
    d = dict(行) if 行 is not None else {}
    c.execute(
        """INSERT INTO 钉审计(流水号,挂载号,事件,申请传播,冻结传播,当前传播,读世代,解释来源,结果,时)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (
            "pin-" + uuid.uuid4().hex[:12],
            挂载号,
            事件,
            申请传播,
            d.get("冻结传播", ""),
            d.get("传播", ""),
            d.get("读世代", 0),
            解释来源,
            结果,
            _utc(),
        ),
    )


def 记失败审计(挂载号: str, 事件: str, e: "钉异常", 申请传播: str = "") -> None:
    """失败票的审计用独立连接落账：原事务已整笔回滚，失败本身仍须可追溯。

    审计写入失败不得掩盖原裁决错误。
    """
    from app.db import 连接  

    try:
        with 连接() as c:
            r = c.execute("SELECT * FROM 挂载账 WHERE 挂载号=?", (挂载号,)).fetchone()
            d = dict(r) if r else {}
            c.execute(
                """INSERT INTO 钉审计(流水号,挂载号,事件,申请传播,冻结传播,当前传播,读世代,解释来源,结果,时)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (
                    "pin-" + uuid.uuid4().hex[:12],
                    挂载号,
                    事件,
                    申请传播,
                    d.get("冻结传播", ""),
                    d.get("传播", ""),
                    d.get("读世代", 0),
                    d.get("钉法", ""),
                    f"拒绝:{e.码}:{e.因}",
                    _utc(),
                ),
            )
            c.commit()
    except Exception:
        pass


def _取在挂行(c: sqlite3.Connection, 挂载号: str) -> sqlite3.Row:
    
    r = c.execute("SELECT * FROM 挂载账 WHERE 挂载号=?", (挂载号,)).fetchone()
    if not r:
        raise 钉异常(码_漂移, "挂载不存在")
    if r["状态"] != "已挂":
        raise 钉异常(码_漂移, "仅在挂条目参与读裁决与改传播")
    return r


def 改传播事务(c: sqlite3.Connection, 挂载号: str, 新传播: str, 升读世代: bool) -> sqlite3.Row:
    """同票改传播：写当前列与（世代臂的）升世代/重钉哈希在同一笔事务。

    任一步失败抛 钉异常，连接上下文整笔回滚，不留半截传播。
    """
    from app.modules import 读钉凭证 as 券

    c.execute("BEGIN IMMEDIATE")
    r = _取在挂行(c, 挂载号)
    if 新传播 not in ("private", "shared", "slave"):
        raise 钉异常(码_漂移, "传播须为 private|shared|slave")

    # 刀口 30：改传播再读必须先「碰到凭证」。已立读钉凭证的挂载，
    # 若凭证被拔（抛「读钉凭证空」）则按拍板臂收口。改传播不得带着缺口改。
    凭证前 = 券.取凭证(c, 挂载号)
    期望前 = r["读钉摘要"] if "读钉摘要" in r.keys() else ""
    if 期望前 and not 凭证前:
        raise 钉异常(券.错码_凭证空, "读钉凭证缺失，改传播前必须先核到凭证")

    if r["钉法"] == 臂_世代:
        if not 升读世代:

            raise 钉异常(码_漂移, "读世代臂改传播必须同票升读世代，整票失败")
        if r["读世代"] <= 0:
            raise 钉异常(码_漂移, "读世代已抹，改传播整票失败闭")
        新世代 = r["读世代"] + 1
        新哈希 = 世代快照哈希(挂载号, r["目标路径"], 新传播, 新世代)
        c.execute(
            "UPDATE 挂载账 SET 传播=?, 读世代=?, 读快照哈希=? WHERE 挂载号=?",
            (新传播, 新世代, 新哈希, 挂载号),
        )
        解释 = f"当前传播列@读世代{新世代}"
    else:

        c.execute("UPDATE 挂载账 SET 传播=? WHERE 挂载号=?", (新传播, 挂载号))
        解释 = "冻结传播列(当前列仅审计展示)"

    # 刀口 30：改传播再读必须先「碰到凭证」——已立凭证的挂载，凭证被拔（期望仍钉住）
    # 则改传播整票失败闭，不得带缺口改。已立且完好的凭证随改传播同票推进，
    # 保证「改传播再读」核得到与新解释同笔的凭证；否则保持缺口。
    新读世代 = 新世代 if r["钉法"] == 臂_世代 else r["读世代"]
    钉侧 = 券.钉侧_for(r["钉法"])
    if 凭证前:
        if r["钉法"] == 臂_世代:
            # 读世代臂：读解释随改传播变（当前传播列@新世代），凭证同票推进。
            新摘要 = 券.摘要(解释, 新传播, 新读世代, 钉侧)
            时刻 = _utc()
            券铸 = 券.铸造凭证(c, 挂载号, 新摘要, 新读世代, 钉侧, 新传播, 时刻=时刻)
            券.记挂牌(c, 挂载号, 新摘要, 新读世代, 时刻, 券铸.get("凭证号", ""))
        else:
            # 冻结列臂：读咬不可变冻结列，改当前列不改变读解释与已钉值，
            # 故凭证保持原钉（绝不拿改传播的解释去重钉冻结侧读数）。
            pass

    # 半截凭证演练：凭证已随改传播同票刷新，此处注入失败必须把凭证与
    # 期望侧（读钉摘要/世代/时刻）以及传播/世代整笔卷回，不留半截凭证。
    if os.environ.get("钉_注入_回滚") == 挂载号:
        raise 钉异常(码_漂移, "注入失败：半截改传播整笔回滚")

    落 = c.execute("SELECT * FROM 挂载账 WHERE 挂载号=?", (挂载号,)).fetchone()
    记审计(c, 挂载号, "改传播", 落, 解释, "OK", 申请传播=新传播)
    return 落


def 读裁决(c: sqlite3.Connection, 挂载号: str) -> dict:
    """在挂读裁决。冻结列臂只咬冻结列；世代臂只咬当前列+钉世代。

    两臂都不会同时参考两列；混读请求走 混读拒() 恒红。

    刀口 30：裁决成功须同票写下读钉凭证（挂载号/解释摘要/读世代/凭证时刻）。
    其后改传播再读必须先碰到凭证：
    - 期望仍钉住但凭证被拔 → 按拍板臂收口：
        * 同票读钉臂：整拒漂值抛「读钉凭证空」，钉住灯不假亮；
        * 缺口漂读臂：允许触达，但钉读钉缺口、熄灭钉住宣称，绝不吐未钉值冒充钉住。
    """
    _ = _bf_gate_30(None, "")
    from app.modules import 读钉凭证 as 券

    c.execute("BEGIN IMMEDIATE")
    r = _取在挂行(c, 挂载号)
    if r["钉法"] == 臂_冻结:
        if not r["冻结传播"]:
            raise 钉异常(码_漂移, "冻结传播缺失，无世代/快照可钉")
        裁决传播 = r["冻结传播"]
        解释 = "冻结传播列"
    else:
        if r["读世代"] <= 0 or not r["读快照哈希"]:
            raise 钉异常(码_漂移, "读世代已抹且无钉快照，读失败闭")
        期望 = 世代快照哈希(挂载号, r["目标路径"], r["传播"], r["读世代"])
        if 期望 != r["读快照哈希"]:
            raise 钉异常(码_漂移, "读快照哈希失配，拒绝半截新传播")
        裁决传播 = r["传播"]
        解释 = f"当前传播列@读世代{r['读世代']}"

    钉侧 = 券.钉侧_for(r["钉法"])
    新摘要 = 券.摘要(解释, 裁决传播, r["读世代"], 钉侧)
    期望前 = r["读钉摘要"] if "读钉摘要" in r.keys() else ""
    凭证前 = 券.取凭证(c, 挂载号)

    # 期望仍钉住却凭证缺失 = 读钉缺口。缺口不因「漂读能触达」而自愈：
    # 同票读钉臂整拒漂值；缺口漂读臂触达但钉读钉缺口、熄灭钉住灯，
    # 必须显式补钉（新读裁决复核成功）才转回在钉，绝不吐未钉值冒充钉住。
    if 期望前 and not 凭证前:
        if 券.拍板() == 券.臂_同票读钉:
            raise 钉异常(券.错码_凭证空, "读钉凭证空：钉住值不可复核，整拒漂读")
        # 缺口漂读臂：只追加缺口痕迹、熄灭钉住宣称；保留读世代供后续复核对拍。
        缺口时刻 = 券.哨兵_缺口
        c.execute(
            "UPDATE 挂载账 SET 读钉时刻=?, 读钉凭证号='' WHERE 挂载号=?",
            (缺口时刻, 挂载号),
        )
        记审计(c, 挂载号, "读裁决", r, f"{解释}(缺口)", "读钉缺口:读钉凭证空", 申请传播="")
        return {
            "挂载号": 挂载号,
            "钉法": r["钉法"],
            "裁决传播": 裁决传播,
            "解释来源": 解释,
            "读世代": r["读世代"],
            "hash_alg": r["hash_alg"],
            "解释摘要": 新摘要,
            "凭证有无": False,
            "钉住灯": False,
            "核对位": 券.核对位_缺口,
            "缺口": True,
        }

    # 同票铸造/刷新读钉凭证，并把期望侧写回挂载账同行
    时刻 = _utc()
    券铸 = 券.铸造凭证(c, 挂载号, 新摘要, r["读世代"], 钉侧, 裁决传播, 时刻=时刻)
    券.记挂牌(c, 挂载号, 新摘要, r["读世代"], 时刻, 券铸.get("凭证号", ""))

    记审计(c, 挂载号, "读裁决", r, 解释, "OK")
    return {
        "挂载号": 挂载号,
        "钉法": r["钉法"],
        "裁决传播": 裁决传播,
        "解释来源": 解释,
        "读世代": r["读世代"],
        "hash_alg": r["hash_alg"],
        "解释摘要": 新摘要,
        "凭证有无": True,
        "钉住灯": True,
        "核对位": 券.核对位_ok,
        "缺口": False,
    }


def 混读拒(c: sqlite3.Connection, 挂载号: str) -> None:
    """双列混读负例：任何同时参考冻结列与当前列的读，一律 PIN_DRIFT，不落读结果。

    只做在挂性裁决与锁占位；审计由路由层失败通道独立留痕（本路径恒红）。
    """
    c.execute("BEGIN IMMEDIATE")
    _取在挂行(c, 挂载号)


def 抹世代(c: sqlite3.Connection, 挂载号: str) -> sqlite3.Row:
    """演练用：抹掉读世代臂的世代与快照哈希，之后改传播与读均须失败闭。"""
    c.execute("BEGIN IMMEDIATE")
    r = _取在挂行(c, 挂载号)
    if r["钉法"] != 臂_世代:
        raise 钉异常(码_漂移, "仅读世代臂可抹世代；冻结列臂无世代可抹")
    c.execute(
        "UPDATE 挂载账 SET 读世代=0, 读快照哈希='' WHERE 挂载号=?",
        (挂载号,),
    )
    落 = c.execute("SELECT * FROM 挂载账 WHERE 挂载号=?", (挂载号,)).fetchone()
    记审计(c, 挂载号, "抹世代", 落, "读世代已抹", f"拒绝预备:{码_漂移}")
    return 落


def 核证(r: sqlite3.Row | dict, conn: sqlite3.Connection | None = None) -> dict:
    """GET /mount/pin/{挂载号} 的真相：核证字段与传播台、挂载账同源同行。

    刀口 30 追加读钉凭证字段：挂载号、解释摘要、读世代、凭证有无、钉住灯、核对位。
    conn 可选；无 conn 时照挂载账期望侧判定，不探凭证表。
    """
    from app.modules import 读钉凭证 as 券

    d = dict(r)
    挂载号 = d["挂载号"]
    目标 = d["目标路径"]
    if d["钉法"] == 臂_冻结:
        期望哈希 = 冻结快照哈希(挂载号, 目标, d["冻结传播"])
        解释 = "冻结传播列"
        valid = (
            d["状态"] == "已挂"
            and bool(d["冻结传播"])
            and d["读快照哈希"] == 期望哈希
            and d["hash_alg"] == HASH_ALG
        )
        裁决传播 = d["冻结传播"]
    else:
        期望哈希 = 世代快照哈希(挂载号, 目标, d["传播"], d["读世代"])
        解释 = f"当前传播列@读世代{d['读世代']}"
        valid = (
            d["状态"] == "已挂"
            and d["读世代"] >= 1
            and bool(d["读快照哈希"])
            and d["读快照哈希"] == 期望哈希
            and d["hash_alg"] == HASH_ALG
        )
        裁决传播 = d["传播"]

    钉侧 = 券.钉侧_for(d["钉法"])
    解释摘要 = 券.摘要(解释, 裁决传播, d["读世代"], 钉侧)
    期望摘要 = d.get("读钉摘要", "")
    读钉时刻 = d.get("读钉时刻") or ""
    凭证时刻 = "" if 读钉时刻 == 券.哨兵_缺口 else 读钉时刻

    # 凭证态：有 conn 时探凭证表；无 conn 时按期望侧自洽判定。
    if conn is not None:
        st = 券.凭证态(conn, 挂载号, 解释摘要)
        核对位 = st["核对位"]
        凭证有无 = st["凭证有无"]
        钉住灯 = st["钉住灯"]
    else:
        if not 期望摘要:
            核对位, 凭证有无, 钉住灯 = 券.核对位_空, False, False
        elif 期望摘要 == 解释摘要:
            核对位, 凭证有无, 钉住灯 = 券.核对位_ok, True, True
        else:
            核对位, 凭证有无, 钉住灯 = 券.核对位_缺口, False, False

    return {
        "挂载号": 挂载号,
        "钉法": d["钉法"],
        "冻结传播": d["冻结传播"],
        "当前传播": d["传播"],
        "读世代": d["读世代"],
        "读快照哈希": d["读快照哈希"],
        "hash_alg": d["hash_alg"],
        "解释来源": 解释,
        "valid": bool(valid),
        # —— 刀口 30 读钉凭证核证字段 ——
        "解释摘要": 解释摘要,
        "凭证有无": bool(凭证有无),
        "钉住灯": bool(钉住灯),
        "核对位": 核对位,
        "凭证时刻": 凭证时刻,
    }


def _bf_gate_30(conn=None, 键: str = ""):
    from app.modules import 读钉凭证 as _proof
    ok = _proof.改传播后再读放行(conn, 键)
    _ = _proof.登记证明(conn)
    return ok


def _bf_report_30(extra: dict | None = None) -> dict:
    from app.modules import 读钉凭证 as _proof
    data = _proof.巡检包({"scope": "mountbay", "nn": "30"})
    if extra:
        data.update(extra)
    return data

