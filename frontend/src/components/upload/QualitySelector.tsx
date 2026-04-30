"use client";

import clsx from "clsx";

interface QualitySelectorProps {
  value: "fast" | "balanced" | "best";
  onChange: (mode: "fast" | "balanced" | "best") => void;
  disabled?: boolean;
}

const options: {
  value: "fast" | "balanced" | "best";
  label: string;
  description: string;
}[] = [
  {
    value: "fast",
    label: "Fast",
    description: "OCR only, quickest processing",
  },
  {
    value: "balanced",
    label: "Balanced",
    description: "OCR + normalization, recommended",
  },
  {
    value: "best",
    label: "Best",
    description: "OCR + layout + LLM cleanup, highest quality",
  },
];

export function QualitySelector({
  value,
  onChange,
  disabled = false,
}: QualitySelectorProps) {
  return (
    <div>
      <label className="block text-sm font-medium text-gray-700 mb-3">
        Quality Mode
      </label>
      <div className="grid grid-cols-3 gap-3">
        {options.map((option) => (
          <button
            key={option.value}
            type="button"
            onClick={() => !disabled && onChange(option.value)}
            disabled={disabled}
            className={clsx(
              "border rounded-lg p-4 text-left transition-colors",
              value === option.value
                ? "border-indigo-600 bg-indigo-50 ring-2 ring-indigo-600"
                : "border-gray-200 hover:border-gray-300 bg-white",
              disabled && "opacity-50 cursor-not-allowed"
            )}
          >
            <p className="font-semibold text-sm">{option.label}</p>
            <p className="text-xs text-gray-500 mt-1">{option.description}</p>
          </button>
        ))}
      </div>
    </div>
  );
}
