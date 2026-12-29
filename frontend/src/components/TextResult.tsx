import type { TextReport } from "../services/textDetectionService";

export function TextResult({ report: r }: { report: TextReport }) {
  const labels = { ai_generated: "AI-generated", human_written: "Human-written", inconclusive: "Inconclusive" };
  return (
    <section className="stack image-report" aria-label="Text analysis report">
      <div>
        <small>
          {r.word_count.toLocaleString()} words · {r.character_count.toLocaleString()} characters ·{" "}
          {r.chunk_count} {r.chunk_count === 1 ? "chunk" : "chunks"} · {r.processing_time_ms.toFixed(1)} ms
        </small>
        <h2 className={r.classification}>{labels[r.classification]}</h2>
        <p className="pilot">This detector can miss modern AI writing or flag human writing. The label is an estimate and cannot establish authorship.</p>
        {r.aggregate_score === null ? (
          <p>No score · {r.reason}</p>
        ) : (
          <>
            <strong>AI text score · {r.aggregate_score.toFixed(4)} / 1</strong>
            <p>Uncalibrated mean weighted by content token count.</p>
          </>
        )}
      </div>
      {r.chunks.length > 0 && (
        <div className="overflow-auto max-h-72">
          <table className="w-full" aria-label="Chunk scores">
            <thead><tr><th>Chunk</th><th>Tokens</th><th>Score</th></tr></thead>
            <tbody>
              {r.chunks.map((chunk, index) => (
                <tr key={index}>
                  <td>{index + 1}</td>
                  <td>{chunk.token_count}</td>
                  <td>{chunk.score.toFixed(4)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <div className="stack gap-2">
        {r.limitations.map((line) => <p key={line}>{line}</p>)}
      </div>
      <small className="break-all">
        {r.reason && "Model not run · "}{r.model_name} · {r.model_version}
      </small>
    </section>
  );
}
