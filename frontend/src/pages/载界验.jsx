import React, { useEffect, useState } from "react";
import { get } from "../api.js";

export default function 载界验() {
  const [v, setV] = useState(null);
  const [err, setErr] = useState("");
  const load = () => get("/载界验").then(setV).catch((e) => setErr(String(e)));
  useEffect(() => { load(); }, []);
  return (
    <div className="牌">
      <h2>载界验</h2>
      <p>核对名空间、挂载与忙点账是否自洽。</p>
      <div className="行"><button onClick={load}>重新核对</button></div>
      {err && <p className="bad">{err}</p>}
      {v && (
        <>
          <p className={v.valid ? "ok" : "bad"}>{v.valid ? "通过" : "未过"} · {v.说明}</p>
          <div className="格网">
            <div className="格"><span className="静">名空间</span><b>{v.名空间数}</b></div>
            <div className="格"><span className="静">已挂</span><b>{v.已挂数}</b></div>
            <div className="格"><span className="静">忙点</span><b>{v.忙点数}</b></div>
          </div>
          {v.issues.length > 0 && (
            <p className="bad">issues：{v.issues.join("；")}</p>
          )}
          {v.钉核证 && v.钉核证.length > 0 && (
            <table className="表" style={{ marginTop: "0.8rem" }}>
              <thead>
                <tr><th>挂载号</th><th>钉法</th><th>冻结传播</th><th>当前传播</th><th>读世代</th><th>解释摘要</th><th>凭证有无</th><th>钉住灯</th><th>核对位</th><th>valid</th></tr>
              </thead>
              <tbody>
                {v.钉核证.map((x) => (
                  <tr key={x.挂载号}>
                    <td className="path">{x.挂载号}</td>
                    <td>{x.钉法}</td>
                    <td className="path">{x.冻结传播 || "—"}</td>
                    <td className="path">{x.当前传播}</td>
                    <td className="path">{x.读世代}</td>
                    <td className="path">{x.解释摘要 || "—"}</td>
                    <td className={x.凭证有无 ? "ok" : "bad"}>{String(!!x.凭证有无)}</td>
                    <td className={x.钉住灯 ? "ok" : "bad"}>{String(!!x.钉住灯)}</td>
                    <td className={x.核对位 === "缺口" ? "bad" : "静"}>{x.核对位}</td>
                    <td className={x.valid ? "ok" : "bad"}>{String(x.valid)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </>
      )}
    </div>
  );
}
