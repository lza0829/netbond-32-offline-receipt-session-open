import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Sessions() {
  const [rows, setRows] = useState([]);
  const [devices, setDevices] = useState([]);
  const [deviceId, setDeviceId] = useState("");
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const load = () => Promise.all([api("/配网闸"), api("/待入网册")]).then(([s, d]) => { setRows(s); setDevices(d); if (!deviceId && d[0]) setDeviceId(String(d[0].id)); }).catch((e) => setErr(String(e.message || e)));
  useEffect(() => { load(); }, []);
  const offline = (id) =>
    api("/离线/拨离线", { method: "POST", body: JSON.stringify({ device_id: id }) })
      .then((r) => { setMsg(`拨离线回执#${r.projection_id} · ${r.policy} · ${r.disposition}${r.session_id ? ` · 会话${r.session_id}→${r.session_status}` : ""}`); load(); })
      .catch((e) => setErr(String(e.message || e)));
  const offMap = Object.fromEntries(devices.map((d) => [d.id, d.offline]));
  return (
    <div className="panel">
      <h2>配网闸</h2>
      <div className="row">
        <select value={deviceId} onChange={(e) => setDeviceId(e.target.value)}>
          {devices.map((d) => <option key={d.id} value={d.id}>{d.id} · {d.name}</option>)}
        </select>
        <button onClick={() => api("/配网闸/开闸", { method: "POST", body: JSON.stringify({ device_id: Number(deviceId) }) }).then(load).catch((e) => setErr(String(e.message || e)))}>开闸</button>
      </div>
      {err && <div className="err">{err}</div>}
      {msg && <div className="mono">{msg}</div>}
      <table>
        <thead><tr><th>会话</th><th>设备</th><th>设备离线</th><th>状态</th><th>窗秒</th><th>开闸时</th><th></th></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}>
              <td className="mono">{r.id}</td>
              <td className="mono">{r.device_id}</td>
              <td><span className={"pill" + (offMap[r.device_id] === "是" ? " bad" : "")}>{offMap[r.device_id] === "是" ? "已离线" : "否"}</span></td>
              <td><span className={"pill" + (r.status.includes("失败") || r.status.includes("回退") ? " bad" : "")}>{r.status}</span></td>
              <td className="mono">{r.window_sec}</td>
              <td className="mono">{r.opened_at}</td>
              <td>
                <button className="warn" onClick={() => offline(r.device_id)}>拨离线</button>{" "}
                <button className="ghost" onClick={() => api(`/配网闸/${r.id}/关闸`, { method: "POST" }).then(load).catch((e) => setErr(String(e.message || e)))}>关闸</button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
