const scColor = s =>
  s >= 40 ? "#00d97e" : s >= 10 ? "#7ecf6e" :
  s >= -10 ? "#f5c842" : s >= -40 ? "#f5874a" : "#ff4560";

export default function Gauge({ score = 0, size = 100 }) {
  const cx = size / 2, cy = size * 0.58, r = size * 0.36;
  const toR = d => d * Math.PI / 180;
  const arc = (a1, a2, rad) => {
    const s = { x: cx + rad * Math.cos(toR(a1)), y: cy + rad * Math.sin(toR(a1)) };
    const e = { x: cx + rad * Math.cos(toR(a2)), y: cy + rad * Math.sin(toR(a2)) };
    return `M${s.x},${s.y}A${rad},${rad},0,0,1,${e.x},${e.y}`;
  };
  const angle = ((score + 100) / 200) * 180 - 180;
  const col   = scColor(score);
  const nx = cx + r * 0.78 * Math.cos(toR(angle));
  const ny = cy + r * 0.78 * Math.sin(toR(angle));

  return (
    <svg width={size} height={size * 0.65} viewBox={`0 0 ${size} ${size * 0.65}`}>
      <path d={arc(-180, 0, r)} fill="none" stroke="#1e293b" strokeWidth={size * 0.09} strokeLinecap="round" />
      <path d={arc(-180, angle, r)} fill="none" stroke={col} strokeWidth={size * 0.09} strokeLinecap="round" />
      <line x1={cx} y1={cy} x2={nx} y2={ny} stroke={col} strokeWidth={2} strokeLinecap="round" />
      <circle cx={cx} cy={cy} r={4} fill={col} />
      <text x={cx} y={cy - 8} textAnchor="middle" fill={col}
            fontSize={size * 0.19} fontFamily="monospace" fontWeight="bold">
        {score > 0 ? `+${score}` : score}
      </text>
    </svg>
  );
}