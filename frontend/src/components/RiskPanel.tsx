import { Activity } from "lucide-react";
import type { Session } from "../types/simulation";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
} from "recharts";
export function RiskPanel({ session: s }: { session: Session }) {
  const tone =
    s.state === "PROTECTION_UNAVAILABLE" || s.state === "INSUFFICIENT_EVIDENCE" ? "#f4c16e" : s.risk >= 60
      ? "#ff887d"
      : (s?.risk ?? 0) >= 20
        ? "#f4c16e"
        : "#60e1c3";
  return (
    <article>
      <h2>
        <Activity /> Risk assessment
      </h2>
      <div className="score">
        <strong style={{ color: tone }}>{s.risk}</strong>
        <span>/ 100</span>
        <b style={{ color: tone }}>{s.state.replaceAll("_", " ")}</b>
      </div>
      <progress max={100} value={s.risk} style={{ accentColor: tone }} />
      <label>RISK HISTORY · PEAK {s.peak}</label>
      <ResponsiveContainer width="100%" height={155}>
        <AreaChart
          data={[
            ...(s.history.length < 80 ? [{ turn: 0, risk: 0 }] : []),
            ...s.history,
          ]}
        >
          <XAxis dataKey="turn" stroke="#8398ac" />
          <YAxis domain={[0, 100]} width={32} stroke="#8398ac" />
          <Tooltip />
          <Area
            dataKey="risk"
            stroke="#58dbc5"
            fill="#194849"
            isAnimationActive={false}
          />
        </AreaChart>
      </ResponsiveContainer>
      <small>
        Deterministic heuristic score; rule confidence is not a calibrated
        probability.
      </small>
      {s.hint && <p>{s.hint}</p>}
    </article>
  );
}
