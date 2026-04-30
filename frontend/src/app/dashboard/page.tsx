"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { Upload, CreditCard } from "lucide-react";
import api from "@/lib/api";
import { AuthGuard } from "@/components/layout/AuthGuard";
import { StatusBadge } from "@/components/jobs/StatusBadge";
import { ProgressBar } from "@/components/jobs/ProgressBar";
import type { Job, User } from "@/types";

function DashboardContent() {
  const { data: user } = useQuery<User>({
    queryKey: ["user"],
    queryFn: async () => {
      const { data } = await api.get("/auth/me/");
      return data;
    },
  });

  const { data: jobs, isLoading } = useQuery<Job[]>({
    queryKey: ["jobs", "recent"],
    queryFn: async () => {
      const { data } = await api.get("/jobs/");
      return data;
    },
  });

  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between">
        <h1 className="text-3xl font-bold">Dashboard</h1>
        <Link
          href="/upload"
          className="inline-flex items-center gap-2 bg-indigo-600 text-white px-5 py-2.5 rounded-lg font-semibold hover:bg-indigo-700 transition-colors"
        >
          <Upload className="w-4 h-4" />
          New Upload
        </Link>
      </div>

      {user && (
        <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-6">
          <div className="flex items-center gap-3 mb-2">
            <CreditCard className="w-5 h-5 text-indigo-600" />
            <h2 className="text-lg font-semibold">Credit Balance</h2>
          </div>
          <p className="text-3xl font-bold text-indigo-600">
            {user.unlimited_access ? "Unlimited" : user.credits}
          </p>
          <p className="text-sm text-gray-500 mt-1">
            {user.unlimited_access ? (
              <span className="text-green-600 font-medium">Full Access</span>
            ) : (
              <>Plan: <span className="capitalize font-medium">{user.plan}</span></>
            )}
          </p>
        </div>
      )}

      <div>
        <h2 className="text-xl font-semibold mb-4">Recent Jobs</h2>
        {isLoading ? (
          <div className="text-gray-500">Loading jobs...</div>
        ) : !jobs || jobs.length === 0 ? (
          <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-8 text-center text-gray-500">
            No jobs yet. Upload a file to get started.
          </div>
        ) : (
          <div className="bg-white rounded-xl shadow-sm border border-gray-100 divide-y divide-gray-100">
            {jobs.map((job) => (
              <Link
                key={job.id}
                href={`/jobs/${job.id}`}
                className="flex items-center justify-between p-4 hover:bg-gray-50 transition-colors"
              >
                <div className="flex-1 min-w-0">
                  <p className="font-medium truncate">
                    {job.file.original_filename}
                  </p>
                  <p className="text-sm text-gray-500">
                    {new Date(job.created_at).toLocaleDateString()}
                  </p>
                </div>
                <div className="flex items-center gap-4 ml-4">
                  {job.status === "processing" && (
                    <div className="w-24">
                      <ProgressBar percent={job.progress_percent} />
                    </div>
                  )}
                  <StatusBadge status={job.status} />
                  {job.status === "succeeded" && (
                    <span className="text-sm text-indigo-600 font-medium">
                      Download
                    </span>
                  )}
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

export default function DashboardPage() {
  return (
    <AuthGuard>
      <DashboardContent />
    </AuthGuard>
  );
}
