# -*- coding: utf-8 -*-
fixtures/14-mount-snapshot-pin/ 夹具说明（活夹具，脚本跑库生成实证，不预置结果）：

- live_freeze_col/   冻结列臂实证：申请时冻结传播列，改当前列不污染已钉读结果
- live_read_epoch/   读世代臂实证：改传播同票升读世代重钉哈希，缺升世代整票失败
- pin_mix/           双列混读负例（PIN_DRIFT，与漂移负例分目录）：双列同参即恒红
- drift/             抹世代后再改/再读的 PIN_DRIFT 漂移负例
- assert_pin_epoch.py  全量断言（两臂可区分、回滚、邻挂载隔离、审计同源、hash_alg）
- race_prop_read.py    改传播与读并发抢锁，失败闭且无半截传播
