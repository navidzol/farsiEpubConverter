"use client";

import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { ArrowLeft, BarChart3, FileText, Globe, Clock } from "lucide-react";
import api from "@/lib/api";
import { AuthGuard } from "@/components/layout/AuthGuard";

interface PageReport {
  page_number: number;
  char_count: number;
  word_count: number;
  persian_char_ratio: number;
  avg_confidence: number;
  garbage_ratio: number;
  quality_grade: string;
  empty: boolean;
}

interface QualityReport {
  total_pages: number;
  processed_pages: number;
  failed_pages: number;
  avg_confidence: number;
  total_chars: number;
  total_words: number;
  avg_persian_ratio: number;
  pages_good: number;
  pages_fair: number;
  pages_poor: number;
  pages_empty: number;
  processing_time_ms: number;
  page_reports: PageReport[];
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

function formatDuration(ms: number): string {
  if (ms < 1000) return `${ms}ms`;
  const seconds = ms / 1000;
  if (seconds < 60) return `${seconds.toFixed(1)}s`;
  const minutes = Math.floor(seconds / 60);
  const remainingSeconds = Math.round(seconds % 60);
  return `${minutes}m ${remainingSeconds}s`;
}

function SummaryCard({
  icon,
  label,
  value,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
}) {
  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-5">
      <div className="flex items-center gap-3 mb-2">
        <div className="text-gray-400">{icon}</div>
        <span className="text-sm text-gray-500">{label}</span>
      </div>
      <p className="text-2xl font-bold text-gray-900">{value}</p>
    </div>
  );
}

function QualityDistribution({ report }: { report: QualityReport }) {
  const total = report.total_pages;
  if (total === 0) return null;

  const segments = [
    { label: "Good", count: report.pages_good, color: "bg-green-500" },
    { label: "Fair", count: report.pages_fair, color: "bg-yellow-400" },
    { label: "Poor", count: report.pages_poor, color: "bg-red-500" },
    { label: "Empty", count: report.pages_empty, color: "bg-gray-300" },
  ];

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-5 space-y-3">
      <h3 className="text-sm font-semibold text-gray-700">
        Quality Distribution
      </h3>
      <div className="flex rounded-full overflow-hidden h-4">
        {segments.map(
          (seg) =>
            seg.count > 0 && (
              <div
                key={seg.label}
                className={`${seg.color} transition-all`}
                style={{ width: `${(seg.count / total) * 100}%` }}
                title={`${seg.label}: ${seg.count}`}
              />
            )
        )}
      </div>
      <div className="flex flex-wrap gap-4 text-xs text-gray-600">
        {segments.map((seg) => (
          <div key={seg.label} className="flex items-center gap-1.5">
            <span className={`inline-block w-3 h-3 rounded-full ${seg.color}`} />
            {seg.label}: {seg.count}
          </div>
        ))}
      </div>
    </div>
  );
}

function QualityContent() {
  const params = useParams();
  const jobId = params.id as string;

  const {
    data: report,
    isLoading,
    error,
  } = useQuery<QualityReport>({
    queryKey: ["job", jobId, "quality"],
    queryFn: async () => {
      const { data } = await api.get(`/jobs/${jobId}/quality/`);
      return data;
    },
  });

  if (isLoading) {
    return (
      <div className="flex items-center justify-center min-h-[40vh]">
        <div className="text-gray-500">Loading quality report...</div>
      </div>
    );
  }

  if (error || !report) {
    return (
      <div className="max-w-4xl mx-auto space-y-4">
        <div className="bg-red-50 text-red-700 px-4 py-3 rounded-lg">
          Failed to load quality report.
        </div>
        <Link
          href={`/jobs/${jobId}`}
          className="inline-flex items-center gap-2 text-sm text-gray-600 hover:text-gray-900"
        >
          <ArrowLeft className="w-4 h-4" />
          Back to Job
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-center gap-3">
        <Link
          href={`/jobs/${jobId}`}
          className="inline-flex items-center gap-2 px-3 py-2 text-sm text-gray-600 hover:text-gray-900 border border-gray-200 rounded-lg hover:bg-gray-50 transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          Back to Job
        </Link>
        <h1 className="text-2xl font-bold">Quality Report</h1>
      </div>

      {/* Summary cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <SummaryCard
          icon={<FileText className="w-5 h-5" />}
          label="Total Pages"
          value={String(report.total_pages)}
        />
        <SummaryCard
          icon={<BarChart3 className="w-5 h-5" />}
          label="Avg Confidence"
          value={`${(report.avg_confidence * 100).toFixed(1)}%`}
        />
        <SummaryCard
          icon={<Globe className="w-5 h-5" />}
          label="Persian Ratio"
          value={`${(report.avg_persian_ratio * 100).toFixed(1)}%`}
        />
        <SummaryCard
          icon={<Clock className="w-5 h-5" />}
          label="Processing Time"
          value={formatDuration(report.processing_time_ms)}
        />
      </div>

      {/* Distribution bar */}
      <QualityDistribution report={report} />

      {/* Per-page table */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
        <div className="px-5 py-4 border-b border-gray-100">
          <h3 className="text-sm font-semibold text-gray-700">
            Per-Page Breakdown
          </h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-gray-50 border-b border-gray-100">
                <th className="text-left px-4 py-3 font-semibold text-gray-600">
                  Page
                </th>
                <th className="text-left px-4 py-3 font-semibold text-gray-600">
                  Characters
                </th>
                <th className="text-left px-4 py-3 font-semibold text-gray-600">
                  Words
                </th>
                <th className="text-left px-4 py-3 font-semibold text-gray-600">
                  Confidence
                </th>
                <th className="text-left px-4 py-3 font-semibold text-gray-600">
                  Persian Ratio
                </th>
                <th className="text-left px-4 py-3 font-semibold text-gray-600">
                  Grade
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {report.page_reports.map((page) => (
                <tr key={page.page_number} className="hover:bg-gray-50">
                  <td className="px-4 py-3 font-medium">{page.page_number}</td>
                  <td className="px-4 py-3 text-gray-600">
                    {page.char_count.toLocaleString()}
                  </td>
                  <td className="px-4 py-3 text-gray-600">
                    {page.word_count.toLocaleString()}
                  </td>
                  <td className="px-4 py-3 text-gray-600">
                    {page.empty
                      ? "-"
                      : `${(page.avg_confidence * 100).toFixed(1)}%`}
                  </td>
                  <td className="px-4 py-3 text-gray-600">
                    {page.empty
                      ? "-"
                      : `${(page.persian_char_ratio * 100).toFixed(1)}%`}
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`inline-block text-xs font-medium px-2 py-0.5 rounded-full ${gradeColor(
                        page.quality_grade
                      )}`}
                    >
                      {page.quality_grade}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {report.page_reports.length === 0 && (
          <div className="text-center py-8 text-gray-500 text-sm">
            No page data available.
          </div>
        )}
      </div>
    </div>
  );
}

export default function QualityPage() {
  return (
    <AuthGuard>
      <QualityContent />
    </AuthGuard>
  );
}
