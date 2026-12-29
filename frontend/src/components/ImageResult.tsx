import { Link } from "react-router-dom";
import { paths } from "../utils/routes";
import type { ImageReport } from "../services/imageDetectionService";

export function Preview({
  url,
  report,
}: {
  url: string;
  report?: ImageReport;
}) {
  const box = report?.selected_face_bounding_box;
  const ratio = report && report.image_info.width / report.image_info.height;
  return (
    <div
      className="image-preview"
      style={
        ratio
          ? {
              width: `min(100%, ${report.image_info.width}px, ${ratio * 48}vh, ${ratio * 480}px)`,
            }
          : undefined
      }
    >
      <img alt="Local preview" src={url} />
      {report && box && (
        <svg
          aria-label="Analyzed face crop"
          viewBox={
            "0 0 " + report.image_info.width + " " + report.image_info.height
          }
          preserveAspectRatio="none"
        >
          <rect
            x={box[0]}
            y={box[1]}
            width={box[2] - box[0]}
            height={box[3] - box[1]}
            vectorEffect="non-scaling-stroke"
            stroke="#50e7ff"
            strokeWidth={2.5}
            fill="none"
          />
        </svg>
      )}
    </div>
  );
}

export function ImageResult({
  report: r,
  historical = false,
}: {
  report: ImageReport;
  historical?: boolean;
}) {
  const { image_info: i, model, thresholds: t } = r;
  const signal = r.findings.find(f => f.finding_type === "signal");
  const whole = r.findings.find(f => f.finding_type === "whole_image");
  const conflict = r.findings.find(f => f.finding_type === "conflict");
  const comparison = r.findings.find(f => f.finding_type === "comparison");
  const ensemble = r.findings.find(f => f.finding_type === "ensemble");
  const fallback = r.findings.find(f => f.finding_type === "fallback");
  return (
    <section className="stack image-report" aria-label="Image analysis report">
      <div>
        <small>
          {r.mode === "general"
            ? "General · Entire image"
            : "Facial · " +
              r.faces_analyzed +
              " analyzed / " +
              r.faces_detected +
              " candidate regions"}
        </small>
        <h2 className={r.classification}>
          {conflict ? "Inconclusive · Signals disagree" : signal?.description ?? r.classification.replaceAll("_", " ")}
        </h2>
        {conflict ? <p>{ensemble ? "The whole-image checks disagree. Review each score below." : comparison ? "The two whole-image detectors disagree." : `Face crop · ${signal?.description}. Check the separate whole-image score below.`}</p>
          : signal && <p>{r.mode === "facial" ? "Face crop" : "Whole image"} · Preliminary label · {r.classification}</p>}
        {fallback && <p className="pilot">{fallback.description}</p>}
        <p className="pilot">{r.limitations[0]}</p>
      </div>
      {r.model_score !== null ? (
        <div>
          <div className="row justify-between">
            <strong>{comparison ? "SDXL detector · " + signal?.description : whole ? "Selected face score" : "Synthetic-class model score"}</strong>
            <strong>{(100 * r.model_score).toFixed(2)}%</strong>
          </div>
          {!comparison && <progress aria-label="Model score" value={r.model_score} max={1} />}
          <p>
            {signal
              ? "Uncalibrated model score · This percentage is not a probability of AI authorship."
              : `Uncalibrated · Preliminary cutoffs ${+(t.low * 100).toFixed(2)}% and ${+(t.high * 100).toFixed(2)}%`}
          </p>
        </div>
      ) : (
        <strong>No model score · No suitable face</strong>
      )}
      {whole && <p className="panel break-all">{whole.description}</p>}
      {comparison && <p className="panel break-all">{comparison.description}</p>}
      {ensemble && <div className="panel stack">
        <strong>Second opinion</strong>
        <p className="break-all">{ensemble.description}</p>
        <small>This model reuses both checks above. A low score can miss AI-generated photos.</small>
      </div>}
      <div className="stack gap-2">
        <strong>Observations</strong>
        {r.findings.filter(f => f !== signal && f !== whole && f !== comparison && f !== ensemble && f !== fallback).map((f, n) => (
          <p key={n}>{f.description}</p>
        ))}
      </div>
      <div>
        <strong>Image details</strong>
        <p>
          {i.width} × {i.height} · {i.format} · {i.color_mode} ·{" "}
          {(i.size_bytes / 1024).toFixed(1)} KB
        </p>
        <p>
          EXIF {i.exif_present ? "present" : "absent"} · Metadata does not
          determine authenticity.
        </p>
        {r.selected_face_bounding_box && (
          <p>
            Analyzed crop (left, top, right, bottom) ·{" "}
            {r.selected_face_bounding_box.join(", ")} px
          </p>
        )}
      </div>
      <div>
        <strong>
          {r.model_score === null
            ? "Configured model · Not run"
            : model.architecture}
        </strong>
        <p>
          {model.name} · {model.device.toUpperCase()}
        </p>
        <small>Revision {model.revision}</small>
        <p>
          {new Date(r.created_at).toUTCString()} ·{" "}
          {r.processing_time_ms.toFixed(0)} ms processing{" "}
          {r.inference_time_ms !== null &&
            " · " + r.inference_time_ms.toFixed(0) + " ms inference"}
        </p>
      </div>
      <div>
        <strong>Limitations</strong>
        {r.limitations.slice(1).map((x) => (
          <p key={x}>{x}</p>
        ))}
      </div>
      {historical ? (
        <p>Uploaded media and face crops are not retained.</p>
      ) : (
        <Link className="accent" to={paths.history}>
          View saved history →
        </Link>
      )}
    </section>
  );
}
