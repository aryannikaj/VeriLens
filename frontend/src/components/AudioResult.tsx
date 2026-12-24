import type { AudioReport } from "../services/audioDetectionService";

export function AudioResult({ report: r }: { report: AudioReport }) {
  return (
    <section className="stack image-report" aria-label="Speech analysis report">
      <div>
        <small>
          {r.duration_seconds.toFixed(3)} s · {r.sample_rate / 1000} kHz mono ·{" "}
          {r.processing_time_ms.toFixed(1)} ms processing time
        </small>
        <h2 className={r.classification}>{r.classification}</h2>
        <strong>Synthetic speech score · {r.model_score.toFixed(4)} / 1</strong>
        {r.conversion_score != null && (
          <div className="panel stack gap-2 mt-3">
            <strong>Voice conversion score · {r.conversion_score.toFixed(4)} / 1</strong>
            <p>Experimental check for RVC-style conversions. The two scores measure different patterns and can disagree.</p>
            <small>VeriLens speech probe · {r.conversion_revision}</small>
          </div>
        )}
        <p>Mean across {r.segments_analyzed} analyzed section(s) · {r.segments_skipped} skipped</p>
      </div>
      <div className="stack gap-2">
        {r.limitations.map((line) => <p key={line}>{line}</p>)}
      </div>
      <small className="break-all">{r.model_name} · {r.model_version}</small>
    </section>
  );
}
