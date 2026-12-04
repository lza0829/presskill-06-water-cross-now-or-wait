import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Watermark() {
  const [data, setData] = useState(null);
  const [half, setHalf] = useState(null);
  const [low, setLow] = useState(60);
  const [high, setHigh] = useState(80);
  const [crit, setCrit] = useState(92);
  const [listen, setListen] = useState("");
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const load = () => {
    api("/水位").then((d) => {
      setData(d);
      const w = d.水位 || {};
      setLow(w.low_pct); setHigh(w.high_pct); setCrit(w.crit_pct);
      setHalf(d.半压);
    }).catch((e) => setErr(String(e.message || e)));
  };
  useEffect(() => { load(); }, []);
  const hasHalf = half?.有无 === "有";
  const save = async () => {
    setErr(""); setMsg("");
    if (hasHalf && listen !== "撤" && listen !== "继续") {
      setErr("有半压时须先选听法：立刻撤 或 半压继续。改线未确认。");
      return;
    }
    try {
      const r = await api("/水位", {
        method: "POST",
        body: JSON.stringify({
          low_pct: Number(low), high_pct: Number(high), crit_pct: Number(crit),
          listen: hasHalf ? listen : null,
        }),
      });
      setData({ 水位: r.水位, 半压: r.半压, 最近改线: r.改线 });
      setMsg(`新危线 ${r.改线?.after_crit} 已生效 · 半压 ${r.半压?.有无} · 听法 ${r.改线?.listen_policy || "无"}`);
      load();
    } catch (e) { setErr(String(e.message || e)); }
  };
  const last = data?.最近改线 || {};
  return (
    <div>
      <h1>水位 · 改危线</h1>
      <p className="lead">先把危线调高，使当前压力分回到线下。有半压时一次只听一种：立刻撤 或 半压继续。</p>
      {err && <div className="err">{err}</div>}
      {msg && <div className="muted">{msg}</div>}
      <div className="grid">
        <div className="card"><h2>当前低</h2><div className="metric">{data?.水位?.low_pct ?? "-"}</div></div>
        <div className="card"><h2>当前高</h2><div className="metric">{data?.水位?.high_pct ?? "-"}</div></div>
        <div className="card"><h2>当前危（新危线）</h2><div className="metric kill">{data?.水位?.crit_pct ?? "-"}</div></div>
      </div>
      <div className="grid" style={{ marginTop: 12 }}>
        <div className="card"><h2>改前危线</h2><div className="metric">{last.before_crit ?? "-"}</div><div className="muted">拓印 #{last.id ?? "-"}</div></div>
        <div className="card"><h2>改后危线</h2><div className="metric kill">{last.after_crit ?? "-"}</div><div className="muted">{last.status || "-"}</div></div>
        <div className="card"><h2>半压有无</h2><div className="metric">{half?.有无 ?? last.half_present ?? "-"}</div><div className="muted">目标 {half?.目标 || last.half_target || "-"} · 长度 {half?.目标长度 ?? last.half_target_len ?? 0}</div></div>
        <div className="card"><h2>听法</h2><div className="metric" style={{ fontSize: 22 }}>{last.listen_policy || half?.听法 || "无"}</div><div className="muted">{last.decision || "-"}</div></div>
      </div>
      <div className="row">
        <input type="number" value={low} onChange={(e) => setLow(e.target.value)} />
        <input type="number" value={high} onChange={(e) => setHigh(e.target.value)} />
        <input type="number" value={crit} onChange={(e) => setCrit(e.target.value)} placeholder="危线" />
      </div>
      <div className="row">
        <button className={hasHalf && listen === "撤" ? "primary" : ""} disabled={!hasHalf} onClick={() => setListen("撤")}>听立刻撤</button>
        <button className={hasHalf && listen === "继续" ? "primary" : ""} disabled={!hasHalf} onClick={() => setListen("继续")}>听半压继续</button>
        <span className="muted">{hasHalf ? "有半压：选一种听法" : "无半压：只改危线"}</span>
      </div>
      <div className="row">
        <button className="primary" onClick={save}>{hasHalf ? `改高危线（听${listen || "?"}）` : "只改危线"}</button>
        <button onClick={load}>刷新</button>
      </div>
      {(data?.处决口径) && (
        <div className="muted" style={{ marginTop: 8 }}>
          处决口径旁读：{data.处决口径.口径} · {data.处决口径.说明}
        </div>
      )}
    </div>
  );
}
