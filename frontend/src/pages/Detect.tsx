import { ScreenshotResult } from "../components/ScreenshotResult";
import { detectScreenshot, type ScreenshotReport } from "../services/screenshotDetectionService";
import { DocumentResult } from "../components/DocumentResult";
import { detectDocument, type DocumentReport } from "../services/documentDetectionService";
import { TextResult } from "../components/TextResult";
import { detectText, type TextReport } from "../services/textDetectionService";
import { AudioResult } from "../components/AudioResult";
import { detectAudio, type AudioReport } from "../services/audioDetectionService";
import { VideoResult } from "../components/VideoResult";
import { detectVideo, type VideoReport } from "../services/videoDetectionService";
import { ImageResult, Preview } from "../components/ImageResult";
import {
  detectImage,
  type ImageMode,
  type ImageReport,
} from "../services/imageDetectionService";
import { useState, useRef, useEffect } from "react";
import { CloudUpload, ScanLine, Lock } from "lucide-react";
import type { Module } from "../types";
import { usePreview } from "../hooks/usePreview";

export function Detect({ m }: { m: Module }) {
  const { input, error, busy, choose } = usePreview(m);
  const [msg, say] = useState("");
  const [text, write] = useState("");
  const [drag, highlight] = useState(false);
  const picker = useRef<HTMLInputElement>(null);
  const words = text.match(/[^\p{White_Space}\u001c-\u001f]+/gu)?.length || 0;
  const characters = Array.from(text).length;
  const tooLong = words > 5000 || characters > 50000;
  const screenshot = m.name === "Screenshot";
  const documentInput = m.name === "Document";
  const typing = m.name === "Text";
  const audio = m.name === "Audio";
  const video = m.name === "Video";
  const image = m.name === "Image";
  const [crop, setCrop] = useState(false);
  const [mode, setMode] = useState<ImageMode>("general"),
    [report, setReport] = useState<ScreenshotReport | DocumentReport | TextReport | ImageReport | AudioReport | VideoReport>(),
    [running, run] = useState(false);
  const active = useRef<AbortController | null>(null);
  useEffect(() => () => active.current?.abort(), []);
  async function analyze() {
    if (active.current || busy || tooLong) return;
    if (typing && !words) {
      say("Enter some text first.");
      return;
    }
    if (!typing && !input) {
      say("Choose a valid file first.");
      return;
    }
    const controller = (active.current = new AbortController());
    say("");
    setReport(undefined);
    run(true);
    try {
      if (typing) {
        const result = await detectText(text, controller.signal);
        if (!controller.signal.aborted) setReport(result.data);
        return;
      }
      if (!input) return;
      const result = screenshot
        ? await detectScreenshot(input.file, controller.signal)
        : documentInput
        ? await detectDocument(input.file, controller.signal)
        : audio
        ? await detectAudio(input.file, controller.signal)
        : video
          ? await detectVideo(input.file, controller.signal)
          : await detectImage(input.file, mode === "facial" && crop ? "facial_crop" : mode, controller.signal);
      if (!controller.signal.aborted) setReport(result.data);
    } catch (e) {
      if (!controller.signal.aborted) say((e as Error).message);
    } finally {
      if (active.current === controller) {
        active.current = null;
        run(false);
      }
    }
  }
  function change(f?: File) {
    if (running) return;
    setReport(undefined);
    say("");
    choose(f);
  }
  return (
    <div className="max-w-4xl mx-auto stack">
      <div className="panel stack">
        <h2>{m.name} Detection</h2>
        {image ? (
          <fieldset disabled={running} className="stack gap-2">
            <legend className="mb-2">Detection mode</legend>
            <div className="mode-options">
              {(["general", "facial"] as const).map((key) => (
                <button
                  key={key}
                  aria-pressed={mode === key}
                  onClick={() => {
                    setMode(key);
                    setCrop(false);
                    setReport(undefined);
                    say("");
                  }}
                >
                  {key === "general"
                    ? "AI-Generated Image Detection"
                    : "Facial Deepfake Detection"}
                </button>
              ))}
            </div>
            {mode === "facial" && (
              <label className="row">
                <input type="checkbox" checked={crop} onChange={e => {
                  setCrop(e.target.checked);
                  setReport(undefined);
                  say("");
                }} />
                Use experimental classifier for 256 × 256 face crops only
              </label>
            )}
            <small>
              {mode === "general"
                ? "Analyze the entire image."
                : crop ? "Score the selected face crop only."
                : "The cyan box marks the face scored. A separate check looks for AI generation across the whole image."}
            </small>
          </fieldset>
        ) : documentInput ? (
          <small>PDF up to 10 pages · DOCX pagination varies · English OCR</small>
        ) : typing ? (
          <small>Experimental · English · At least 30 words for scoring</small>
        ) : audio ? (
          <small>Experimental · Speech only · 2.5–30 seconds</small>
        ) : video ? <small>Experimental · Up to 10 sampled frames · No audio or motion analysis</small> : (
          <small>Whole-image analysis · English OCR · Separate text scoring</small>
        )}
        <p>
          {image
            ? "Experimental classifier · A low score cannot verify authenticity."
            : m.description}
        </p>
        {typing ? (
          <>
            <textarea
              disabled={running}
              rows={10}
              placeholder="Type or paste text here…"
              aria-label="Text to review"
              value={text}
              onChange={(e) => {
                setReport(undefined);
                write(e.target.value);
                say("");
              }}
            />
            <div className="row justify-between">
              <span>
                {words.toLocaleString()} / 5,000 words ·{" "}
                {characters.toLocaleString()} / 50,000 characters
              </span>
              <button
                disabled={running}
                onClick={() => {
                  setReport(undefined);
                  write("");
                  say("");
                }}
              >
                Clear text
              </button>
            </div>
          </>
        ) : (
          <>
            <input
              hidden
              type="file"
              ref={picker}
              accept={m.formats
                .toLowerCase()
                .split(" ")
                .map((x) => "." + x)
                .join(",")}
              onChange={(e) => {
                if (e.target.files?.length) change(e.target.files[0]);
                e.target.value = "";
              }}
            />
            <button
              disabled={running}
              className={"drop " + (drag ? "active" : "")}
              onClick={() => picker.current?.click()}
              onDragOver={(e) => {
                e.preventDefault();
                highlight(true);
              }}
              onDragLeave={() => highlight(false)}
              onDrop={(e) => {
                e.preventDefault();
                highlight(false);
                change(e.dataTransfer.files[0]);
              }}
            >
              <CloudUpload size={36} />
              {busy
                ? "Reading file…"
                : input
                  ? "Replace file"
                  : "Drop a file here or browse"}
              <small>
                {m.formats} · Up to {m.mb} MB{" "}
                {m.seconds && " · " + m.seconds + " seconds"}
              </small>
            </button>
            {input && (
              <>
                <div className="row justify-between">
                  <span className="break-all">
                    {input.file.name} · {(input.file.size / 1024).toFixed(1)} KB
                    · {input.info}
                  </span>
                  <button disabled={running} onClick={() => change()}>
                    Remove
                  </button>
                </div>
                {m.name === "Audio" ? (
                  <audio controls src={input.url} />
                ) : m.name === "Video" ? (
                  <video controls src={input.url} />
                ) : documentInput ? (
                  <p>{input.info} selected. Active document content stays closed.</p>
                ) : (
                  <Preview url={input.url} report={report?.modality === "image" ? report : undefined} />
                )}
              </>
            )}
          </>
        )}
        {(error || tooLong) && (
          <p className="error" role="alert">
            {error ||
              (words > 5000
                ? "Reduce your text to 5,000 words."
                : "Reduce your text to 50,000 characters.")}
          </p>
        )}
        <p className="row">
          <Lock size={15} />
          {image
            ? "Analyze sends this image to the local API. The report and filename are saved. The image is discarded."
            : documentInput ? "The local API saves the report and filename. Document contents and images are discarded."
            : typing ? "Analyze sends text to the local API. Only the report is saved. Your writing is discarded."
            : audio ? "Analyze sends the recording to the local API. The report and filename are saved. The recording is discarded."
            : video ? "Analyze sends this video to the local API. Only the report and filename are saved. Video and frames are discarded." : "The local API saves the filename and report. The screenshot and recognized text are discarded."}
        </p>
        <button
          className="primary btn"
          disabled={busy || tooLong || running}
          onClick={analyze}
        >
          <ScanLine size={18} className={running ? "animate-pulse" : ""} />
          {running ? "Analyzing locally…" : "Analyze"}
        </button>
        {running && (
          <button onClick={() => {
            active.current?.abort();
            say("Stopped waiting. The server may still finish the scan. Check history before retrying.");
          }}>Stop waiting</button>
        )}
        <div role="status">
          {msg}
        </div>
        {report?.modality === "screenshot" && <ScreenshotResult report={report} />}
        {report?.modality === "document" && <DocumentResult report={report} />}
        {report?.modality === "text" && <TextResult report={report} />}
        {report?.modality === "image" && <ImageResult report={report} />}
        {report?.modality === "audio" && <AudioResult report={report} />}
        {report?.modality === "video" && <VideoResult report={report} />}
      </div>

    </div>
  );
}
