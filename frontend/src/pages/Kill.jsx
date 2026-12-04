import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Kill() {
  const [data, setData] = useState(null);
  const [cands, setCands] = useState([]);
  const [procId, setProcId] = useState("");
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const load = async () => {
    try {
      setErr("");
      const [k, c] = await Promise.all([api("/处决"), api("/候选")]);
      setData({ ...k, 口径: c.处决口径, 半压: c.半压, 水位: c.水位 });
      setCands(c.候选 || []);
      if (!procId && c.候选?.length) setProcId(String(c.候选.find((x) => x.可杀 === "是")?.id || c.候选[0].id));
    } catch (e) { setErr(String(e.message || e)); }
  };
  useEffect(() => { load(); }, []);
  const submit = async () => {
    try {
      setErr("");
      const r = await api("/处决", { method: "POST", body: JSON.stringify({ proc_id: Number(procId) }) });
      setMsg(`${r.结果} · ${r.进程} · 压感分 ${r.压感分} · 口径 ${r.口径}`);
      load();
    } catch (e) { setErr(String(e.message || e)); }
  };
  return (
    <div>
      <h1>处决</h1>
      <p className="lead">对候选下达处决。受护、冻结、仅限流都会挡回执。</p>
      {err && <div className="err">{err}</div>}
      {msg && <div className="muted">{msg}</div>}
      <div className="grid">
        <div className="card"><h2>危线</h2><div className="metric kill">{data?.水位?.crit_pct ?? "-"}</div></div>
        <div className="card"><h2>半压</h2><div className="metric">{data?.半压?.有无 ?? "-"}</div><div className="muted">听法 {data?.半压?.听法 ?? "无"}</div></div>
        <div className="card"><h2>放行口径</h2><div style={{ fontSize: 16 }}>{data?.口径?.口径 ?? "-"}</div><div className="muted">{data?.口径?.说明 ?? "-"}</div></div>
      </div>
      <div className="row">
        <select value={procId} onChange={(e) => setProcId(e.target.value)}>
          {cands.map((c) => <option key={c.id} value={c.id}>{c.id} {c.name} RSS{c.rss_mb}</option>)}
        </select>
        <button className="primary" onClick={submit}>下达处决</button>
        <button onClick={load}>刷新</button>
      </div>
      <div className="card">
        <table>
          <thead><tr><th>ID</th><th>进程</th><th>结果</th><th>压感分</th><th>口径</th><th>时刻</th></tr></thead>
          <tbody>
            {(data?.回执 || []).map((r) => (
              <tr key={r.id}><td>{r.id}</td><td>{r.proc_name}</td><td className={String(r.result).startsWith("成功") ? "ok" : "bad"}>{r.result}</td><td>{r.score_seen}</td><td>{r.basis || "-"}</td><td>{r.at}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
