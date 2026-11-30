import React, { useEffect, useState } from "react";
import { get, post } from "../api.js";

function 解错(e) {
  try {
    const d = JSON.parse(String(e.message || e));
    if (d && d.detail) return `${d.detail.码 || ""} ${d.detail.因 || ""}`.trim();
    return String(e.message || e);
  } catch {
    return String(e.message || e);
  }
}

const 传播项 = ["private", "shared", "slave"];

export default function 页读钉凭证() {
  const [核, set核] = useState([]);            // 挂载账（冻结/当前分栏 + 读世代）
  const [凭证, set凭证] = useState(null);       // /核证/读钉凭证
  const [err, setErr] = useState("");
  const [讯, set讯] = useState("");
  const [裁决, set裁决] = useState({});
  // 导航下拉「抬世代」只作指纹演示：选中"抬一世代"也带不动页上读世代格。
  const [导航抬, set导航抬] = useState("不抬");

  const load = async () => {
    set核(await get("/挂载账"));
    set凭证(await get("/核证/读钉凭证"));
  };
  useEffect(() => { load().catch((e) => setErr(解错(e))); }, []);

  const 刷 = async (fn, 成功语) => {
    setErr(""); set讯("");
    try {
      const r = await fn();
      if (成功语) set讯(成功语(r));
    } catch (e) {
      setErr(解错(e));
    }
    await load().catch((e) => setErr(解错(e)));
  };

  const 在挂 = 核.filter((r) => r.状态 === "已挂");

  // 页上读世代格只认服务端挂载账同行读世代；导航下拉的「抬」不叠加到格上。
  const 读世代格 = (r) => r.读世代;

  return (
    <div>
      <div className="牌">
        <h2>读钉凭证 · 钉读页</h2>
        <p>
          快照钉主路径保留；本页核对<b>读裁决之后的再读闸</b>：裁决成功同票写下挂载号 /
          解释摘要 / 读世代 / 凭证时刻，其后改传播再读必须先碰到凭证。
          冻结列与当前列<b>分栏</b>，读世代单调只增；凭证态与读接口同源。
        </p>
        <div className="行">
          <button onClick={() => load().catch((e) => setErr(解错(e)))}>刷新核对</button>
          <label className="静">
            导航抬世代（无效指纹）：
            <select value={导航抬} onChange={(e) => set导航抬(e.target.value)}>
              <option>不抬</option>
              <option>抬一世代</option>
              <option>抬十世代</option>
            </select>
          </label>
          <span className="静">
            （下拉只改自身状态，页上「读世代」格恒取服务端同行值，带不动）
          </span>
        </div>
        {err && <p className="bad">✗ {err}</p>}
        {讯 && <p className="ok">✓ {讯}</p>}
        {凭证 && (
          <p className="静">
            拍板臂：<b>{凭证.臂}</b> · 错码：<b>{凭证.错码}</b> ·
            闸口：{凭证.闸口} · 核证 valid={String(凭证.valid)}
          </p>
        )}
      </div>

      <div className="牌">
        <h2>钉读页：冻结列 / 当前列分栏 · 读世代 · 凭证态</h2>
        <table className="表">
          <thead>
            <tr>
              <th>挂载号</th><th>钉法</th>
              <th>冻结列</th><th>当前列</th>
              <th>读世代</th>
              <th>凭证有无</th><th>钉住灯</th><th>核对位</th>
              <th>同票动作</th>
            </tr>
          </thead>
          <tbody>
            {在挂.map((r) => {
              const v = (凭证?.核对 || []).find((x) => x.挂载号 === r.挂载号) || {};
              const 钉住 = v.钉住灯;
              return (
                <tr key={r.挂载号}>
                  <td className="path">{r.挂载号}</td>
                  <td>{r.钉法}</td>
                  <td className="path">{r.冻结传播 || "—"}</td>
                  <td className="path">{r.传播}</td>
                  <td className="path">{读世代格(r)}</td>
                  <td className={v.凭证有无 ? "ok" : "bad"}>{String(!!v.凭证有无)}</td>
                  <td className={钉住 ? "ok" : "bad"}>{String(!!钉住)}</td>
                  <td className={v.核对位 === "缺口" ? "bad" : "静"}>{v.核对位 || "—"}</td>
                  <td>
                    <div className="行">
                      <button onClick={() => 刷(
                        () => get(`/mount/pin/${r.挂载号}/read`),
                        (x) => {
                          set裁决((m) => ({ ...m, [r.挂载号]: x }));
                          return `读裁决 ${r.挂载号}：${x.裁决传播}（${x.解释来源}）钉住灯=${x.钉住灯}`;
                        },
                      )}>读裁决</button>
                      {传播项.map((p) => (
                        <button key={p} onClick={() => 刷(
                          () => post(`/mnt/${r.挂载号}/prop`, { 传播: p, 升读世代: r.钉法 === "读世代" }),
                          (x) => `改传播 ${x.挂载号} → 当前=${x.当前传播} 读世代=${x.读世代} 钉住灯=${x.钉住灯}`,
                        )}>{p}{r.钉法 === "读世代" ? "+升代" : ""}</button>
                      ))}
                      <button onClick={() => 刷(
                        () => post(`/mount/pin/${r.挂载号}/pull-voucher`),
                        (x) => `拔凭证 ${x.挂载号} → 凭证有无=${x.凭证有无} 钉住灯=${x.钉住灯} 核对位=${x.核对位}`,
                      )}>拔凭证</button>
                    </div>
                    {裁决[r.挂载号] && (
                      <p className="静">
                        上次读裁决：<b>{裁决[r.挂载号].裁决传播}</b>（{裁决[r.挂载号].解释来源}）
                        · 解释摘要={裁决[r.挂载号].解释摘要} · 钉住灯={String(裁决[r.挂载号].钉住灯)}
                      </p>
                    )}
                  </td>
                </tr>
              );
            })}
            {!在挂.length && <tr><td colSpan={9} className="静">无在挂条目，先到传播台申请一条。</td></tr>}
          </tbody>
        </table>
      </div>

      <div className="牌">
        <h2>读钉凭证核证口（六字段：挂载号 / 解释摘要 / 读世代 / 凭证有无 / 钉住灯 / 核对位）</h2>
        <table className="表">
          <thead>
            <tr><th>挂载号</th><th>钉法</th><th>解释摘要</th><th>读世代</th>
              <th>凭证有无</th><th>钉住灯</th><th>核对位</th><th>凭证时刻</th></tr>
          </thead>
          <tbody>
            {(凭证?.核对 || []).map((x) => (
              <tr key={x.挂载号}>
                <td className="path">{x.挂载号}</td>
                <td>{x.钉法}</td>
                <td className="path">{x.解释摘要 || "—"}</td>
                <td className="path">{x.读世代}</td>
                <td className={x.凭证有无 ? "ok" : "bad"}>{String(x.凭证有无)}</td>
                <td className={x.钉住灯 ? "ok" : "bad"}>{String(x.钉住灯)}</td>
                <td className={x.核对位 === "缺口" ? "bad" : "静"}>{x.核对位}</td>
                <td className="path">{x.凭证时刻 || "—"}</td>
              </tr>
            ))}
            {!(凭证?.核对 || []).length && <tr><td colSpan={8} className="静">（空）</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
