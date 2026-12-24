import type { ScreenshotReport } from "../services/screenshotDetectionService";

export function ScreenshotResult({ report: r }: { report: ScreenshotReport }) {
  const scores = [
    ["Whole image", r.image_score, r.image_model_status, r.models.image],
    ["OCR text", r.text_score, r.text_model_status, r.models.text],
  ] as const;
  return (
    <section className="stack image-report" aria-label="Screenshot analysis report">
      <div>
        <small>{r.format} · {r.width} × {r.height} px · {r.processing_time_ms.toFixed(1)} ms</small>
        <h2 className={r.classification}>{r.classification}</h2>
        <p>{r.limitations[0]}</p>
      </div>
      {r.partial && (
        <div className="panel stack gap-2">
          <strong>Partial analysis</strong>
          {r.warnings.map((warning) => <p key={warning}>{warning}</p>)}
        </div>
      )}
      <div className="stack gap-2">
        <h3>Visible text</h3>
        <p>English OCR · {r.ocr_available ? "Available · " + r.ocr_status.replaceAll("_", " ") : "Unavailable"}</p>
        {r.extracted_character_count !== null && (
          <p>{r.extracted_word_count} words · {r.extracted_character_count} characters recognized</p>
        )}
      </div>
      <div className="grid sm:grid-cols-2 gap-4">
        {scores.map(([name, score, state, model]) => (
          <div key={name} className="panel stack gap-2 min-w-0">
            <h3>{name}</h3>
            <strong>{score === null ? "No score" : "Model score · " + score.toFixed(4)}</strong>
            <p>Model · {state.replaceAll("_", " ")}</p>
            {model && <small className="break-all">{model}</small>}
          </div>
        ))}
      </div>
      <div className="stack gap-2">
        <h3>Limitations</h3>
        {r.limitations.slice(1).map((line) => <p key={line}>{line}</p>)}
      </div>
    </section>
  );
}
