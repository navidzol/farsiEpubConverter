"use client";

import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { Download, XCircle, FileEdit, BarChart3 } from "lucide-react";
import api from "@/lib/api";
import { AuthGuard } from "@/components/layout/AuthGuard";
import { StatusBadge } from "@/components/jobs/StatusBadge";
import { ProgressBar } from "@/components/jobs/ProgressBar";
import type { Job, PageResult } from "@/types";

function JobDetailContent() {
  const params = useParams();
  const jobId = params.id as string;

  const {
    data: job,
    isLoading,
    error,
  } = useQuery<Job>({
    queryKey: ["job", jobId],
    queryFn: async () => {
      const { data } = await api.get(`/jobs/${jobId}/`);
      return data;
    },
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      if (status === "queued" || status === "processing") return 3000;
      return false;
    },
  });

  const { data: pages } = useQuery<PageResult[]>({
    queryKey: ["job", jobId, "pages"],
    queryFn: async () => {
      const { data } = await api.get(`/jobs/${jobId}/pages/`);
      return data;
    },
    enabled: !!job && job.status !== "queued",
    refetchInterval: (query) => {
      if (job?.status === "processing") return 5000;
      return false;
    },
  });

  async function handleCancel() {
    try {
      await api.post(`/jobs/${jobId}/cancel/`);
    } catch {
      // ignore
    }
  }

  async function handleDownload() {
    try {
      const { data } = await api.get(`/jobs/${jobId}/download/`);
      window.open(data.download_url, "_blank");
    } catch {
      // ignore
    }
  }

  if (isLoading) {
    return <div className="text-gray-500">Loading job details...</div>;
  }

  if (error || !job) {
    return (
      <div className="bg-red-50 text-red-700 px-4 py-3 rounded-lg">
        Failed to load job details.
      </div>
    );
  }

  return (
    <div className="space-y-8 max-w-4xl mx-auto">
      <div className="flex items-center justify-between">
        <h1 className="text-3xl font-bold">Job Details</h1>
        <div className="flex items-center gap-3">
          {(job.status === "queued" || job.status === "processing") && (
            <button
              onClick={handleCancel}
              className="inline-flex items-center gap-2 px-4 py-2 text-red-600 border border-red-300 rounded-lg hover:bg-red-50 transition-colors font-medium"
            >
              <XCircle className="w-4 h-4" />
              Cancel
            </button>
          )}
          {job.status === "succeeded" && (
            <>
              <Link
                href={`/jobs/${jobId}/preview`}
                className="inline-flex items-center gap-2 px-4 py-2 text-indigo-700 border border-indigo-300 rounded-lg hover:bg-indigo-50 transition-colors font-medium"
              >
                <FileEdit className="w-4 h-4" />
                Preview &amp; Edit
              </Link>
              <Link
                href={`/jobs/${jobId}/quality`}
                className="inline-flex items-center gap-2 px-4 py-2 text-gray-700 border border-gray-300 rounded-lg hover:bg-gray-50 transition-colors font-medium"
              >
                <BarChart3 className="w-4 h-4" />
                Quality Report
              </Link>
              <button
                onClick={handleDownload}
                className="inline-flex items-center gap-2 px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 transition-colors font-medium"
              >
                <Download className="w-4 h-4" />
                Download EPUB
              </button>
            </>
          )}
        </div>
      </div>

      <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-6 space-y-4">
        <div className="flex items-center gap-3">
          <StatusBadge status={job.status} />
          {job.current_stage && (
            <span className="text-sm text-gray-500">{job.current_stage}</span>
          )}
        </div>

        {(job.status === "queued" || job.status === "processing") && (
          <ProgressBar percent={job.progress_percent} />
        )}

        {job.error_message && (
          <div className="bg-red-50 text-red-700 px-4 py-3 rounded-lg text-sm">
            {job.error_message}
          </div>
        )}

        <div className="grid grid-cols-2 gap-4 pt-2">
          <div>
            <p className="text-sm text-gray-500">Filename</p>
            <p className="font-medium">{job.file.original_filename}</p>
          </div>
          <div>
            <p className="text-sm text-gray-500">File Type</p>
            <p className="font-medium uppercase">{job.file.source_type}</p>
          </div>
          <div>
            <p className="text-sm text-gray-500">File Size</p>
            <p className="font-medium">
              {(job.file.size_bytes / (1024 * 1024)).toFixed(2)} MB
            </p>
          </div>
          <div>
            <p className="text-sm text-gray-500">Quality Mode</p>
            <p className="font-medium capitalize">{job.quality_mode}</p>
          </div>
          <div>
            <p className="text-sm text-gray-500">Created</p>
            <p className="font-medium">
              {new Date(job.created_at).toLocaleString()}
            </p>
          </div>
          {job.completed_at && (
            <div>
              <p className="text-sm text-gray-500">Completed</p>
              <p className="font-medium">
                {new Date(job.completed_at).toLocaleString()}
              </p>
            </div>
          )}
        </div>
      </div>

      {pages && pages.length > 0 && (
        <div>
          <h2 className="text-xl font-semibold mb-4">Page Results</h2>
          <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
            <table className="w-full">
              <thead>
                <tr className="bg-gray-50 border-b border-gray-100">
                  <th className="text-left px-4 py-3 text-sm font-semibold text-gray-600">
                    Page
                  </th>
                  <th className="text-left px-4 py-3 text-sm font-semibold text-gray-600">
                    Status
                  </th>
                  <th className="text-left px-4 py-3 text-sm font-semibold text-gray-600">
                    Confidence
                  </th>
                  <th className="text-left px-4 py-3 text-sm font-semibold text-gray-600">
                    Engine
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {pages.map((page) => (
                  <tr key={page.id} className="hover:bg-gray-50">
                    <td className="px-4 py-3 font-medium">
                      {page.page_number}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={page.status} />
                    </td>
                    <td className="px-4 py-3 text-sm">
                      {page.confidence !== null
                        ? `${(page.confidence * 100).toFixed(1)}%`
                        : "-"}
                    </td>
                    <td className="px-4 py-3 text-sm text-gray-500">
                      {page.engine_used || "-"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

export default function JobDetailPage() {
  return (
    <AuthGuard>
      <JobDetailContent />
    </AuthGuard>
  );
}
