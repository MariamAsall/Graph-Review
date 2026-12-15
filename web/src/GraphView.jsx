export default function GraphView({ graph, flagged, selected, onSelect }) {
  const size = 560, center = size / 2, radius = 200;
  const pos = {};
  graph.nodes.forEach((n, i) => {
    const angle = (2 * Math.PI * i) / graph.nodes.length - Math.PI / 2;
    pos[n.name] = {
      x: center + radius * Math.cos(angle),
      y: center + radius * Math.sin(angle),
      right: Math.cos(angle) >= 0,
      lx: center + (radius + 18) * Math.cos(angle),
      ly: center + (radius + 18) * Math.sin(angle),
    };
  });

  function nodeColor(name) {
    if (flagged.has(name)) return "var(--red)";
    if (name === selected) return "var(--accent)";
    return "var(--node)";
  }

  return (
    <svg viewBox={`-90 -10 ${size + 180} ${size + 20}`} className="graph">
      <defs>
        <marker id="arrow" viewBox="0 0 10 10" refX="22" refY="5"
                markerWidth="7" markerHeight="7" orient="auto">
          <path d="M0,0 L10,5 L0,10 z" fill="var(--edge)" />
        </marker>
      </defs>
      {graph.edges.map((e) => {
        const hot = flagged.has(e.source) && flagged.has(e.target);
        return (
          <line key={e.source + "->" + e.target}
                className={hot ? "edge hot" : "edge"} markerEnd="url(#arrow)"
                x1={pos[e.source].x} y1={pos[e.source].y}
                x2={pos[e.target].x} y2={pos[e.target].y} />
        );
      })}
      {graph.nodes.map((n) => (
        <g key={n.name} className="node" onClick={() => onSelect(n.name)}>
          <title>{n.file}</title>
          <circle cx={pos[n.name].x} cy={pos[n.name].y} r="10" fill={nodeColor(n.name)}
                  className={flagged.has(n.name) ? "pulse" : ""} />
          <text x={pos[n.name].lx} y={pos[n.name].ly + 4}
                textAnchor={pos[n.name].right ? "start" : "end"}
                className={flagged.has(n.name) ? "label flagged" : "label"}>
            {n.name}
          </text>
        </g>
      ))}
    </svg>
  );
}
