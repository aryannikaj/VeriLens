import { request } from "./api";
export type ImageMode = "general" | "facial";
export interface ImageReport {
  analysis_id: string;
  modality: "image";
  mode: ImageMode;
  status: "completed";
  classification:
    | "authentic"
    | "synthetic"
    | "likely_authentic"
    | "potentially_manipulated"
    | "likely_ai_generated"
    | "inconclusive";
  model_score: number | null;
  review_score?: number | null;
  score_type: string | null;
  raw_model_label: string | null;
  model: {
    name: string;
    revision: string;
    architecture: string;
    device: string;
  };
  image_info: {
    width: number;
    height: number;
    color_mode: string;
    exif_present: boolean;
    format: string;
    size_bytes: number;
  };
  region: "full_image" | "largest_face" | "none";
  faces_detected: number | null;
  faces_analyzed: number;
  selected_face_bounding_box: [number, number, number, number] | null;
  thresholds: { low: number; high: number; validation_status: "preliminary" };
  findings: { finding_type?: string; description: string }[];
  limitations: string[];
  processing_time_ms: number;
  inference_time_ms: number | null;
  created_at: string;
}
export function detectImage(file: File, mode: ImageMode | "facial_crop" | "portrait_256" | "general_review", signal: AbortSignal) {
  const body = new FormData();
  body.append("file", file);
  body.append("mode", mode);
  return request<ImageReport>("/detect/image", signal, body);
}
