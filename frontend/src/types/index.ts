export interface User {
  id: string;
  email: string;
  plan: "free" | "starter" | "pro" | "publisher";
  credits: number;
  unlimited_access: boolean;
}

export interface FileAsset {
  id: string;
  original_filename: string;
  mime_type: string;
  size_bytes: number;
  page_count: number | null;
  source_type: "pdf" | "image";
  created_at: string;
}

export interface Job {
  id: string;
  file: FileAsset;
  status: "queued" | "processing" | "succeeded" | "failed" | "cancelled";
  progress_percent: number;
  current_stage: string;
  quality_mode: "fast" | "balanced" | "best";
  error_message: string | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
}

export interface PageResult {
  id: string;
  page_number: number;
  status: "pending" | "processing" | "succeeded" | "failed";
  raw_text: string | null;
  normalized_text: string | null;
  cleaned_text: string | null;
  confidence: number | null;
  engine_used: string | null;
}

export interface ExportAsset {
  id: string;
  format: "epub" | "txt" | "html";
  size_bytes: number;
  created_at: string;
}
