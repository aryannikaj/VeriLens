import type { VideoReport } from "../services/videoDetectionService";

export function VideoResult({report: r}: {report: VideoReport}) {
  return (
    <section className="stack image-report" aria-label="Video analysis report">
      <div>
        <small>{r.duration_seconds.toFixed(3)} s · {r.sampled_frames} sampled · {r.usable_frames} usable · {r.skipped_frames} skipped</small>
        <h2 className={r.classification}>{r.classification}</h2>
        <strong>{r.aggregate_score === null ? "No score · No suitable face in sampled frames" :
          "Mean facial score · " + r.aggregate_score.toFixed(4)}</strong>
        {r.swap_score != null && <p>Experimental face-swap score · {r.swap_score.toFixed(4)}</p>}
      </div>
      <div className="stack gap-2">
        {r.limitations.map((line) => <p key={line}>{line}</p>)}
      </div>
      <table aria-label="Sampled frames">
        <thead><tr><th>Time (s)</th><th>Facial score (0–1)</th>{r.swap_score != null && <th>Face-swap score</th>}</tr></thead>
        <tbody>{r.frames.map(f => <tr key={f.timestamp_seconds}>
          <td>{f.timestamp_seconds.toFixed(6)}</td>
          <td>{f.score === null ? "Skipped · No suitable face" : f.score.toFixed(4)}</td>
          {r.swap_score != null && <td>{f.swap_score?.toFixed(4) ?? "—"}</td>}
        </tr>)}</tbody>
      </table>
      <small className="break-all">{r.model_name} · {r.model_version} · {r.processing_time_ms.toFixed(1)} ms</small>
    </section>
  );
}
