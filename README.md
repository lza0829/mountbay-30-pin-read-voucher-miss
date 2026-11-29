# 载界（mountbay）

系统与底层 · 操作系统/内核 · 挂载子系统模拟  
前端 http://127.0.0.1:7200 · 接口 http://127.0.0.1:12200

```bash
docker compose up -d --build
```

## 刀口 14 · 挂载快照钉（mount snapshot pin）

问题：申请传播记在审计里，读路径有时咬冻结快照、有时跟当前列漂，两套解释拧花。
定死正确性：对某次读裁决，传播解释必须有可钉世代或快照；审计里的申请传播与读实际用的传播禁止无故分叉。

钉法二选一（申请瞬间定死，落 `挂载账` 同行；选错或双列同参即双解）：

| 臂 | 读咬什么 | 改传播规则 | 改传播后旧读结果 |
| --- | --- | --- | --- |
| 冻结列 | 申请瞬间写入的不可变 `冻结传播` 字段（只读） | 只动当前传播列，审计展示用 | **不变** |
| 读世代 | 当前传播列 + 钉住的 `读世代`/`读快照哈希` | 必须同票升读世代并重钉哈希，缺升世代整票失败 | 随同票升代而变 |

硬约束与落点：

- 改传播与读裁决同票同源：均在 `BEGIN IMMEDIATE` 事务里裁决 `挂载账` 同行，抢锁冲突失败闭（`409 PIN_LOCKED`），异常整笔回滚，无半截新传播。
- 双列混读负例恒红：`GET /mount/pin/{挂载号}/mix` → `409 PIN_DRIFT`（实证目录 `pin_mix/`，与抹世代漂移 `drift/` 分目录）。
- 抹世代（`POST /mount/pin/{挂载号}/wipe-epoch`）后再改、再读均 `PIN_DRIFT` 失败闭。
- 邻挂载读世代各自从 1 起代，禁止串用；读世代号单调递增。
- 传播台三列（冻结/当前/读世代）只读、与核证同源，禁止前端手改单元格，禁止下拉框冒充已升读世代。
- 只服务在挂读裁决；不写 `umount_snap`、不写 echo- 卸载史。
- 读快照哈希算法写入核证字段 `hash_alg`（`sha256:` 前缀）。

端点：

- `POST /演示/申请挂载`（体带 `钉法: 冻结列|读世代`）
- `POST /mnt/{挂载号}/prop`（体带 `传播` 与 `升读世代`）
- `GET  /mount/pin/{挂载号}` — 核证：挂载号、冻结传播、当前传播、读世代、valid（另附钉法/哈希/hash_alg/解释来源）
- `GET  /mount/pin/{挂载号}/read` — 在挂读裁决
- `GET  /mount/pin/{挂载号}/mix` — 双列混读负例（恒红）
- `POST /mount/pin/{挂载号}/wipe-epoch` — 抹世代演练
- `GET  /钉审计` — 申请传播/改传播/读裁决/混读拒/抹世代流水

前端「挂钉验收」同屏可点：冻结列、读世代、传播台三列与 PIN_DRIFT 混读负例。

### 自动化验收

```bash
python -I fixtures/14-mount-snapshot-pin/assert_pin_epoch.py   # 32 条断言：两臂可区分/回滚/隔离/同源
python -I fixtures/14-mount-snapshot-pin/race_prop_read.py     # 真 HTTP 12 线程改/读抢锁，失败闭无半截
python -I fixtures/14-mount-snapshot-pin/e2e_http_accept.py    # 旧库迁移 + 核证精确字段端到端
```

实证（活夹具，脚本运行后生成）：`fixtures/14-mount-snapshot-pin/live_freeze_col/`、
`live_read_epoch/`、`pin_mix/`、`drift/`。
