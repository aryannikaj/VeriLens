import { ScreenshotResult } from "../components/ScreenshotResult";
import type { ScreenshotReport } from "../services/screenshotDetectionService";
import { DocumentResult } from "../components/DocumentResult";
import type { DocumentReport } from "../services/documentDetectionService";
import { TextResult } from "../components/TextResult";
import type { TextReport } from "../services/textDetectionService";
import { AudioResult } from "../components/AudioResult";
import type { AudioReport } from "../services/audioDetectionService";
import { VideoResult } from "../components/VideoResult";
import type { VideoReport } from "../services/videoDetectionService";
import { ImageResult } from "../components/ImageResult";
import type { ImageReport } from "../services/imageDetectionService";
import { useEffect, useRef } from "react";
export interface Item {
  id: string;
  modality: string;
  status: string;
  original_filename: string | null;
  classification: string | null;
  created_at: string;
}
export interface Detail extends Item {
  model_name: string | null;
  model_version: string | null;
  model_score: number | null;
  score_type: string | null;
  processing_time_ms: number | null;
  metadata:
    | ScreenshotReport
    | Omit<DocumentReport, "findings">
    | TextReport
    | AudioReport
    | VideoReport
    | Omit<ImageReport, "findings">
    | { mode?: string; reason?: string }
    | null;
  findings: {
    description: string;
    severity: string;
    finding_type: string;
    evidence: {
      timestamp?: number;
      page_number?: number;
      bounding_box?: number[];
    } | null;
  }[];
}

function Evidence({ detail }: { detail: Detail }) {
  return (
    <>
      {detail.modality === "screenshot" &&
      detail.metadata &&
      "ocr_status" in detail.metadata ? (
        <ScreenshotResult report={detail.metadata} />
      ) : detail.modality === "document" &&
        detail.metadata &&
        "document_type" in detail.metadata ? (
        <DocumentResult
          report={{ ...detail.metadata, findings: detail.findings }}
        />
      ) : detail.modality === "text" &&
        detail.metadata &&
        "chunk_count" in detail.metadata ? (
        <TextResult report={detail.metadata} />
      ) : detail.modality === "audio" &&
        detail.metadata &&
        "segments_analyzed" in detail.metadata ? (
        <AudioResult report={detail.metadata} />
      ) : detail.modality === "video" &&
        detail.metadata &&
        "frames" in detail.metadata ? (
        <VideoResult report={detail.metadata} />
      ) : detail.modality === "image" &&
        detail.metadata &&
        "image_info" in detail.metadata ? (
        <ImageResult
          historical
          report={{
            ...detail.metadata,
            findings: detail.findings,
          }}
        />
      ) : (
        detail.metadata &&
        "reason" in detail.metadata && <p>{detail.metadata.reason}</p>
      )}
    </>
  );
}

export function SavedReport({ detail }: { detail: Detail }) {
  const article = useRef<HTMLElement>(null);
  // A modal is a clipped, fixed layer. Print only its expanded report in normal flow.
  useEffect(() => {
    let copy: HTMLElement | undefined;
    function reset() {
      copy?.remove();
    }
    function prepare() {
      if (!article.current?.closest("dialog[open]")) return;
      reset();
      copy = article.current.cloneNode(true) as HTMLElement;
      copy.classList.add("report-print");
      copy.querySelectorAll("details").forEach((el) => (el.open = true));
      document.body.append(copy);
    }
    window.addEventListener("beforeprint", prepare);
    window.addEventListener("afterprint", reset);
    return () => {
      reset();
      window.removeEventListener("beforeprint", prepare);
      window.removeEventListener("afterprint", reset);
    };
  }, []);
  const d = detail;
  const completed = d.status === "completed";
  const partial = d.metadata && "partial" in d.metadata && d.metadata.partial;
  const separate = d.modality === "document" || d.modality === "screenshot";
  return (
    <article
      ref={article}
      className="stack break-words"
      aria-label="Saved report"
    >
      <header>
        <small>
          VeriLens AI ·{" "}
          {new Date(d.created_at)
            .toISOString()
            .replace("T", " ")
            .replace("Z", " UTC")}
        </small>
        <h2 className="capitalize">{d.modality} report</h2>
        {d.original_filename && <p>{d.original_filename}</p>}
        <small className="break-all">{d.id}</small>
      </header>
      <dl className="grid grid-cols-2 gap-3">
        <div>
          <dt>Status</dt>
          <dd className="capitalize">
            {d.status}
            {completed && partial && " · Partial coverage"}
          </dd>
        </div>
        <div>
          <dt>Classification</dt>
          <dd className="capitalize">
            {completed && d.classification
              ? d.classification.replaceAll("_", " ")
              : "Unavailable"}
          </dd>
        </div>
        <div>
          <dt>Processing time</dt>
          <dd>
            {d.processing_time_ms === null
              ? "Unavailable"
              : d.processing_time_ms + " ms"}
          </dd>
        </div>
        <div>
          <dt>Score</dt>
          <dd>
            {completed && d.model_score !== null
              ? d.model_score.toFixed(4)
              : completed && separate
                ? "See individual checks"
                : "Unavailable"}
          </dd>
        </div>
      </dl>
      {completed && d.score_type && (
        <p>Score type · {d.score_type.replaceAll("_", " ")}</p>
      )}
      {d.model_name && (
        <small className="break-all">
          {separate ? "Pipeline" : "Configured model"} · {d.model_name}
          {d.model_version && " · Revision " + d.model_version}
        </small>
      )}
      {completed && (
        <p>
          Scores are uncalibrated. Automated checks cannot establish
          authenticity.
        </p>
      )}
      {completed ? (
        <Evidence detail={d} />
      ) : (
        d.metadata && "reason" in d.metadata && <p>{d.metadata.reason}</p>
      )}
      {d.findings.map((f, i) => {
        const e = f.evidence;
        const described =
          completed &&
          d.metadata &&
          ("image_info" in d.metadata || "document_type" in d.metadata);
        if (
          described &&
          e?.timestamp == null &&
          e?.page_number == null &&
          !e?.bounding_box
        )
          return null;
        return (
          <div key={i}>
            <strong>{f.description}</strong>
            {e?.timestamp != null && <p>Timestamp · {e.timestamp} s</p>}
            {e?.page_number != null && <p>Page {e.page_number}</p>}
            {e?.bounding_box && (
              <p>Bounding box · {e.bounding_box.join(", ")}</p>
            )}
          </div>
        );
      })}
    </article>
  );
}
