"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { Eye, Download } from "lucide-react";
import api from "@/lib/api";
import { AuthGuard } from "@/components/layout/AuthGuard";
import { StatusBadge } from "@/components/jobs/StatusBadge";
import type { Job } from "@/types";

function JobsContent() {
  const { data: jobs, isLoading } = useQuery<Job[]>({
    queryKey: ["jobs"],
    queryFn: async () => {
      const { data } = await api.get("/jobs/");
      return data;
    },
  });

  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold">Jobs</h1>

      {isLoading ? (
        <div className="text-gray-500">Loading jobs...</div>
      ) : !jobs || jobs.length === 0 ? (
        <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-8 text-center text-gray-500">
          No jobs found.{" "}
          <Link href="/upload" className="text-indigo-600 hover:underline">
            Upload a file
          </Link>{" "}
          to get started.
        </div>
      ) : (
        <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
          <table className="w-full">
            <thead>
              <tr className="bg-gray-50 border-b border-gray-100">
                <th className="text-left px-4 py-3 text-sm font-semibold text-gray-600">
                  Filename
                </th>
                <th className="text-left px-4 py-3 text-sm font-semibold text-gray-600">
                  Status
                </th>
                <th className="text-left px-4 py-3 text-sm font-semibold text-gray-600">
                  Created
                </th>
                <th className="text-right px-4 py-3 text-sm font-semibold text-gray-600">
                  Actions
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {jobs.map((job) => (
                <tr key={job.id} className="hover:bg-gray-50 transition-colors">
                  <td className="px-4 py-3">
                    <span className="font-medium truncate block max-w-xs">
                      {job.file.original_filename}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={job.status} />
                  </td>
                  <td className="px-4 py-3 text-sm text-gray-500">
                    {new Date(job.created_at).toLocaleDateString()}
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex items-center justify-end gap-2">
                      <Link
                        href={`/jobs/${job.id}`}
                        className="inline-flex items-center gap-1 text-sm text-indigo-600 hover:text-indigo-800 font-medium"
                      >
                        <Eye className="w-4 h-4" />
                        View
                      </Link>
                      {job.status === "succeeded" && (
                        <button
                          onClick={async () => {
                            try {
                              const { data } = await api.get(`/jobs/${job.id}/download/`);
                              window.open(data.download_url, "_blank");
                            } catch { /* ignore */ }
                          }}
                          className="inline-flex items-center gap-1 text-sm text-green-600 hover:text-green-800 font-medium"
                        >
                          <Download className="w-4 h-4" />
                          Download
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export default function JobsPage() {
  return (
    <AuthGuard>
      <JobsContent />
    </AuthGuard>
  );
}
