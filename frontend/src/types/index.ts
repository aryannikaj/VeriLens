import type { LucideIcon } from "lucide-react";
export interface Module {
  name: string;
  icon: LucideIcon;
  description: string;
  formats: string;
  mb?: number;
  seconds?: number;
}
export interface DetectionInput {
  file: File;
  url: string;
  info: string;
}
export interface Result {
  status: string;
  risk: string;
  score: number | null;
  finding: string;
  color: string;
}
