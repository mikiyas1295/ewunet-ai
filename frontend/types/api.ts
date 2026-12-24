export type Kind = "image" | "video" | "receipt";
export type Status = "uploaded" | "queued" | "processing" | "completed" | "failed";
export interface User { id: string; email: string; full_name: string; role: "user" | "admin"; locale: "en" | "am"; email_verified: boolean; created_at: string; mfa_enabled: boolean }
export interface Prediction { label: string; summary: string; score: number | null; threshold: number | null; score_note: string; details: Record<string, any> }
export interface Frame { idx: number; timestamp_s: number; score: number | null; face_found: boolean; flagged: boolean }
export interface Analysis {
  id: string; kind: Kind; status: Status; provider: string | null; original_name: string; model_key: string; model_version: string;
  error_code: string | null; created_at: string; completed_at: string | null; frames_total: number; frames_done: number;
  frames: Frame[] | null; prediction: Prediction | null; notes: string[]; disclaimer: string | null;
}
export interface Page<T> { items: T[]; total: number; page: number; page_size: number }
export interface Stats { total: number; by_kind: Partial<Record<Kind, number>>; by_label: Record<string, number>; failed: number }
