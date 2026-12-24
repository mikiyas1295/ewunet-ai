import type { Kind } from "@/types/api";
export const LABELS: Record<string, { text: string; tone: "ok" | "warn" | "bad" | "mute" }> = {
  likely_authentic: { text: "Likely authentic", tone: "ok" },
  suspicious: { text: "Suspicious", tone: "warn" },
  likely_manipulated: { text: "Likely manipulated", tone: "bad" },
  inconclusive: { text: "Inconclusive", tone: "mute" },
  suspicious_indicators_detected: { text: "Suspicious indicators detected", tone: "bad" },
  no_strong_indicators_detected: { text: "No strong indicators detected", tone: "ok" },
};
export const KIND_TEXT: Record<Kind, string> = { image: "Image", video: "Video", receipt: "Receipt" };
export const fmtDate = (s: string | null) => (s ? new Date(s).toLocaleString() : "—");
export const FRIENDLY_ERRORS: Record<string, string> = {
  rate_limited: "You have reached a limit. Please try again later.", too_large: "The file is too large.",
  unsupported_type: "This file type is not supported.", not_ready: "The result is not ready yet.",
  model_unavailable: "This check is not available on the server right now. Nothing is wrong with your file. Please try again later.",
  face_gate_unavailable: "Face detection is not available on the server right now. Please try again later.",
  inference_failed: "The file could not be analysed. Try a different image.", timeout: "The analysis took too long and was stopped. Try a shorter video.",
  corrupt_image: "The image is damaged or cannot be read.", corrupt_video: "The video is damaged or cannot be read.", too_long: "The video is too long.",
  internal_error: "Something went wrong on our side. Please try again.",
};
export function download(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob); const a = document.createElement("a"); a.href = url; a.download = name; a.click(); URL.revokeObjectURL(url);
}
