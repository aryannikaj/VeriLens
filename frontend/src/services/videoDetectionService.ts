import { request } from "./api";

interface Signal {
  status: "available" | "unavailable" | "partial" | "no_faces";
  analyzed_frames: number;
  skipped_frames: number;
  faces_analyzed: number | null;
  median_score?: number | null;
  mean_score?: number | null; // Saved reports from before median aggregation
  model_name: string;
  model_version: string;
}

export interface VideoReport {
  modality: "video";
  mode?: "general" | "facial" | "combined";
  general?: Signal | null;
  facial?: Signal | null;
  partial?: boolean;
  warnings?: string[];
  aggregation?: string;
  classification: "inconclusive";
  duration_seconds: number;
  sampled_frames: number;
  usable_frames: number;
  skipped_frames: number;
  aggregate_score: number | null;
  swap_score?: number | null;
  frames: {
    general_score?: number | null;
    facial_score?: number | null;
    facial_status?: string;
    timestamp_seconds: number; score: number | null; swap_score?: number | null }[];
  model_name: string;
  model_version: string;
  processing_time_ms: number;
  limitations: string[];
}

export function detectVideo(file: File, mode: "general" | "combined", signal: AbortSignal) {
  const body = new FormData();
  body.append("file", file);
  return request<VideoReport>("/detect/video?mode=" + mode, signal, body);
}
