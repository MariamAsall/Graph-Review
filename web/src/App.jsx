import { useEffect, useState } from "react";
import GraphView from "./GraphView";

const API = import.meta.env.VITE_API_URL || "http://localhost:8000";

function Stat({ label, value, tone }) {
  return (
    <div className={`stat ${tone || ""}`}>
      <div className="stat-value">{value}</div>
      <div className="stat-label">{label}</div>
    </div>
  );
}

function Finding({ finding, active, onClick }) {
  return (
    <li className={`finding ${active ? "active" : ""}`} onClick={onClick}>
      <div className="finding-head">
        <code>{finding.function}</code>
        <span className={`badge ${finding.severity}`}>{finding.severity}</span>
      </div>
      <p>{finding.problem}</p>
    </li>
  );
}

export default function App() {
  const [graph, setGraph] = useState({ nodes: [], edges: [] });
  const [findings, setFindings] = useState([]);
  const [useGraph, setUseGraph] = useState(true);
  const [useVectors, setUseVectors] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState(null);
  const [cases, setCases] = useState([]);
  const [caseId, setCaseId] = useState("");

  useEffect(() => {
    fetch(`${API}/graph`)
      .then((r) => r.json())
      .then(setGraph)
      .catch(() => setError("Can't reach the API. It may be waking up, try again in a minute."));
    fetch(`${API}/cases`)
      .then((r) => r.json())
      .then((list) => { setCases(list); if (list.length) setCaseId(list[0].id); })
      .catch(() => {});
  }, []);

  async function runReview() {
    setLoading(true);
    setError("");
    try {
      const response = await fetch(`${API}/review`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ case_id: caseId || null, use_graph: useGraph, use_vectors: useVectors }),
      });
      if (!response.ok) throw new Error(`API error ${response.status}`);
      const data = await response.json();
      setFindings(data.findings);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  const flagged = new Set(findings.map((f) => f.function));
  const high = findings.filter((f) => f.severity === "high").length;
  const current = cases.find((c) => c.id === caseId);

  return (
    <div className="app">
      <header>
        <div className="logo">◉ GraphReview</div>
        <div className="tagline">GraphRAG code review: who else breaks when this changes?</div>
      </header>

      <section className="stats">
        <Stat label="functions" value={graph.nodes.length} />
        <Stat label="call edges" value={graph.edges.length} />
        <Stat label="affected" value={findings.length} tone={findings.length ? "warn" : ""} />
        <Stat label="high severity" value={high} tone={high ? "danger" : ""} />
      </section>

      <section className="card change">
        <label>
          Planted change:{" "}
          <select value={caseId} onChange={(e) => { setCaseId(e.target.value); setFindings([]); }}>
            {cases.map((c) => <option key={c.id} value={c.id}>{c.id}</option>)}
          </select>
        </label>
        {current && (
          <pre className="diff">
            <span className="file">{current.file}</span>{"\n"}
            <span className="del">- {current.old}</span>{"\n"}
            <span className="add">+ {current.new}</span>
          </pre>
        )}
      </section>

      <section className="controls">
        <label className="toggle">
          <input type="checkbox" checked={useGraph} onChange={(e) => setUseGraph(e.target.checked)} />
          Graph context (Neo4j)
        </label>
        <label className="toggle">
          <input type="checkbox" checked={useVectors} onChange={(e) => setUseVectors(e.target.checked)} />
          Similar code (Qdrant)
        </label>
        <button onClick={runReview} disabled={loading}>
          {loading ? <span className="spinner" /> : "Review this change"}
        </button>
      </section>

      {error && <div className="error">{error}</div>}

      <main className="grid">
        <div className="card">
          <h2>Call graph</h2>
          <GraphView graph={graph} flagged={flagged} selected={selected} onSelect={setSelected} />
          <div className="legend">
            <span><i className="dot red" /> affected</span>
            <span><i className="dot" /> unchanged</span>
          </div>
        </div>

        <div className="card">
          <h2>Findings</h2>
          {findings.length === 0 && !loading && (
            <p className="empty">Pick a change above, then click review.</p>
          )}
          <ul className="findings">
            {findings.map((f) => (
              <Finding key={f.function} finding={f}
                       active={f.function === selected}
                       onClick={() => setSelected(f.function)} />
            ))}
          </ul>
        </div>
      </main>
    </div>
  );
}
