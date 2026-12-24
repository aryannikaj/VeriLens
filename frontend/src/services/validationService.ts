import { request } from "./api";
import type {
  Modality,
  DetectionModule,
  FileValidationResult,
  TextValidationResult,
} from "../types/api";
export const capabilities = (signal?: AbortSignal) =>
  request<DetectionModule[]>("/detect/modules", signal);
export const validateText = (text: string, signal?: AbortSignal) =>
  request<TextValidationResult>("/validate/text", signal, { text });
export function validateFile(
  modality: Exclude<Modality, "text">,
  file: File,
  signal?: AbortSignal,
) {
  const form = new FormData();
  form.append("file", file);
  return request<FileValidationResult>("/validate/" + modality, signal, form);
}
