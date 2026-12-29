export type Modality =
  "text" | "image" | "video";
export interface ApiResponse<T> {
  success: true;
  message: string;
  request_id: string;
  data: T;
}
export interface ApiError {
  success: false;
  message: string;
  request_id: string;
  error_code: string;
  details: Record<string, unknown>;
}
export interface HealthResponse {
  application: string;
  version: string;
  environment: string;
  status: "healthy";
  database_status: "not_checked";
  model_status: "not_checked";
}
export interface DetectionModule {
  id: Modality;
  name: string;
  description: string;
  input_type: "file" | "text";
  supported_formats: string[];
  max_size_mb: number | null;
  max_duration_seconds: number | null;
  max_pages: number | null;
  max_words: number | null;
  max_characters: number | null;
  model_status:
    | "not_available"
    | "available"
    | "partial"
    | "not_loaded"
    | "not_downloaded"
    | "unavailable"
    | "loading";
  modes: Record<string, string> | null;
  validation_status: "partial" | "available";
  pending_checks: string[];
}
export type ValidationCheck = "passed" | "pending";
export interface FileValidationResult {
  validation_id: string;
  modality: Exclude<Modality, "text">;
  filename: string;
  extension: string;
  size_bytes: number;
  declared_content_type: string | null;
  identified_format: string;
  sha256: string;
  validation_status: "partial";
  checks: Record<string, ValidationCheck>;
  stored_permanently: false;
  model_status: DetectionModule["model_status"];
  configured_max_duration_seconds: number | null;
  actual_duration_seconds: null;
  duration_validation: "pending" | null;
  configured_max_pages: number | null;
  page_note: string | null;
}
export interface TextValidationResult {
  modality: "text";
  word_count: number;
  character_count: number;
  validation_status: "passed";
  model_status: DetectionModule["model_status"];
}
export interface DetectionResult {
  analysis_id: string;
  modality: Modality;
  classification:
    | "human_written"
    | "ai_generated"
    | "authentic"
    | "synthetic"
    | "likely_authentic"
    | "likely_ai_generated"
    | "potentially_manipulated"
    | "inconclusive"
    | "analysis_failed";
  model_score: number | null;
  score_type: string | null;
  model_name: string;
  model_version: string;
  processing_time_ms: number;
  findings: {
    finding_type: string;
    description: string;
    severity: string;
    timestamp: number | null;
    page_number: number | null;
    bounding_box: [number, number, number, number] | null;
  }[];
  warnings: string[];
  limitations: string[];
  created_at: string;
}
