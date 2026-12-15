import { useEffect, useState } from "react";
import GraphView from "./GraphView";

const API = "http://localhost:8000";

function Finding({ finding }) {
  return (
    <li className={`finding ${finding.severity}`}>
      <strong>{finding.function}</strong> <em>[{finding.severity}]</em>
      <p>{finding.problem}</p>
    </li>
  );
}

export default function App() {
  const [graph, setGraph] = useState({ nodes: [], edges: [] });
  const [findings, setFindings] = useState([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    fetch(`${API}/graph`).then((r) => r.json()).then(setGraph);
  }, []);

  async function runReview() {
    setLoading(true);
    try {
      const response = await fetch(`${API}/review`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ use_graph: true, use_vectors: true }),
      });
      const data = await response.json();
      setFindings(data.findings);
    } finally {
      setLoading(false);
    }
  }

  const flagged = new Set(findings.map((f) => f.function));

  return (
    <main>
      <h1>GraphReview</h1>
      <button onClick={runReview} disabled={loading}>
        {loading ? "Reviewing..." : "Review current changes"}
      </button>
      <GraphView graph={graph} flagged={flagged} />
      <p>{findings.length} findings</p>
      <ul>
        {findings.map((f) => <Finding key={f.function} finding={f} />)}
      </ul>
    </main>
  );
}
