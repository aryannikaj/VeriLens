import { request } from "./api";

export interface AudioReport {
  modality: "audio";
  classification: "inconclusive";
  duration_seconds: number;
  sample_rate: number;
  model_score: number;
  conversion_score?: number | null;
  conversion_revision?: string | null;
  segments_analyzed: number;
  segments_skipped: number;
  processing_time_ms: number;
  model_name: string;
  model_version: string;
  limitations: string[];
}

export function detectAudio(file: File, signal: AbortSignal) {
  const body = new FormData();
  body.append("file", file);
  return request<AudioReport>("/detect/audio", signal, body);
}
