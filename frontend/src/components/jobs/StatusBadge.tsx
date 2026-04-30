import clsx from "clsx";

interface StatusBadgeProps {
  status: string;
}

const statusStyles: Record<string, string> = {
  succeeded: "bg-green-100 text-green-800",
  processing: "bg-yellow-100 text-yellow-800",
  failed: "bg-red-100 text-red-800",
  queued: "bg-gray-100 text-gray-700",
  cancelled: "bg-gray-100 text-gray-700",
  pending: "bg-gray-100 text-gray-700",
};

export function StatusBadge({ status }: StatusBadgeProps) {
  return (
    <span
      className={clsx(
        "inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium capitalize",
        statusStyles[status] || "bg-gray-100 text-gray-700"
      )}
    >
      {status}
    </span>
  );
}
