import { useEffect, useState } from "react";
import { api } from "../api/client";

interface Folder {
  id: number;
  feishu_folder_token: string;
  name: string;
  enabled: boolean;
}

export function Admin() {
  const [folders, setFolders] = useState<Folder[]>([]);
  const [token, setToken] = useState("");
  const [name, setName] = useState("");

  const load = async () => setFolders(await api.listFolders());
  useEffect(() => {
    load().catch(() => {});
  }, []);

  const add = async () => {
    if (!token.trim()) return;
    await api.addFolder(token, name);
    setToken("");
    setName("");
    await load();
  };

  return (
    <div style={{ padding: 24, maxWidth: 800, margin: "0 auto" }}>
      <h2>管理后台</h2>
      <h3>绑定入库文件夹</h3>
      <div style={{ display: "flex", gap: 8 }}>
        <input placeholder="folder token" value={token} onChange={(e) => setToken(e.target.value)} />
        <input placeholder="名称" value={name} onChange={(e) => setName(e.target.value)} />
        <button onClick={add}>添加</button>
      </div>
      <ul style={{ listStyle: "none", padding: 0, marginTop: 16 }}>
        {folders.map((f) => (
          <li key={f.id} style={{ padding: 8, borderBottom: "1px solid #eee" }}>
            {f.name} <code>{f.feishu_folder_token}</code> {f.enabled ? "✅" : "⛔"}
          </li>
        ))}
      </ul>
    </div>
  );
}
