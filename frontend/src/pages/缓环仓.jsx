import React, { useEffect, useState } from "react";
import { api } from "../api.js";

export default function 缓环仓() {
  const [rows, setRows] = useState([]);
  const [活环, set活环] = useState([]);
  const [错, set错] = useState("");
  const 刷 = () => {
    api("/api/列表/缓环仓").then(setRows).catch((e) => set错(e.message));
    api("/api/可声明环").then(set活环).catch((e) => set错(e.message));
  };
  useEffect(() => { 刷(); }, []);
  const 跑 = async (path, body) => {
    set错("");
    try {
      await api(path, { method: "POST", body: JSON.stringify(body || {}) });
      刷();
    } catch (e) { set错(e.message); }
  };
  const cols = rows[0] ? Object.keys(rows[0]) : [];
  return (
    <div className="卡">
      <h2>缓环仓</h2>
      <div className="行">
        <button className="次" onClick={刷}>刷新</button>
        <button className="次" onClick={() => 跑("/api/半截只读钉")}>半截只读钉（演示）</button>
        <button className="次" onClick={() => 跑("/api/拉起核钉")}>拉起核钉</button>
      </div>
      {错 && <div className="错">{错}</div>}
      <h3>可声明只读的活环</h3>
      <table>
        <thead>
          <tr>
            <th>环号</th><th>节点号</th><th>已用/容量</th>
            <th>只读徽</th><th>只读钉证</th><th>声明入口</th><th>升写入口</th>
          </tr>
        </thead>
        <tbody>
          {活环.map((r) => (
            <tr key={r.环号}>
              <td>{r.环号}</td>
              <td>{r.节点号}</td>
              <td>{r.已用}/{r.容量}</td>
              <td>
                <span className={r.只读徽 === "亮" ? "钉亮" : "钉灭"}>
                  {r.只读徽 === "亮" ? "只读·亮" : "未声明·灭"}
                </span>
              </td>
              <td>{r.只读钉 === "有" ? `${r.钉号} @ ${r.钉时}` : "—"}</td>
              <td>
                {r.只读徽 === "亮" ? (
                  <button className="次" onClick={() => 跑("/api/解除只读", { 环号: r.环号 })}>解除只读</button>
                ) : (
                  <button className="珀" onClick={() => 跑("/api/声明只读", { 环号: r.环号 })}>声明只读</button>
                )}
              </td>
              <td>
                <button
                  className="珀"
                  disabled={r.只读徽 === "亮"}
                  onClick={() => 跑("/api/升写水位", { 环号: r.环号 })}
                >升写水位</button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <h3>仓行</h3>
      <table>
        <thead><tr>{cols.map((c) => <th key={c}>{c}</th>)}</tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>{cols.map((c) => <td key={c}>{String(r[c])}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
