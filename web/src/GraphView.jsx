export default function GraphView({ graph, flagged }) {
  const size = 340, center = size / 2, radius = 120;
  const pos = {};
  graph.nodes.forEach((n, i) => {
    const angle = (2 * Math.PI * i) / graph.nodes.length - Math.PI / 2;
    pos[n.name] = { x: center + radius * Math.cos(angle), y: center + radius * Math.sin(angle) };
  });

  return (
    <svg width={size} height={size}>
      <defs>
        <marker id="arrow" viewBox="0 0 10 10" refX="30" refY="5"
                markerWidth="8" markerHeight="8" orient="auto">
          <path d="M0,0 L10,5 L0,10 z" fill="#555" />
        </marker>
      </defs>
      {graph.edges.map((e) => (
        <line key={e.source + e.target} stroke="#555" markerEnd="url(#arrow)"
              x1={pos[e.source].x} y1={pos[e.source].y}
              x2={pos[e.target].x} y2={pos[e.target].y} />
      ))}
      {graph.nodes.map((n) => (
        <g key={n.name}>
          <circle cx={pos[n.name].x} cy={pos[n.name].y} r="22"
                  fill={flagged.has(n.name) ? "crimson" : "steelblue"} />
          <text x={pos[n.name].x} y={pos[n.name].y + 40} textAnchor="middle">{n.name}</text>
        </g>
      ))}
    </svg>
  );
}
