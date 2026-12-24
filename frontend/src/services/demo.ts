import type { Result } from "../types";
export const results: Result[] = [
  {
    status: "Likely Authentic",
    risk: "Low",
    score: 8,
    finding: "No significant anomalies in the sample.",
    color: "#37ce9a",
  },
  {
    status: "Likely AI-Generated",
    risk: "High",
    score: 91,
    finding: "Unusually uniform patterns across the sample.",
    color: "#ff7584",
  },
  {
    status: "Potentially Manipulated",
    risk: "Elevated",
    score: 76,
    finding: "Inconsistent details in adjacent segments.",
    color: "#ff9266",
  },
  {
    status: "Inconclusive",
    risk: "Unknown",
    score: 48,
    finding: "Conflicting signals. Manual review suggested.",
    color: "#f3ba52",
  },
  {
    status: "Analysis Failed",
    risk: "Unavailable",
    score: null,
    finding: "Sample could not be processed.",
    color: "#98a6bf",
  },
];
