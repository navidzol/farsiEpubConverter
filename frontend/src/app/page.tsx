import Link from "next/link";
import { Upload, Brain, Download } from "lucide-react";

const features = [
  {
    icon: Upload,
    title: "Upload PDFs & Images",
    description:
      "Upload scanned PDFs, photographs, or images of Persian text. Supports PDF, JPG, PNG, TIFF, and WebP formats.",
  },
  {
    icon: Brain,
    title: "Persian OCR Processing",
    description:
      "Advanced OCR engines optimized for Farsi script with text normalization, layout detection, and optional LLM-powered cleanup.",
  },
  {
    icon: Download,
    title: "Download EPUB",
    description:
      "Get beautifully formatted EPUB files with proper right-to-left text direction, ready for any e-reader device.",
  },
];

export default function HomePage() {
  return (
    <div className="flex flex-col items-center">
      <section className="text-center py-20 max-w-3xl">
        <h1 className="text-5xl font-bold tracking-tight text-gray-900 mb-6">
          Farsi OCR to EPUB Converter
        </h1>
        <p className="text-xl text-gray-600 mb-10 leading-relaxed">
          Transform scanned Persian documents into beautifully formatted EPUB
          e-books. Upload your PDFs or images, let our OCR engine extract the
          text, and download a ready-to-read EPUB file.
        </p>
        <Link
          href="/upload"
          className="inline-flex items-center gap-2 bg-indigo-600 text-white px-8 py-4 rounded-lg text-lg font-semibold hover:bg-indigo-700 transition-colors shadow-lg hover:shadow-xl"
        >
          <Upload className="w-5 h-5" />
          Start Converting
        </Link>
      </section>

      <section className="grid md:grid-cols-3 gap-8 w-full max-w-5xl py-12">
        {features.map((feature) => (
          <div
            key={feature.title}
            className="bg-white rounded-xl p-8 shadow-sm border border-gray-100 hover:shadow-md transition-shadow"
          >
            <div className="w-12 h-12 bg-indigo-100 rounded-lg flex items-center justify-center mb-5">
              <feature.icon className="w-6 h-6 text-indigo-600" />
            </div>
            <h3 className="text-lg font-semibold mb-3">{feature.title}</h3>
            <p className="text-gray-600 leading-relaxed">
              {feature.description}
            </p>
          </div>
        ))}
      </section>
    </div>
  );
}
