import { useEffect, useState } from "react";
import GraphView from "./GraphView";

const API = "http://localhost:8000";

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

  useEffect(() => {
    fetch(`${API}/graph`)
      .then((r) => r.json())
      .then(setGraph)
      .catch(() => setError("Can't reach the API. Is uvicorn running on port 8000?"));
  }, []);

  async function runReview() {
    setLoading(true);
    setError("");
    try {
      const response = await fetch(`${API}/review`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ use_graph: useGraph, use_vectors: useVectors }),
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
          {loading ? <span className="spinner" /> : "Review current changes"}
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
            <p className="empty">Plant a bug in <code>shop/</code>, then click review.</p>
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
