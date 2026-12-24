import {
  Image,
  Video,
  AudioLines,
  Text,
  FileText,
  Scan,
  LayoutDashboard,
  History,
  ChartColumn,
  Settings,
} from "lucide-react";
import type { Module } from "../types";
export const modules: Module[] = [
  {
    name: "Image",
    icon: Image,
    description: "Check photos for synthetic details and altered regions.",
    formats: "JPG JPEG PNG WEBP",
    mb: 10,
  },
  {
    name: "Video",
    icon: Video,
    description: "Score only the largest suitable face per sampled frame. Other faces are excluded. Results remain inconclusive.",
    formats: "MP4 WEBM",
    mb: 50,
    seconds: 20,
  },
  {
    name: "Audio",
    icon: AudioLines,
    description: "Check clear spoken audio for synthetic speech. The score cannot establish authenticity or identify a speaker.",
    formats: "WAV MP3 FLAC",
    mb: 10,
    seconds: 30,
  },
  {
    name: "Text",
    icon: Text,
    description: "This detector was trained on GPT-2 output. Scores cannot establish authorship.",
    formats: "Plain text · 5,000 words",
  },
  {
    name: "Document",
    icon: FileText,
    description:
      "Review metadata, text and embedded images separately. Results cannot prove forgery.",
    formats: "PDF DOCX",
    mb: 20,
  },
  {
    name: "Screenshot",
    icon: Scan,
    description:
      "Review the image and recognized text separately. Screenshots cannot verify a payment or conversation.",
    formats: "JPG JPEG PNG WEBP",
    mb: 10,
  },
];
export const detect = (m: Module) => "/detect/" + m.name.toLowerCase();
export const paths = {
  home: "/",
  login: "/login",
  register: "/register",
  dashboard: "/dashboard",
  history: "/history",
  analytics: "/analytics",
  settings: "/settings",
};
export const navigation = [
  { path: paths.dashboard, title: "Overview", icon: LayoutDashboard },
  ...modules.map((m) => ({
    path: detect(m),
    title: m.name + " Detection",
    icon: m.icon,
  })),
  { path: paths.history, title: "Analysis History", icon: History },
  { path: paths.analytics, title: "Analytics", icon: ChartColumn },
  { path: paths.settings, title: "Settings", icon: Settings },
];
