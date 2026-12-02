import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Verify() {
  const [rows, setRows] = useState([]);
  const [sum, setSum] = useState(null);
  const [devices, setDevices] = useState([]);
  const [pairId, setPairId] = useState("");
  const [pair, setPair] = useState(null);
  const [err, setErr] = useState("");
  const load = () => Promise.all([api("/核读廊"), api("/核读廊/摘要"), api("/待入网册")])
    .then(([r, s, d]) => { setRows(r); setSum(s); setDevices(d); if (!pairId && d[0]) setPairId(String(d[0].id)); })
    .catch((e) => setErr(String(e.message || e)));
  useEffect(() => { load(); }, []);
  useEffect(() => {
    if (!pairId) return;
    api(`/核读廊/离线对拍/${pairId}`).then(setPair).catch((e) => setErr(String(e.message || e)));
  }, [pairId]);
  return (
    <div className="panel">
      <h2>核读廊</h2>
      {sum && (
        <div className="stats">
          {Object.entries(sum).map(([k, v]) => (
            <div className="stat" key={k}><span>{k}</span><b>{v}</b></div>
          ))}
        </div>
      )}
      {err && <div className="err">{err}</div>}
      <h2>离线对拍 · 开闸中拨离线后会话还在不在</h2>
      <div className="row">
        <select value={pairId} onChange={(e) => setPairId(e.target.value)}>
          {devices.map((d) => <option key={d.id} value={d.id}>{d.id} · {d.name}</option>)}
        </select>
      </div>
      {pair && (
        <div>
          <p className="mono">
            结论:{pair.结论}
            {pair.错账.length > 0 && <span className="err"> 错账:{pair.错账.join("、")}</span>}
          </p>
          <p className="mono">
            入网态={pair.设备.join_state} · 离线={pair.设备.offline} · 灯={pair.灯 ? pair.灯.lamp : "无灯行"} ·
            未收口会话={pair.未收口会话.length ? pair.未收口会话.map((s) => `会话${s.id}·${s.status}`).join("、") : "无"}
          </p>
          <table>
            <thead><tr><th>会话</th><th>状态</th><th>开闸时</th><th>收口时</th><th>明细</th></tr></thead>
            <tbody>
              {pair.会话列表.map((s) => (
                <tr key={s.id}>
                  <td className="mono">{s.id}</td>
                  <td><span className="pill">{s.status}</span></td>
                  <td className="mono">{s.opened_at}</td>
                  <td className="mono">{s.closed_at || "-"}</td>
                  <td>{s.detail || "-"}</td>
                </tr>
              ))}
              {pair.会话列表.length === 0 && <tr><td colSpan="5">无会话</td></tr>}
            </tbody>
          </table>
          <table>
            <thead><tr><th>离线标记</th><th>政策</th><th>会话</th><th>时间</th><th>明细</th></tr></thead>
            <tbody>
              {pair.离线标记.map((m) => (
                <tr key={m.id}>
                  <td className="mono">#{m.id}</td>
                  <td><span className="pill bad">{m.policy}</span></td>
                  <td className="mono">{m.session_id ?? "-"}</td>
                  <td className="mono">{m.marked_at}</td>
                  <td>{m.detail || "-"}</td>
                </tr>
              ))}
              {pair.离线标记.length === 0 && <tr><td colSpan="5">无离线标记</td></tr>}
            </tbody>
          </table>
        </div>
      )}
      <h2>投影流水</h2>
      <table>
        <thead><tr><th>编号</th><th>种类</th><th>引用</th><th>投影</th><th>时间</th></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}>
              <td className="mono">{r.id}</td>
              <td><span className={"pill" + (r.kind === "离线" ? " bad" : "")}>{r.kind}</span></td>
              <td className="mono">{r.ref_id}</td>
              <td>{r.projection}</td>
              <td className="mono">{r.at}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
