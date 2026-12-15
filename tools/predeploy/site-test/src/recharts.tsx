// recharts ساختگی: فقط RadialBar (گیج) واقعاً رسم می‌شود؛ بقیه قاب خالی — برای اسکرین‌شات متن و رنگ گیج کافی است
import React from 'react';
const Box = ({ children }: any) => <div style={{ width: '100%', height: '100%' }}>{children}</div>;
export const ResponsiveContainer = Box;
export function RadialBarChart({ data, startAngle = 220, endAngle = -40 }: any) {
  const v = Math.max(0, Math.min(100, data?.[0]?.value ?? 0)); const fill = data?.[0]?.fill ?? '#888';
  const R = 42, C = 50, sweep = startAngle - endAngle;
  const pt = (deg: number) => { const r = (deg * Math.PI) / 180; return [C + R * Math.cos(r), C - R * Math.sin(r)]; };
  const arc = (from: number, to: number) => { const [x1, y1] = pt(from), [x2, y2] = pt(to); return `M ${x1} ${y1} A ${R} ${R} 0 ${from - to > 180 ? 1 : 0} 1 ${x2} ${y2}`; };
  return (<svg viewBox="0 0 100 100" width="100%" height="100%">
    <path d={arc(startAngle, endAngle)} stroke="rgba(128,128,128,.18)" strokeWidth="9" fill="none" strokeLinecap="round" />
    {v > 0 && <path d={arc(startAngle, startAngle - (sweep * v) / 100)} stroke={fill} strokeWidth="9" fill="none" strokeLinecap="round" />}
  </svg>);
}
const Nil = () => null;
export const PolarAngleAxis = Nil, RadialBar = Nil, Tooltip = Nil, Legend = Nil, CartesianGrid = Nil, XAxis = Nil, YAxis = Nil,
  Bar = Nil, Line = Nil, Area = Nil, Pie = Nil, Cell = Nil, ReferenceLine = Nil, LabelList = Nil, Scatter = Nil, ZAxis = Nil,
  Brush = Nil, Radar = Nil, PolarGrid = Nil, PolarRadiusAxis = Nil, ReferenceArea = Nil, Label = Nil, Sector = Nil, Rectangle = Nil, Text = Nil;
export const BarChart = Box, LineChart = Box, AreaChart = Box, PieChart = Box, ComposedChart = Box, ScatterChart = Box, RadarChart = Box, Treemap = Box, FunnelChart = Box, Funnel = Box;
