import api from "./api";
import axios from "axios";

interface PresignedUrlResponse {
  file_id: string;
  upload_url: string;
}

interface CreateJobRawResponse {
  id: string;
}

interface CreateJobResponse {
  job_id: string;
}

export async function requestPresignedUrl(
  filename: string,
  mimeType: string,
  sizeBytes: number
): Promise<PresignedUrlResponse> {
  const { data } = await api.post<PresignedUrlResponse>("/files/presign-upload/", {
    original_filename: filename,
    mime_type: mimeType,
    size_bytes: sizeBytes,
  });
  return data;
}

export async function uploadFileToStorage(
  url: string,
  file: File,
  onProgress?: (percent: number) => void
): Promise<void> {
  await axios.put(url, file, {
    headers: { "Content-Type": file.type },
    onUploadProgress: (progressEvent) => {
      if (onProgress && progressEvent.total) {
        const percent = Math.round(
          (progressEvent.loaded * 100) / progressEvent.total
        );
        onProgress(percent);
      }
    },
  });
}

export async function completeUpload(fileId: string): Promise<void> {
  await api.post("/files/complete-upload/", { file_id: fileId });
}

export async function createJob(
  fileId: string,
  qualityMode: "fast" | "balanced" | "best",
  preprocessProfile: string = "auto",
  llmProvider: string = "",
): Promise<CreateJobResponse> {
  const { data } = await api.post<CreateJobRawResponse>("/jobs/", {
    file_id: fileId,
    quality_mode: qualityMode,
    preprocess_profile: preprocessProfile,
    llm_provider: llmProvider,
  });
  return { job_id: data.id };
}
