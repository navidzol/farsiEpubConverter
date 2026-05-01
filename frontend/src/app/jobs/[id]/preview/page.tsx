"use client";

import { useState, useCallback } from "react";
import { useParams, useRouter } from "next/navigation";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { Save, RefreshCw, ArrowLeft, Download, Check, AlertCircle, Pencil } from "lucide-react";
import api from "@/lib/api";
import { AuthGuard } from "@/components/layout/AuthGuard";

interface PreviewPage {
  id: string;
  page_number: number;
  text: string;
  raw_text: string;
  confidence: number | null;
  quality_grade: string;
  engine_used: string | null;
  has_user_edit: boolean;
}

interface PreviewData {
  job_id: string;
  status: string;
  pages: PreviewPage[];
}

function gradeColor(grade: string): string {
  switch (grade.toLowerCase()) {
    case "good":
      return "bg-green-100 text-green-800";
    case "fair":
      return "bg-yellow-100 text-yellow-800";
    case "poor":
      return "bg-red-100 text-red-800";
    case "empty":
      return "bg-gray-100 text-gray-500";
    default:
      return "bg-gray-100 text-gray-600";
  }
}

function PageCard({
  page,
  jobId,
}: {
  page: PreviewPage;
  jobId: string;
}) {
  const queryClient = useQueryClient();
  const [text, setText] = useState(page.text);
  const [isDirty, setIsDirty] = useState(false);
  const [saved, setSaved] = useState(false);

  const saveMutation = useMutation({
    mutationFn: async (newText: string) => {
      await api.patch(`/jobs/${jobId}/pages/${page.id}/edit/`, {
        text: newText,
      });
    },
    onSuccess: () => {
      setSaved(true);
      setIsDirty(false);
      queryClient.invalidateQueries({ queryKey: ["job", jobId, "preview"] });
      setTimeout(() => setSaved(false), 2000);
    },
  });

  const handleTextChange = useCallback(
    (e: React.ChangeEvent<HTMLTextAreaElement>) => {
      setText(e.target.value);
      setIsDirty(true);
      setSaved(false);
    },
    []
  );

  const handleSave = () => {
    saveMutation.mutate(text);
  };

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
      {/* Page header */}
      <div className="flex items-center justify-between px-5 py-3 bg-gray-50 border-b border-gray-100">
        <div className="flex items-center gap-4">
          <span className="text-sm font-semibold text-gray-700">
            Page {page.page_number}
          </span>
          {page.confidence !== null && (
            <span className="text-xs text-gray-500">
              Confidence:{" "}
              <span className="font-medium text-gray-700">
                {(page.confidence * 100).toFixed(1)}%
              </span>
            </span>
          )}
          <span
            className={`inline-block text-xs font-medium px-2 py-0.5 rounded-full ${gradeColor(
              page.quality_grade
            )}`}
          >
            {page.quality_grade}
          </span>
          {page.engine_used && (
            <span className="text-xs text-gray-400">
              Engine: {page.engine_used}
            </span>
          )}
          {page.has_user_edit && !isDirty && (
            <span className="inline-flex items-center gap-1 text-xs text-indigo-600 font-medium">
              <Pencil className="w-3 h-3" />
              Edited
            </span>
          )}
        </div>
        <div className="flex items-center gap-2">
          {saved && (
            <span className="inline-flex items-center gap-1 text-xs text-green-600 font-medium">
              <Check className="w-3 h-3" />
              Saved
            </span>
          )}
          {saveMutation.isError && (
            <span className="inline-flex items-center gap-1 text-xs text-red-600 font-medium">
              <AlertCircle className="w-3 h-3" />
              Save failed
            </span>
          )}
          <button
            onClick={handleSave}
            disabled={!isDirty || saveMutation.isPending}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-sm font-medium rounded-lg transition-colors
              disabled:opacity-40 disabled:cursor-not-allowed
              bg-indigo-600 text-white hover:bg-indigo-700 disabled:hover:bg-indigo-600"
          >
            {saveMutation.isPending ? (
              <RefreshCw className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Save className="w-3.5 h-3.5" />
            )}
            Save
          </button>
        </div>
      </div>

      {/* Text area */}
      <div className="p-4">
        <textarea
          value={text}
          onChange={handleTextChange}
          dir="rtl"
          className="w-full min-h-[200px] p-4 border border-gray-200 rounded-lg resize-y
            font-[Vazirmatn,Tahoma,sans-serif] text-base leading-8 text-gray-900
            focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent
            placeholder:text-gray-400"
          placeholder="No text extracted for this page."
        />
      </div>
    </div>
  );
}

function PreviewContent() {
  const params = useParams();
  const router = useRouter();
  const jobId = params.id as string;
  const queryClient = useQueryClient();

  const {
    data: preview,
    isLoading,
    error,
  } = useQuery<PreviewData>({
    queryKey: ["job", jobId, "preview"],
    queryFn: async () => {
      const { data } = await api.get(`/jobs/${jobId}/preview/`);
      return data;
    },
  });

  const regenerateMutation = useMutation({
    mutationFn: async () => {
      await api.post(`/jobs/${jobId}/regenerate-epub/`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["job", jobId] });
    },
  });

  async function handleDownload() {
    try {
      const { data } = await api.get(`/jobs/${jobId}/download/`);
      window.open(data.download_url, "_blank");
    } catch {
      // ignore
    }
  }

  if (isLoading) {
    return (
      <div className="flex items-center justify-center min-h-[40vh]">
        <div className="text-gray-500">Loading preview...</div>
      </div>
    );
  }

  if (error || !preview) {
    return (
      <div className="max-w-4xl mx-auto space-y-4">
        <div className="bg-red-50 text-red-700 px-4 py-3 rounded-lg">
          Failed to load preview data.
        </div>
        <button
          onClick={() => router.push(`/jobs/${jobId}`)}
          className="inline-flex items-center gap-2 text-sm text-gray-600 hover:text-gray-900"
        >
          <ArrowLeft className="w-4 h-4" />
          Back to Job
        </button>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      {/* Top bar */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <button
            onClick={() => router.push(`/jobs/${jobId}`)}
            className="inline-flex items-center gap-2 px-3 py-2 text-sm text-gray-600 hover:text-gray-900 border border-gray-200 rounded-lg hover:bg-gray-50 transition-colors"
          >
            <ArrowLeft className="w-4 h-4" />
            Back to Job
          </button>
          <h1 className="text-2xl font-bold">Preview &amp; Edit</h1>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={() => regenerateMutation.mutate()}
            disabled={regenerateMutation.isPending}
            className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium border border-indigo-300 text-indigo-700 rounded-lg hover:bg-indigo-50 transition-colors disabled:opacity-50"
          >
            <RefreshCw
              className={`w-4 h-4 ${
                regenerateMutation.isPending ? "animate-spin" : ""
              }`}
            />
            Regenerate EPUB
          </button>
          <button
            onClick={handleDownload}
            className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium bg-green-600 text-white rounded-lg hover:bg-green-700 transition-colors"
          >
            <Download className="w-4 h-4" />
            Download EPUB
          </button>
        </div>
      </div>

      {regenerateMutation.isSuccess && (
        <div className="bg-green-50 text-green-700 px-4 py-3 rounded-lg text-sm">
          EPUB regeneration started. Check the job page for progress.
        </div>
      )}

      {regenerateMutation.isError && (
        <div className="bg-red-50 text-red-700 px-4 py-3 rounded-lg text-sm">
          Failed to regenerate EPUB. Please try again.
        </div>
      )}

      {/* Page count */}
      <p className="text-sm text-gray-500">
        {preview.pages.length} page{preview.pages.length !== 1 ? "s" : ""}
      </p>

      {/* Page cards */}
      <div className="space-y-6">
        {preview.pages.map((page) => (
          <PageCard key={page.id} page={page} jobId={jobId} />
        ))}
      </div>

      {preview.pages.length === 0 && (
        <div className="text-center py-12 text-gray-500">
          No pages found for this job.
        </div>
      )}
    </div>
  );
}

export default function PreviewPage() {
  return (
    <AuthGuard>
      <PreviewContent />
    </AuthGuard>
  );
}
