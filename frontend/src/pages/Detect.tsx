import { NavLink } from "react-router-dom";
import { detect, modules } from "../utils/routes";
import { TextResult } from "../components/TextResult";
import { detectText, type TextReport } from "../services/textDetectionService";
import { VideoResult } from "../components/VideoResult";
import {
  detectVideo,
  type VideoReport,
} from "../services/videoDetectionService";
import { ImageResult, Preview } from "../components/ImageResult";
import {
  detectImage,
  type ImageMode,
  type ImageReport,
} from "../services/imageDetectionService";
import { useState, useRef, useEffect } from "react";
import { ArrowUp, ScanLine, Lock } from "lucide-react";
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
  const typing = m.name === "Text";
  const video = m.name === "Video";
  const image = m.name === "Image";
  const [videoMode, setVideoMode] = useState<"combined" | "general">("combined");
  const [crop, setCrop] = useState(false);
  const [review, setReview] = useState(false);
  const [mode, setMode] = useState<ImageMode>("general"),
    [report, setReport] = useState<
      | TextReport
      | ImageReport
      | VideoReport
    >(),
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
      const result = video
              ? await detectVideo(input.file, videoMode, controller.signal)
              : await detectImage(
                  input.file,
                  crop
                    ? mode === "facial"
                      ? "facial_crop"
                      : "portrait_256"
                    : review && mode === "general" ? "general_review" : mode,
                  controller.signal,
                );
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
  const submit = (
    <button
      className="primary btn submit-analysis"
      disabled={busy || tooLong || running}
      onClick={analyze}
    >
      <ScanLine size={18} className={running ? "animate-pulse" : ""} />
      {running ? (
        "Analyzing locally…"
      ) : (
        <>
          <span>Analyze</span> {m.name.toLowerCase()}
        </>
      )}
    </button>
  );
  return (
    <div className="analysis">
      <nav className="tool-tabs" aria-label="Analysis tools">
        {modules.map((tool) => (
          <NavLink key={tool.name} to={detect(tool)}>
            <tool.icon size={21} />
            {tool.name}
          </NavLink>
        ))}
      </nav>
      <div className="analysis-form">
        {typing ? (
          <small>Experimental · English · At least 30 words for scoring</small>
        ) : video ? (
          <small>
            Experimental · Up to 10 sampled frames · No audio or motion analysis
          </small>
        ) : null}
        {!image && <p>{m.description}</p>}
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
              className={
                "drop " + (drag ? "active " : "") + (input ? "compact" : "")
              }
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
              {!input && (
                <span className="file-art">
                  <ArrowUp size={36} />
                </span>
              )}
              <strong>
                {busy
                  ? "Reading file…"
                  : input
                    ? "Replace file"
                    : "Drop " +
                      (image ? "an " : "a ") +
                      m.name.toLowerCase() +
                      " here"}
              </strong>
              {!input && <span className="btn">Choose file</span>}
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
                {video ? (
                  <video controls src={input.url} />
                ) : (
                  <Preview
                    url={input.url}
                    report={report?.modality === "image" ? report : undefined}
                  />
                )}
              </>
            )}
          </>
        )}
        {(image || video) && (
          <>
            <div className="analysis-controls">
              <fieldset disabled={running} className="mode-select">
                <legend className="sr-only">Detection mode</legend>
                <span>Mode</span>
                <div className="mode-options">
                  {video ? (["combined", "general"] as const).map(key => (
                    <button key={key} aria-pressed={videoMode === key}
                      onClick={() => {
                        setVideoMode(key);
                        setReport(undefined);
                        say("");
                      }}>
                      {key === "combined" ? "Full frames + faces" : "Full frames only"}
                    </button>
                  )) : (["general", "facial"] as const).map((key) => (
                    <button
                      key={key}
                      aria-pressed={mode === key}
                      onClick={() => {
                        setMode(key);
                        setCrop(false);
                        setReview(false);
                        setReport(undefined);
                        say("");
                      }}
                    >
                      {key === "general" ? "Entire image" : "Face only"}
                    </button>
                  ))}
                </div>
              </fieldset>
              {submit}
            </div>
            {video ? <p>{videoMode === "combined"
              ? "Checks each full frame and separately scores the largest suitable face when present."
              : "Checks the entire scene in every sample without running face detection."}</p> :
            <details className="crop-settings">
              <summary>
                Advanced options{crop && " · Crop classifier enabled"}{review && " · Second opinion enabled"}
              </summary>
              <label className="row">
                <input
                  type="checkbox"
                  disabled={running}
                  checked={crop}
                  onChange={(e) => {
                    setCrop(e.target.checked);
                    setReview(false);
                    setReport(undefined);
                    say("");
                  }}
                />
                {mode === "general"
                  ? "Always use Portrait256 for a 256 × 256 JPEG face crop"
                  : "Use experimental classifier for 256 × 256 face crops only"}
              </label>
              <small>
                {mode === "general"
                  ? crop
                    ? "Use an original face crop. Resizing a larger photo can distort the score."
                    : "Automatic model selection. Original 256 × 256 JPEGs with a detected face use Portrait256. Leave the box unchecked for other images."
                  : crop
                    ? "Score the selected face crop only."
                    : "The cyan box marks the face scored. A separate check looks for AI generation across the whole image."}
              </small>
              {mode === "general" && (
                <>
                  <label className="row">
                    <input
                      type="checkbox"
                      disabled={running}
                      checked={review}
                      onChange={(e) => {
                        setReview(e.target.checked);
                        setCrop(false);
                        setReport(undefined);
                        say("");
                      }}
                    />
                    Add an experimental second opinion
                  </label>
                  <small>
                    For photos at least 224 px on both sides and over 256 px on one side.
                    Adds a local model check. Opposing signals make the result inconclusive.
                  </small>
                </>
              )}
            </details>}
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
        <p className="row privacy">
          <Lock size={15} />
          {image
            ? "Analyze sends this image to the local API. The report and filename are saved. The image is discarded."
            : typing
              ? "The local API saves the report and discards your text."
              : "The local API saves the report and filename. Video and frames are discarded."}
        </p>
        {!image && !video && submit}
        {running && (
          <button
            onClick={() => {
              active.current?.abort();
              say(
                "Stopped waiting. The server may still finish the scan. Check history before retrying.",
              );
            }}
          >
            Stop waiting
          </button>
        )}
        <div role="status">{msg}</div>
        {report?.modality === "text" && <TextResult report={report} />}
        {report?.modality === "image" && <ImageResult report={report} />}
        {report?.modality === "video" && <VideoResult report={report} />}
      </div>
    </div>
  );
}
