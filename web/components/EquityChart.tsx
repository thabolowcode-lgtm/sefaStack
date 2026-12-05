"use client";

import {
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

export default function EquityChart({
  series,
}: {
  series: { name: string; data: number[]; color?: string }[];
}) {
  const maxLen = Math.max(0, ...series.map((s) => s.data.length));
  const rows = Array.from({ length: maxLen }, (_, i) => {
    const row: Record<string, number> = { i };
    for (const s of series) row[s.name] = s.data[i] ?? row[s.name] ?? 0;
    return row;
  });

  return (
    <div className="h-72 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={rows}>
          <XAxis dataKey="i" />
          <YAxis />
          <Tooltip />
          <Legend />
          {series.map((s) => (
            <Line
              key={s.name}
              type="monotone"
              dataKey={s.name}
              stroke={s.color}
              strokeWidth={2}
              dot={false}
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
