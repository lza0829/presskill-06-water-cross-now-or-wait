import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Half() {
  const [data, setData] = useState(null);
  const [target, setTarget] = useState("手动半压");
  const [err, setErr] = useState("");
  const load = () => api("/半压").then(setData).catch((e) => setErr(String(e.message || e)));
  useEffect(() => { load(); }, []);
  const open = async () => {
    try {
      await api("/半压", { method: "POST", body: JSON.stringify({ kind: "升压", target }) });
      load();
    } catch (e) { setErr(String(e.message || e)); }
  };
  const finish = async (id, success) => {
    try {
      setErr("");
      await api("/半压/收口", { method: "POST", body: JSON.stringify({ id, success }) });
      load();
    } catch (e) { setErr(String(e.message || e)); }
  };
  const hs = data?.半压态 || {};
  const last = data?.最近改线 || {};
  return (
    <div>
      <h1>半压</h1>
      <p className="lead">升压过程中的在途行。改线时半压行只听一种：立刻撤（失败收口）或继续（进行中到另行收口）。</p>
      {err && <div className="err">{err}</div>}
      <div className="grid">
        <div className="card"><h2>半压有无</h2><div className="metric">{hs.有无 ?? "-"}</div><div className="muted">条数 {hs.条数 ?? 0}</div></div>
        <div className="card"><h2>新危线</h2><div className="metric kill">{data?.水位?.crit_pct ?? "-"}</div><div className="muted">旧 {last.before_crit ?? "-"} → 新 {last.after_crit ?? "-"}</div></div>
        <div className="card"><h2>听法</h2><div className="metric" style={{ fontSize: 22 }}>{hs.听法 ?? "无"}</div><div className="muted">处决口径 {data?.处决口径?.口径 ?? "-"}</div></div>
      </div>
      <div className="row">
        <input value={target} onChange={(e) => setTarget(e.target.value)} />
        <span className="muted">目标长度 {target.length}</span>
        <button className="primary" onClick={open}>开半压</button>
        <button onClick={load}>刷新</button>
      </div>
      <div className="card">
        <table>
          <thead><tr><th>ID</th><th>种类</th><th>目标</th><th>长度</th><th>状态</th><th>起压分</th><th>听法</th><th></th></tr></thead>
          <tbody>
            {(data?.半压 || []).map((r) => (
              <tr key={r.id}>
                <td>{r.id}</td><td>{r.kind}</td><td>{r.target}</td><td>{r.target_len ?? r.target?.length ?? 0}</td>
                <td>{r.state}</td><td>{r.score_at_start}</td><td>{r.listen_policy || "无"}</td>
                <td>{r.state === "进行中" && (
                  <>
                    <button onClick={() => finish(r.id, true)}>完成</button>{" "}
                    <button onClick={() => finish(r.id, false)}>失败</button>
                  </>
                )}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {last.id && (
        <div className="muted" style={{ marginTop: 10 }}>
          最近改线 #{last.id}：旧危 {last.before_crit} → 新危 {last.after_crit} · 半压 {last.half_present} · 听 {last.listen_policy || "无"} ·
          目标 {last.half_target || "-"} · 长度 {last.half_target_len ?? 0}
        </div>
      )}
    </div>
  );
}
