import type { VideoReport } from "../services/videoDetectionService";
import { ScanLine } from "lucide-react";

function VideoSummary({report: r}: {report: VideoReport}) {
  const method = r.general && "median_score" in r.general ? "Median" : "Mean";
  const score = r.general ? (r.general.median_score ?? r.general.mean_score) : r.mode === "general" ? r.aggregate_score : null;
  const count = r.general?.analyzed_frames ?? r.usable_frames;
  const limited = r.facial && r.facial.status !== "unavailable" &&
    (r.facial.analyzed_frames < 3 || r.facial.analyzed_frames * 2 < r.sampled_frames);
  if (score == null || !count) return <h2 className={r.classification}>{r.classification}</h2>;
  // Descriptive display band only. Never change the stored verdict.
  const samples = r.frames.flatMap(f => {
    const value = r.general ? f.general_score : f.score;
    return value == null ? [] : [{value, time: f.timestamp_seconds}];
  });
  const lowCount = samples.filter(s => s.value <= 0.1).length;
  const peak = samples.reduce((a, b) => b.value > a.value ? b : a, samples[0]);
  const mixed = lowCount > 0 && peak?.value >= 0.8;
  const enough = count === r.sampled_frames && count >= 3;
  const low = enough && score <= 0.1;
  const high = enough && score >= 0.9;
  const highCount = samples.filter(s => s.value >= 0.9).length;
  return (
    <div className="video-summary" data-low={low} data-high={high} role="status">
      <div className="video-score">
        <div>
          <span className="video-kicker"><ScanLine size={18} aria-hidden /> Whole-frame analysis</span>
          <h2>{high ? "Strong signs of AI-generated video" : low ? "Low AI-generation signal" : mixed ? "Mixed frame scores" : "Unclear whether AI was used"}</h2>
          <span>{count} of {r.sampled_frames} sampled frames scored</span>
        </div>
        <div>
          <strong>{(score * 100).toFixed(2)}%</strong>
          <span>{method} model score</span>
        </div>
      </div>
      <div className="video-context">
        {mixed && <p><b>Mixed frame scores</b> · Some samples scored much higher than others.</p>}
        {high && <p><b>{highCount} of {samples.length} frames scored 90% or higher.</b> The detector found patterns common in AI-generated images.</p>}
        {!high && peak && <p><b>{lowCount} of {samples.length} scored frames at or below 10%.</b>{" "}
          Highest score: {(peak.value * 100).toFixed(2)}% at {peak.time.toFixed(2)} s.</p>}
        {limited && <p><b>Insufficient facial evidence</b> · {r.facial?.analyzed_frames} of {r.sampled_frames} samples had a usable face.</p>}
        <p>Overall verdict: <b>{r.classification}</b>. The score measures the strength of the signal. It cannot prove how the video was made.</p>
        {low && <p>“Low” describes a {method.toLowerCase()} score of 10% or less across the sampled frames.</p>}
      </div>
    </div>
  );
}

export function VideoResult({report: r}: {report: VideoReport}) {
  if (r.general || r.facial) {
    return (
      <section className="stack image-report" aria-label="Video analysis report">
        <header>
          <small>{r.duration_seconds.toFixed(3)} s · {r.sampled_frames} sampled · {r.processing_time_ms.toFixed(1)} ms</small>
          <VideoSummary report={r} />
          {r.partial && <strong role="status">{(!r.general || r.general.status === "unavailable") && (!r.facial || r.facial.status === "unavailable")
            ? "Analysis unavailable" : "Partial analysis"}</strong>}
          {r.warnings?.map(line => <p key={line}>{line}</p>)}
          <p>Uncalibrated model scores (0–1). {r.aggregation}</p>
        </header>
        {(["general", "facial"] as const).map(key => {
          const signal = r[key];
          if (!signal) return null;
          const value = signal.median_score ?? signal.mean_score;
          const method = "median_score" in signal ? "Median" : "Mean";
          const face = key === "facial";
          const title = face ? "Facial deepfake detection" : "Whole-frame AI image detection";
          return (
            <section className="stack gap-2" key={key} aria-label={title}>
              <h3>{title}</h3>
              {face && signal.analyzed_frames > 0 && signal.analyzed_frames * 2 < r.sampled_frames &&
                <p><b>Limited face coverage.</b> Facial scores describe only {signal.analyzed_frames} of {r.sampled_frames} samples. Real faces can also score high.</p>}
              <strong>{value == null
                ? (signal.status === "no_faces" ? "No suitable face detected" : "Unavailable")
                : method + (face ? " facial score · " : " full-frame score · ") + value.toFixed(4)}</strong>
              <small>{signal.analyzed_frames} frames analyzed · {signal.skipped_frames} skipped
                {face && signal.faces_analyzed != null && " · " + signal.faces_analyzed + " faces analyzed"}
                {signal.status === "partial" && " · Partial"}</small>
              {face && r.swap_score != null && <p>Experimental face-swap score · {r.swap_score.toFixed(4)}</p>}
              <table aria-label={title + " samples"}>
                <thead><tr><th>Time (s)</th><th>Score</th>{face && r.swap_score != null && <th>Face-swap</th>}</tr></thead>
                <tbody>{r.frames.map((f, i) => <tr key={f.timestamp_seconds + "-" + i}>
                  <td>{f.timestamp_seconds.toFixed(6)}</td>
                  <td>{(face ? f.facial_score : f.general_score)?.toFixed(4) ??
                    (face && f.facial_status === "no_face" ? "Skipped · No face" : "Unavailable")}</td>
                  {face && r.swap_score != null && <td>{f.swap_score?.toFixed(4) ?? "—"}</td>}
                </tr>)}</tbody>
              </table>
              <small className="break-all">{signal.model_name} · {signal.model_version}</small>
            </section>
          );
        })}
        {r.limitations.map(line => <p key={line}>{line}</p>)}
      </section>
    );
  }
  // Earlier reports stored only one signal.
  const general = r.mode === "general";
  return (
    <section className="stack image-report" aria-label="Video analysis report">
      <div>
        <small>{general ? "Full frames" : "Face only"} · {r.duration_seconds.toFixed(3)} s · {r.sampled_frames} sampled · {r.usable_frames} usable · {r.skipped_frames} skipped</small>
        <VideoSummary report={r} />
        {!general && r.usable_frames > 0 && r.usable_frames * 2 < r.sampled_frames &&
          <p className="inconclusive"><strong>Limited face coverage</strong> · Most samples were skipped. These scores cannot establish whether the clip is genuine.</p>}
        <strong>{r.aggregate_score === null ? "No score · No suitable face in sampled frames" :
          (general ? "Mean full-frame score · " : "Mean facial score · ") + r.aggregate_score.toFixed(4)}</strong>
        {r.swap_score != null && <p>Experimental face-swap score · {r.swap_score.toFixed(4)}</p>}
      </div>
      <div className="stack gap-2">
        {r.limitations.map((line) => <p key={line}>{line}</p>)}
      </div>
      <table aria-label="Sampled frames">
        <thead><tr><th>Time (s)</th><th>{general ? "Full-frame" : "Facial"} score (0–1)</th>{r.swap_score != null && <th>Face-swap score</th>}</tr></thead>
        <tbody>{r.frames.map((f, i) => <tr key={f.timestamp_seconds + "-" + i}>
          <td>{f.timestamp_seconds.toFixed(6)}</td>
          <td>{f.score === null ? "Skipped · No suitable face" : f.score.toFixed(4)}</td>
          {r.swap_score != null && <td>{f.swap_score?.toFixed(4) ?? "—"}</td>}
        </tr>)}</tbody>
      </table>
      <small className="break-all">{r.model_name} · {r.model_version} · {r.processing_time_ms.toFixed(1)} ms</small>
    </section>
  );
}
