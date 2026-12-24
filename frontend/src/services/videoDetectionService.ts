import { request } from "./api";

export interface VideoReport {
  modality: "video";
  classification: "inconclusive";
  duration_seconds: number;
  sampled_frames: number;
  usable_frames: number;
  skipped_frames: number;
  aggregate_score: number | null;
  swap_score?: number | null;
  frames: { timestamp_seconds: number; score: number | null; swap_score?: number | null }[];
  model_name: string;
  model_version: string;
  processing_time_ms: number;
  limitations: string[];
}

export function detectVideo(file: File, signal: AbortSignal) {
  const body = new FormData();
  body.append("file", file);
  return request<VideoReport>("/detect/video", signal, body);
}
