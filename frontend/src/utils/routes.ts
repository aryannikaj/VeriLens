import {
  Image,
  Video,
  Text,
  LayoutDashboard,
  Plus,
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
    description: "Check full scenes with an optional separate facial analysis.",
    formats: "MP4 WEBM",
    mb: 50,
    seconds: 20,
  },
  {
    name: "Text",
    icon: Text,
    description: "ModernBERT estimates AI-writing signals in English. Scores cannot establish authorship.",
    formats: "Plain text · 5,000 words",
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
  { path: paths.dashboard, title: "Dashboard", icon: LayoutDashboard },
  { path: detect(modules[0]), title: "New analysis", icon: Plus },
  { path: paths.history, title: "History", icon: History },
  { path: paths.analytics, title: "Analytics", icon: ChartColumn },
  { path: paths.settings, title: "Settings", icon: Settings },
];
