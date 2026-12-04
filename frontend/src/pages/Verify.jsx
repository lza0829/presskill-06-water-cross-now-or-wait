import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Verify() {
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");
  const load = () => api("/对读").then(setData).catch((e) => setErr(String(e.message || e)));
  useEffect(() => { load(); }, []);
  return (
    <div>
      <h1>对读</h1>
      <p className="lead">压力册、进程台账、限流态投影互证。</p>
      {err && <div className="err">{err}</div>}
      <div className="grid">
        {(data?.投影 || []).map((r) => (
          <div className="card" key={r.id}>
            <h2>{r.kind}</h2>
            <div className="muted" style={{ fontSize: 14 }}>{r.projection}</div>
            <div className="muted" style={{ marginTop: 8 }}>{r.at}</div>
          </div>
        ))}
      </div>
      {(data?.备旁读 || []).length > 0 && (
        <div className="muted" style={{ marginTop: 10 }}>
          {(data?.备旁读 || []).map((s) => `备节点${s.节点} 危线旁读 ${s.危} · 差记 ${s.差} 〇`).join(" · ")}
        </div>
      )}
      <div className="muted" style={{ marginTop: 12 }}>实测压感分 {data?.压感?.score ?? "-"} · 占用 {data?.压感?.used_mb ?? "-"}/{data?.压感?.total_mb ?? "-"}</div>
      {(data?.改线 || []).length > 0 && (
        <>
          <h2 style={{ marginTop: 18 }}>改线拓印（旧/新危线分格）</h2>
          <div className="card">
            <table>
              <thead><tr><th>#</th><th>旧危线</th><th>新危线</th><th>改前半压</th><th>改前目标(长度)</th><th>改后目标(长度)</th><th>听法</th><th>处决结果</th><th>口径</th></tr></thead>
              <tbody>
                {(data?.改线 || []).map((c) => (
                  <tr key={c.id}>
                    <td>{c.id}</td><td>{c.before_crit}</td><td className="bad">{c.after_crit}</td>
                    <td>{c.before_half_present}</td>
                    <td>{c.before_half_target || "-"} ({c.before_half_target_len})</td>
                    <td>{c.half_target || "-"} ({c.half_target_len})</td>
                    <td>{c.listen_policy || "无"}</td><td>{c.exec_result || "-"}</td><td>{c.exec_basis || "-"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      <div className="row"><button onClick={load}>刷新投影</button></div>
    </div>
  );
}
