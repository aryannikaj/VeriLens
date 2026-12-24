import { request } from "./api";

export interface ScreenshotReport {
  modality: "screenshot";
  classification: "inconclusive";
  format: string;
  width: number;
  height: number;
  ocr_available: boolean;
  ocr_status: "completed" | "unavailable" | "failed" | "no_text";
  extracted_character_count: number | null;
  extracted_word_count: number | null;
  image_score: number | null;
  text_score: number | null;
  image_model_status: string;
  text_model_status: string;
  models: Record<string, string>;
  partial: boolean;
  warnings: string[];
  limitations: string[];
  processing_time_ms: number;
}

export function detectScreenshot(file: File, signal: AbortSignal) {
  const body = new FormData();
  body.append("file", file);
  return request<ScreenshotReport>("/detect/screenshot", signal, body);
}
