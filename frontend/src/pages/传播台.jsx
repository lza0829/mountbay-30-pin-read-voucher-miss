import React, { useEffect, useState } from "react";
import { get, post } from "../api.js";

const 传播项 = ["private", "shared", "slave"];

function 解错(e) {
  try {
    const d = JSON.parse(String(e.message || e));
    if (d && d.detail) return `${d.detail.码 || ""} ${d.detail.因 || ""}`.trim();
    return String(e.message || e);
  } catch {
    return String(e.message || e);
  }
}

export default function 传播台() {
  const [rows, setRows] = useState([]);
  const [ns, setNs] = useState([]);
  const [err, setErr] = useState("");
  const [讯, set讯] = useState("");
  const [裁决, set裁决] = useState({});
  const [审计, set审计] = useState([]);
  const [凭证, set凭证] = useState(null);

  const load = async () => {
    setNs(await get("/名空间册"));
    setRows(await get("/挂载账"));
    set审计(await get("/钉审计"));
    set凭证(await get("/核证/读钉凭证"));
  };
  useEffect(() => { load().catch((e) => setErr(解错(e))); }, []);

  const 刷 = async (fn, 成功语) => {
    setErr("");
    try {
      const r = await fn();
      if (成功语) set讯(成功语(r));
      await load();
    } catch (e) {
      set讯("");
      setErr(解错(e));
    }
  };

  async function 申请(钉法) {
    await 刷(async () => {
      let list = ns;
      if (!list.length) {
        const n = await post("/演示/入册", { 别名: "钉验收名空间" });
        list = [n];
      }
      return post("/演示/申请挂载", {
        名空间键: list[0].名空间键,
        源路径: "/var/demo",
        目标路径: `/mnt/${钉法}-${Date.now().toString(36)}`,
        传播: "private",
        钉法,
      });
    }, (r) => `申请成功 ${r.挂载号} · 钉法=${r.钉法}`);
  }

  function 改(r, p) {
    const 升 = r.钉法 === "读世代";
    return 刷(
      () => post(`/mnt/${r.挂载号}/prop`, { 传播: p, 升读世代: 升 }),
      (x) => `改传播同票落账 ${x.挂载号} → 当前=${x.当前传播} 读世代=${x.读世代} valid=${x.valid}`,
    );
  }

  const 在挂 = rows.filter((r) => r.状态 === "已挂");

  return (
    <div>
      <div className="牌">
        <h2>在挂钉验收 · 传播台</h2>
        <p>
          钉法二选一、申请瞬间定死：<b>冻结列臂</b>只咬不可变冻结传播，改当前列不污染旧读；
          <b>读世代臂</b>咬当前列，改传播必须同票升读世代重钉哈希。三列与核证同源，禁止手改。
        </p>
        <div className="行">
          <button className="主钮" onClick={() => 申请("冻结列")}>申请挂载 · 冻结列臂</button>
          <button className="主钮" onClick={() => 申请("读世代")}>申请挂载 · 读世代臂</button>
          <button onClick={() => load().catch((e) => setErr(解错(e)))}>刷新台账</button>
        </div>
        {err && <p className="bad">✗ {err}</p>}
        {讯 && <p className="ok">✓ {讯}</p>}
      </div>

      <div className="牌">
        <h2>传播台三列（冻结 / 当前 / 读世代，只读同源）</h2>
        <p className="静">
          读钉凭证态与读接口同源：裁决后再改传播，凭证须同票推进，钉住灯不得假亮。
          拍板臂 {凭证?.臂 || "—"} · 错码「{凭证?.错码 || "读钉凭证空"}」。
        </p>
        <table className="表">
          <thead>
            <tr>
              <th>挂载号</th><th>钉法</th><th>冻结传播</th><th>当前传播</th>
              <th>读世代</th><th>凭证态</th><th>钉住灯</th><th>hash_alg</th>
              <th>同票动作（禁手改单元格）</th>
            </tr>
          </thead>
          <tbody>
            {在挂.map((r) => {
              const v = (凭证?.核对 || []).find((x) => x.挂载号 === r.挂载号) || {};
              return (
              <tr key={r.挂载号}>
                <td className="path">{r.挂载号}</td>
                <td>{r.钉法}</td>
                <td className="path">{r.冻结传播 || "—"}</td>
                <td className="path">{r.传播}</td>
                <td className="path">{r.读世代}</td>
                <td className={v.核对位 === "缺口" ? "bad" : "静"}>{v.核对位 || "—"}</td>
                <td className={v.钉住灯 ? "ok" : "bad"}>{String(!!v.钉住灯)}</td>
                <td className="path">{r.hash_alg}</td>
                <td>
                  <div className="行">
                    {传播项.map((p) => (
                      <button key={p} onClick={() => 改(r, p)}>
                        {p}{r.钉法 === "读世代" ? "+升代" : ""}
                      </button>
                    ))}
                    <button onClick={() => 刷(
                      () => get(`/mount/pin/${r.挂载号}/read`),
                      (x) => {
                        set裁决((m) => ({ ...m, [r.挂载号]: x }));
                        return `读裁决 ${r.挂载号}：${x.裁决传播}（${x.解释来源}）`;
                      },
                    )}>读裁决</button>
                    <button onClick={() => 刷(
                      () => get(`/mount/pin/${r.挂载号}`),
                      (x) => `核证 ${x.挂载号} valid=${x.valid} · ${x.解释来源}`,
                    )}>核证</button>
                    <button onClick={() => 刷(
                      () => get(`/mount/pin/${r.挂载号}/mix`),
                    )}>混读负例(应红)</button>
                    {r.钉法 === "读世代" && (
                      <button onClick={() => 刷(
                        () => post(`/mount/pin/${r.挂载号}/wipe-epoch`),
                        (x) => `抹世代 ${x.挂载号} → 读世代=${x.读世代} valid=${x.valid}`,
                      )}>抹世代</button>
                    )}
                  </div>
                  {裁决[r.挂载号] && (
                    <p className="静">
                      上次读裁决：<b>{裁决[r.挂载号].裁决传播}</b>
                      （{裁决[r.挂载号].解释来源}）
                    </p>
                  )}
                </td>
              </tr>
              );
            })}
            {!在挂.length && <tr><td colSpan={9} className="静">无在挂条目，先申请一条挂载。</td></tr>}
          </tbody>
        </table>
      </div>

      <div className="牌">
        <h2>钉审计流水（申请传播与读实际传播不得无故分叉）</h2>
        <table className="表">
          <thead>
            <tr><th>时</th><th>挂载号</th><th>事件</th><th>冻结</th><th>当前</th><th>读世代</th><th>解释来源</th><th>结果</th></tr>
          </thead>
          <tbody>
            {审计.slice(-12).reverse().map((a) => (
              <tr key={a.流水号}>
                <td className="path">{a.时}</td>
                <td className="path">{a.挂载号}</td>
                <td>{a.事件}</td>
                <td className="path">{a.冻结传播 || "—"}</td>
                <td className="path">{a.当前传播}</td>
                <td className="path">{a.读世代}</td>
                <td>{a.解释来源}</td>
                <td className={a.结果.includes("PIN_DRIFT") ? "bad" : "ok"}>{a.结果}</td>
              </tr>
            ))}
            {!审计.length && <tr><td colSpan={8} className="静">暂无流水。</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
