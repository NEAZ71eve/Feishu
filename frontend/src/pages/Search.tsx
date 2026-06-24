import { useState } from "react";
import { api } from "../api/client";

interface Hit {
  id: number;
  title: string;
  feishu_url: string;
  snippet: string;
  updated_at: string | null;
}

export function Search() {
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<Hit[]>([]);
  const [loading, setLoading] = useState(false);

  const doSearch = async () => {
    if (!q.trim()) return;
    setLoading(true);
    try {
      const r = await api.search(q);
      setHits(r.hits);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ padding: 24, maxWidth: 800, margin: "0 auto" }}>
      <h2>知识检索</h2>
      <div style={{ display: "flex", gap: 8 }}>
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && doSearch()}
          placeholder="输入关键词搜索…"
          style={{ flex: 1, padding: 8 }}
        />
        <button onClick={doSearch} disabled={loading}>
          {loading ? "搜索中…" : "搜索"}
        </button>
      </div>
      <ul style={{ listStyle: "none", padding: 0, marginTop: 16 }}>
        {hits.map((h) => (
          <li key={h.id} style={{ padding: 12, borderBottom: "1px solid #eee" }}>
            <a href={h.feishu_url} target="_blank" rel="noreferrer" style={{ fontWeight: 600 }}>
              {h.title}
            </a>
            <div style={{ color: "#666", fontSize: 13 }}>{h.snippet}</div>
          </li>
        ))}
        {hits.length === 0 && q && !loading && <li style={{ color: "#999" }}>没有匹配结果</li>}
      </ul>
    </div>
  );
}
