import { request } from "./api";

export interface TextReport {
  modality: "text";
  classification: "ai_generated" | "human_written" | "inconclusive";
  word_count: number;
  character_count: number;
  chunk_count: number;
  aggregate_score: number | null;
  chunks: { token_count: number; score: number }[];
  reason: string | null;
  model_name: string;
  model_version: string;
  processing_time_ms: number;
  limitations: string[];
}

export function detectText(text: string, signal: AbortSignal) {
  return request<TextReport>("/detect/text", signal, { text });
}
