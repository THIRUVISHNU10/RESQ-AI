import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

export function DetectionStatsChart({
  data,
}: {
  data: Array<{ class_name: string; count: number }>;
}) {
  if (!data.length) {
    return (
      <div
        role="status"
        className="flex h-56 items-center justify-center text-xs font-mono text-slate-300"
      >
        No object detections recorded yet.
      </div>
    );
  }
  return (
    <div role="region" aria-label="Object detection counts bar chart" className="h-56 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 12, left: -12, bottom: 4 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
          <XAxis dataKey="class_name" stroke="#cbd5e1" fontSize={11} />
          <YAxis stroke="#cbd5e1" fontSize={11} allowDecimals={false} />
          <Tooltip
            contentStyle={{
              backgroundColor: '#0f172a',
              borderColor: 'rgba(0, 216, 255, 0.3)',
              borderRadius: '8px',
              fontSize: '12px',
              color: '#f8fafc',
            }}
          />
          <Bar dataKey="count" fill="#00d8ff" radius={[4, 4, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function RiskDistributionChart({
  data,
}: {
  data: Array<{ level: string; count: number; color: string }>;
}) {
  const total = data.reduce((acc, d) => acc + d.count, 0);
  if (!total) {
    return (
      <div
        role="status"
        className="flex h-56 items-center justify-center text-xs font-mono text-slate-300"
      >
        No risk assessments calculated yet.
      </div>
    );
  }
  return (
    <div role="region" aria-label="Risk distribution pie chart" className="h-56 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie
            data={data}
            dataKey="count"
            nameKey="level"
            cx="50%"
            cy="50%"
            innerRadius={48}
            outerRadius={78}
            paddingAngle={3}
          >
            {data.map((entry) => (
              <Cell key={entry.level} fill={entry.color} />
            ))}
          </Pie>
          <Tooltip
            contentStyle={{
              backgroundColor: '#0f172a',
              borderColor: 'rgba(0, 216, 255, 0.3)',
              borderRadius: '8px',
              fontSize: '12px',
              color: '#f8fafc',
            }}
          />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}

export function MissionTimelineChart({
  data,
}: {
  data: Array<{ date: string; missions: number; detections: number }>;
}) {
  if (!data.length) {
    return (
      <div
        role="status"
        className="flex h-56 items-center justify-center text-xs font-mono text-slate-300"
      >
        Mission timeline populates once missions are created.
      </div>
    );
  }
  return (
    <div role="region" aria-label="Mission and detection timeline chart" className="h-56 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 8, right: 12, left: -12, bottom: 4 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
          <XAxis dataKey="date" stroke="#cbd5e1" fontSize={11} />
          <YAxis stroke="#cbd5e1" fontSize={11} allowDecimals={false} />
          <Tooltip
            contentStyle={{
              backgroundColor: '#0f172a',
              borderColor: 'rgba(0, 216, 255, 0.3)',
              borderRadius: '8px',
              fontSize: '12px',
              color: '#f8fafc',
            }}
          />
          <Line
            type="monotone"
            dataKey="detections"
            stroke="#00d8ff"
            strokeWidth={2}
            dot={{ r: 3 }}
          />
          <Line
            type="monotone"
            dataKey="missions"
            stroke="#facc15"
            strokeWidth={2}
            dot={{ r: 3 }}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
