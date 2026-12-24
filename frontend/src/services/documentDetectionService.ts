import { request } from "./api";

export interface DocumentReport {
  modality: "document";
  document_type: "PDF" | "DOCX";
  classification: "inconclusive";
  partial: boolean;
  page_count: number | null;
  extracted_word_count: number;
  analyzed_word_count: number;
  ocr_pages: number[];
  embedded_image_count: number;
  analyzed_image_count: number;
  text_score: number | null;
  chunks: { token_count: number; score: number }[];
  image_scores: { index: number; page: number | null; score: number }[];
  models: Record<string, string>;
  findings: { description: string; severity: string }[];
  warnings: string[];
  limitations: string[];
  processing_time_ms: number;
}

export function detectDocument(file: File, signal: AbortSignal) {
  const body = new FormData();
  body.append("file", file);
  return request<DocumentReport>("/detect/document", signal, body);
}
