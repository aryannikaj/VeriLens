import type { DocumentReport } from "../services/documentDetectionService";

export function DocumentResult({ report: r }: { report: DocumentReport }) {
  return (
    <section className="stack image-report" aria-label="Document analysis report">
      <div>
        <small>
          {r.document_type} · {r.page_count === null ? "Page count unavailable" : r.page_count + " pages"} ·{" "}
          {r.processing_time_ms.toFixed(1)} ms
        </small>
        <h2 className={r.classification}>{r.classification}</h2>
        <p>{r.limitations[0]}</p>
      </div>
      {r.partial && (
        <div className="panel stack gap-2">
          <strong>Partial analysis</strong>
          {r.warnings.map((w, i) => <p key={i}>{w}</p>)}
        </div>
      )}
      <div className="stack gap-2">
        <h3>Document information</h3>
        <p>{r.extracted_word_count.toLocaleString()} words extracted · {r.analyzed_word_count.toLocaleString()} scored</p>
        <p>{r.ocr_pages.length ? "English OCR on pages " + r.ocr_pages.join(", ") : "No OCR completed"}</p>
      </div>
      <div className="stack gap-2">
        <h3>Metadata and structure</h3>
        {r.findings.map((f, i) => f.severity === "info"
          ? <p key={i}>{f.description}</p>
          : <strong key={i}>Review · {f.description}</strong>)}
      </div>
      <div className="stack gap-2">
        <h3>Text analysis</h3>
        <p>{r.text_score === null ? "No text score" : "Token-weighted score · " + r.text_score.toFixed(4)}</p>
        {r.chunks.length > 0 && (
          <details>
            <summary>View chunk scores ({r.chunks.length})</summary>
            {r.chunks.map((chunk, i) => <p key={i}>Chunk {i + 1} · {chunk.token_count} tokens · {chunk.score.toFixed(4)}</p>)}
          </details>
        )}
        <small className="break-all">{r.models.text}</small>
      </div>
      <div className="stack gap-2">
        <h3>Embedded images</h3>
        <p>{r.analyzed_image_count} of {r.embedded_image_count} candidates scored</p>
        {r.image_scores.map((item) => (
          <p key={item.index}>Image {item.index}{item.page && " · Page " + item.page} · Synthetic image score {item.score.toFixed(4)}</p>
        ))}
        <small className="break-all">{r.models.image}</small>
      </div>
      <div className="stack gap-2">
        <h3>Limitations</h3>
        {r.limitations.slice(1).map((line) => <p key={line}>{line}</p>)}
      </div>
    </section>
  );
}
