"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { AuthGuard } from "@/components/layout/AuthGuard";
import { DropZone } from "@/components/upload/DropZone";
import { QualitySelector } from "@/components/upload/QualitySelector";
import { ProgressBar } from "@/components/jobs/ProgressBar";
import {
  requestPresignedUrl,
  uploadFileToStorage,
  completeUpload,
  createJob,
} from "@/lib/upload";

type UploadStage = "idle" | "presigning" | "uploading" | "completing" | "creating" | "done" | "error";

function UploadContent() {
  const router = useRouter();
  const [file, setFile] = useState<File | null>(null);
  const [qualityMode, setQualityMode] = useState<"fast" | "balanced" | "best">("balanced");
  const [preprocessProfile, setPreprocessProfile] = useState("auto");
  const [llmProvider, setLlmProvider] = useState("");
  const [stage, setStage] = useState<UploadStage>("idle");
  const [uploadPercent, setUploadPercent] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const ACCEPTED_TYPES = [
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/tiff",
    "image/webp",
  ];
  const MAX_SIZE = 100 * 1024 * 1024; // 100MB

  function handleFileSelect(selectedFile: File) {
    if (!ACCEPTED_TYPES.includes(selectedFile.type)) {
      setError("Unsupported file type. Please upload a PDF or image file.");
      return;
    }
    if (selectedFile.size > MAX_SIZE) {
      setError("File is too large. Maximum size is 100MB.");
      return;
    }
    setError(null);
    setFile(selectedFile);
  }

  async function handleUpload() {
    if (!file) return;
    setError(null);

    try {
      setStage("presigning");
      const { file_id, upload_url } = await requestPresignedUrl(
        file.name,
        file.type,
        file.size
      );

      setStage("uploading");
      await uploadFileToStorage(upload_url, file, setUploadPercent);

      setStage("completing");
      await completeUpload(file_id);

      setStage("creating");
      const { job_id } = await createJob(file_id, qualityMode, preprocessProfile, llmProvider);

      setStage("done");
      router.push(`/jobs/${job_id}`);
    } catch (err: unknown) {
      setStage("error");
      console.error("Upload error:", err);
      let message = "Upload failed. Please try again.";
      if (err && typeof err === "object" && "response" in err) {
        const resp = (err as { response?: { data?: Record<string, unknown>; status?: number } }).response;
        if (resp?.data?.detail) {
          message = String(resp.data.detail);
        } else if (resp?.status) {
          message = `Upload failed with status ${resp.status}. Check server logs.`;
        }
      } else if (err instanceof Error) {
        message = `Upload failed: ${err.message}`;
      }
      setError(message);
    }
  }

  const isProcessing = ["presigning", "uploading", "completing", "creating"].includes(stage);

  function stageLabel(): string {
    switch (stage) {
      case "presigning":
        return "Preparing upload...";
      case "uploading":
        return "Uploading file...";
      case "completing":
        return "Finalizing upload...";
      case "creating":
        return "Creating job...";
      default:
        return "";
    }
  }

  return (
    <div className="max-w-2xl mx-auto space-y-8">
      <h1 className="text-3xl font-bold">Upload File</h1>

      {error && (
        <div className="bg-red-50 text-red-700 px-4 py-3 rounded-lg text-sm">
          {error}
        </div>
      )}

      <DropZone
        onFileSelect={handleFileSelect}
        selectedFile={file}
        disabled={isProcessing}
        acceptedTypes=".pdf,.jpg,.jpeg,.png,.tiff,.webp"
      />

      <QualitySelector value={qualityMode} onChange={setQualityMode} disabled={isProcessing} />

      {/* Preprocessing profile */}
      <div className="space-y-2">
        <label htmlFor="preprocess" className="block text-sm font-medium text-gray-700">
          Preprocessing
        </label>
        <select
          id="preprocess"
          value={preprocessProfile}
          onChange={(e) => setPreprocessProfile(e.target.value)}
          disabled={isProcessing}
          className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <option value="auto">Auto (default)</option>
          <option value="light">Light</option>
          <option value="aggressive">Aggressive</option>
          <option value="book_scan">Book Scan</option>
        </select>
      </div>

      {/* LLM Cleanup provider */}
      <div className="space-y-2">
        <label htmlFor="llm-provider" className="block text-sm font-medium text-gray-700">
          LLM Cleanup
        </label>
        <select
          id="llm-provider"
          value={llmProvider}
          onChange={(e) => setLlmProvider(e.target.value)}
          disabled={isProcessing}
          className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <option value="">None (default)</option>
          <option value="anthropic">Anthropic Claude</option>
          <option value="openai">OpenAI</option>
          <option value="ollama">Local (Ollama)</option>
        </select>
      </div>

      {isProcessing && (
        <div className="space-y-2">
          <p className="text-sm font-medium text-gray-700">{stageLabel()}</p>
          {stage === "uploading" && <ProgressBar percent={uploadPercent} />}
        </div>
      )}

      <button
        onClick={handleUpload}
        disabled={!file || isProcessing}
        className="w-full bg-indigo-600 text-white py-3 rounded-lg font-semibold hover:bg-indigo-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
      >
        {isProcessing ? "Processing..." : "Upload & Start OCR"}
      </button>
    </div>
  );
}

export default function UploadPage() {
  return (
    <AuthGuard>
      <UploadContent />
    </AuthGuard>
  );
}
