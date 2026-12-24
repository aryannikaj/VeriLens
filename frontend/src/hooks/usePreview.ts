import { useEffect, useRef, useState } from "react";
import type { Module, DetectionInput } from "../types";
async function inspect(file: File, url: string, m: Module) {
  const ext = file.name.split(".").pop()!.toUpperCase();
  if (!file.name.includes(".") || !m.formats.split(" ").includes(ext))
    throw Error("Unsupported file. Choose " + m.formats + ".");
  if (!file.size || file.size > m.mb! * 1024 ** 2)
    throw Error("Choose a nonempty file up to " + m.mb + " MB.");
  if (m.name === "Document") {
    const head = await file.slice(0, 5).text();
    if (ext === "PDF" ? !head.startsWith("%PDF-") : !head.startsWith("PK"))
      throw Error("Invalid document format.");
    return ext;
  }
  if (!m.seconds) {
    const img = new Image();
    img.src = url;
    try {
      await img.decode();
    } catch {
      throw Error("Unable to preview this image.");
    }
    return img.naturalWidth + " × " + img.naturalHeight;
  }
  const media = document.createElement(m.name === "Audio" ? "audio" : "video");
  try {
    await new Promise<void>((resolve, reject) => {
      const timer = setTimeout(
        () => reject(Error("Preview timed out. Try another file.")),
        12000,
      );
      media.onloadedmetadata = () => {
        clearTimeout(timer);
        resolve();
      };
      media.onerror = () => {
        clearTimeout(timer);
        reject(
          Error(
            "This browser cannot preview the file or verify its duration. Try another encoding.",
          ),
        );
      };
      media.preload = "metadata";
      media.src = url;
    });
    if (!Number.isFinite(media.duration) || media.duration <= 0)
      throw Error("Duration unavailable. Choose another file.");
    if (media.duration > m.seconds)
      throw Error("Maximum duration is " + m.seconds + " seconds.");
    if (m.name === "Audio" && media.duration < 2.5)
      throw Error("Choose at least 2.5 seconds of speech.");
    if (media instanceof HTMLVideoElement && !media.videoWidth)
      throw Error("No video track found.");
    return (
      media.duration.toFixed(2) +
      " s" +
      (media instanceof HTMLVideoElement
        ? " · " + media.videoWidth + " × " + media.videoHeight
        : "")
    );
  } finally {
    media.removeAttribute("src");
    media.load();
  }
}
export function usePreview(m: Module) {
  const [input, set] = useState<DetectionInput>();
  const [error, fail] = useState("");
  const [busy, wait] = useState(false);
  const current = useRef("");
  function release() {
    if (current.current) URL.revokeObjectURL(current.current);
    current.current = "";
  }
  useEffect(() => release, []);
  async function choose(file?: File) {
    release();
    set(undefined);
    fail("");
    wait(!!file);
    if (!file) return;
    const url = (current.current = URL.createObjectURL(file));
    try {
      const info = await inspect(file, url, m);
      if (current.current === url) set({ file, url, info });
    } catch (e) {
      if (current.current === url) {
        fail(String(e instanceof Error ? e.message : e));
        release();
      }
    } finally {
      if (!current.current || current.current === url) wait(false);
    }
  }
  return { input, error, busy, choose };
}
