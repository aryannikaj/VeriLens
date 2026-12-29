import { useState, useEffect } from "react";

import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  PieChart,
  Pie,
} from "recharts";
import { request } from "../services/api";
import { Cards } from "../components/Shared";
import { History } from "./History";
export { History };
interface Summary {
  total_scans: number;
  human_written: number;
  ai_generated: number;
  authentic: number;
  synthetic: number;
  likely_authentic: number;
  likely_ai_generated: number;
  potentially_manipulated: number;
  inconclusive: number;
  failed: number;
}
interface Stats {
  summary: Summary;
  activity: { date: string; count: number }[];
  distribution: {
    modality: Record<string, number>;
    classification: Record<string, number>;
  };
}
function chart(group: Record<string, number>) {
  return Object.entries(group).map(([k, value], i) => ({
    name: k.replaceAll("_", " "),
    value,
    fill: ["#eb6712", "#479a95", "#8874cb", "#efaf4a", "#ed7699", "#42cc91"][i],
  }));
}
function Distribution({
  title,
  data,
}: {
  title: string;
  data: { name: string; value: number; fill: string }[];
}) {
  return (
    <div className="panel">
      <h3>{title}</h3>
      {!data.length ? (
        <p className="py-6">No analyses in this period.</p>
      ) : (
        <div className="row flex-wrap justify-center">
          <PieChart width={162} height={188}>
            <Pie
              data={data}
              dataKey="value"
              innerRadius={50}
              outerRadius={75}
              stroke="none"
              paddingAngle={2}
            />
            <Tooltip />
          </PieChart>
          <div>
            {data.map((d) => (
              <div key={d.name} className="row justify-between py-1">
                <span>
                  <b style={{ color: d.fill }}>● </b>
                  {d.name}
                </span>
                {d.value}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
export default function Data({ analytics = false }) {
  const [days, set] = useState(7);
  const [stats, show] = useState<Stats>(),
    [error, fail] = useState("");
  useEffect(() => {
    const c = new AbortController();
    const today = Date.now();
    const range =
      "?start_date=" +
      new Date(today - (days - 1) * 86400000).toISOString().slice(0, 10) +
      "&end_date=" + new Date(today).toISOString().slice(0, 10);
    const get = <T,>(end: string) =>
      request<T>("/analytics/" + end, c.signal).then((r) => r.data);
    show(undefined);
    fail("");
    Promise.all([
      get<Summary>("summary" + (analytics ? range : "")),
      get<Stats["activity"]>("activity" + range),
      get<Stats["distribution"]>("distribution" + (analytics ? range : "")),
    ])
      .then(([summary, activity, distribution]) => {
        if (!c.signal.aborted) show({ summary, activity, distribution });
      })
      .catch((e) => {
        if (!c.signal.aborted) fail(e.message);
      });
    return () => c.abort();
  }, [days, analytics]);
  if (error) return <p role="alert">{error}</p>;
  if (!stats) return <p>Loading analytics…</p>;
  const { summary, distribution } = stats;
  const activity = Array.from({ length: days }, (_, i) => {
    const date = new Date(Date.now() - (days - 1 - i) * 86400000)
      .toISOString()
      .slice(0, 10);
    return {
      date: date.slice(5),
      Scans: stats.activity.find((x) => x.date === date)?.count ?? 0,
    };
  });
  const categories = chart(distribution.modality),
    statuses = chart(distribution.classification);
  return (
    <div className="stack">
      {analytics ? (
        <select
          className="self-start"
          aria-label="Date range"
          value={days}
          onChange={(e) => set(+e.target.value)}
        >
          {[7, 14, 30].map((n) => (
            <option value={n} key={n}>
              Last {n} days (UTC)
            </option>
          ))}
        </select>
      ) : (
        <div className="grid grid-cols-2 xl:grid-cols-4 gap-4">
          {[
            "Total scans",
            "Potentially synthetic",
            "Likely authentic / human",
            "Inconclusive",
          ].map((s, i) => (
            <div key={s} className="panel">
              <p>{s}</p>
              <h2
                style={{
                  color: ["#ff822e", "#ff7584", "#37ce9a", "#efaf4a"][i],
                }}
              >
                {
                  [
                    summary.total_scans,
                    summary.synthetic + summary.ai_generated + summary.likely_ai_generated +
                      summary.potentially_manipulated,
                    summary.authentic + summary.human_written + summary.likely_authentic,
                    summary.inconclusive,
                  ][i]
                }
              </h2>
            </div>
          ))}
        </div>
      )}
      <small>
        {analytics ? "Selected dates" : "All time"} · {summary.total_scans} completed · {summary.synthetic + summary.ai_generated + summary.authentic + summary.human_written + summary.likely_ai_generated + summary.potentially_manipulated + summary.likely_authentic} classified · {summary.inconclusive} inconclusive · {summary.failed} failed
      </small>
      <div className={analytics ? "panel" : "contents"}>
        {!analytics && <h3>Last 7 days (UTC)</h3>}
        <div className={analytics ? "" : "panel"}>
          <h3>Detection activity</h3>
          <ResponsiveContainer width="100%" height={220}>
            <LineChart data={activity} margin={{ top: 18, right: 24 }}>
              <CartesianGrid vertical={false} stroke="var(--line)" />
              <XAxis dataKey="date" stroke="var(--muted)" fontSize={11} />
              <YAxis width={28} stroke="var(--muted)" allowDecimals={false} />
              <Tooltip contentStyle={{ background: "var(--card)" }} />
              <Line
                type="monotone"
                dataKey="Scans"
                stroke="#eb6712"
                strokeWidth={3}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>
      <div className={analytics ? "grid xl:grid-cols-2 gap-4" : ""}>
        <Distribution title="Detection categories" data={categories} />
        {analytics && (
          <Distribution title="Result distribution" data={statuses} />
        )}
      </div>
      {!analytics && (
        <>
          <h3>Start an analysis</h3>
          <Cards />
          <History recent />
        </>
      )}
    </div>
  );
}
