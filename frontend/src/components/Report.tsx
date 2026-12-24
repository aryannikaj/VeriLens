import { useState } from "react";
import { results } from "../services/demo";
import type { Result } from "../types";
export function Report({ result }: { result?: Result }) {
  const [index, set] = useState(0);
  const r = result ?? results[index];
  return (
    <div className="stack mt-5">
      <strong>Sample report · Demonstration only</strong>
      {!result && (
        <select
          aria-label="Sample result"
          value={index}
          onChange={(e) => set(+e.target.value)}
        >
          {results.map((x, i) => (
            <option key={i} value={i}>
              {x.status}
            </option>
          ))}
        </select>
      )}
      <h3 style={{ color: r.color }}>{r.status}</h3>
      <div>Risk · {r.risk}</div>
      {r.score !== null && (
        <>
          Model suspicion score · {r.score}%
          <progress
            max="100"
            value={r.score}
            style={{ accentColor: r.color }}
          />
        </>
      )}
      <p>{r.finding}</p>
      <small>Example model v1 · Pattern analysis · Processing time 1.4 s</small>
    </div>
  );
}
