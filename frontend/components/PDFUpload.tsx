import { useState, useRef, useCallback } from "react";
import { Upload, FileText, CheckCircle, AlertTriangle, X, Loader, Info } from "lucide-react";

interface ParsedFields {
  title?: string;
  client_name?: string;
  description?: string;
  client_industry?: string;
  budget_usd?: number;
  timeline_weeks?: number;
  team_size?: number;
  technologies?: string[];
  additional_notes?: string;
}

interface ParseMeta {
  parse_method: "structured" | "llm";
  confidence: number;
  filename: string;
  fields_found: string[];
  fields_missing: string[];
}

interface PDFUploadProps {
  onFieldsExtracted: (fields: ParsedFields) => void;
}

export default function PDFUpload({ onFieldsExtracted }: PDFUploadProps) {
  const [isDragging, setIsDragging]   = useState(false);
  const [isLoading, setIsLoading]     = useState(false);
  const [uploadedFile, setUploadedFile] = useState<string | null>(null);
  const [meta, setMeta]               = useState<ParseMeta | null>(null);
  const [error, setError]             = useState<string | null>(null);
  const [showPreview, setShowPreview] = useState(false);
  const [extractedFields, setExtractedFields] = useState<ParsedFields | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const handleFile = useCallback(async (file: File) => {
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setError("Only PDF files are accepted."); return;
    }
    if (file.size > 10 * 1024 * 1024) {
      setError("File too large. Maximum 10MB."); return;
    }
    setIsLoading(true); setError(null); setMeta(null);
    setUploadedFile(file.name);
    try {
      const formData = new FormData();
      formData.append("file", file);
      const res = await fetch("/api/v1/parse-requirements-pdf", { method: "POST", body: formData });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Failed to parse PDF");
      setMeta(data.meta);
      setExtractedFields(data.fields);
      setShowPreview(true);
    } catch (e: any) {
      setError(e.message || "Failed to parse PDF.");
      setUploadedFile(null);
    } finally {
      setIsLoading(false);
    }
  }, []);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault(); setIsDragging(false);
    const file = e.dataTransfer.files[0];
    if (file) handleFile(file);
  }, [handleFile]);

  const handleApply = () => {
    if (extractedFields) { onFieldsExtracted(extractedFields); setShowPreview(false); }
  };

  const handleReset = () => {
    setUploadedFile(null); setMeta(null); setError(null);
    setExtractedFields(null); setShowPreview(false);
    if (inputRef.current) inputRef.current.value = "";
  };

  const confidencePct = meta ? Math.round(meta.confidence * 100) : 0;
  const confidenceColor = confidencePct >= 80 ? "text-green-600" : confidencePct >= 60 ? "text-yellow-600" : "text-red-500";

  return (
    <div className="mb-6">
      {!uploadedFile && (
        <div
          onDragOver={(e) => { e.preventDefault(); setIsDragging(true); }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={handleDrop}
          onClick={() => inputRef.current?.click()}
          className={`border-2 border-dashed rounded-xl p-5 text-center cursor-pointer transition-all ${
            isDragging ? "border-brand-500 bg-brand-50" : "border-gray-200 hover:border-brand-400 hover:bg-gray-50"
          }`}
        >
          <input ref={inputRef} type="file" accept=".pdf" className="hidden"
            onChange={(e) => { const f = e.target.files?.[0]; if (f) handleFile(f); }} />
          {isLoading ? (
            <div className="flex flex-col items-center gap-2">
              <Loader className="w-7 h-7 text-brand-500 animate-spin" />
              <p className="text-sm text-gray-600 font-medium">Parsing requirements PDF…</p>
              <p className="text-xs text-gray-400">Extracting fields with AI</p>
            </div>
          ) : (
            <div className="flex flex-col items-center gap-2">
              <div className="w-10 h-10 bg-brand-50 rounded-xl flex items-center justify-center">
                <Upload className="w-5 h-5 text-brand-500" />
              </div>
              <p className="text-sm font-semibold text-gray-700">Upload client requirements PDF</p>
              <p className="text-xs text-gray-400">Drag & drop or click · PDF up to 10MB</p>
              <p className="text-xs text-gray-300">Works with our template or any project brief</p>
            </div>
          )}
        </div>
      )}

      {uploadedFile && !showPreview && (
        <div className="flex items-center gap-3 bg-gray-50 border border-gray-200 rounded-xl px-4 py-3">
          <FileText className="w-5 h-5 text-brand-500 flex-shrink-0" />
          <span className="text-sm text-gray-700 flex-1 truncate">{uploadedFile}</span>
          {isLoading && <Loader className="w-4 h-4 text-brand-500 animate-spin" />}
          {meta && !isLoading && <CheckCircle className="w-4 h-4 text-green-500" />}
          <button onClick={handleReset} className="text-gray-400 hover:text-gray-600"><X className="w-4 h-4" /></button>
        </div>
      )}

      {error && (
        <div className="flex items-start gap-2 bg-red-50 border border-red-200 rounded-xl px-4 py-3 mt-2">
          <AlertTriangle className="w-4 h-4 text-red-500 mt-0.5 flex-shrink-0" />
          <div className="flex-1">
            <p className="text-sm text-red-700">{error}</p>
            <button onClick={handleReset} className="text-xs text-red-500 underline mt-0.5">Try again</button>
          </div>
        </div>
      )}

      {showPreview && extractedFields && meta && (
        <div className="border border-gray-200 rounded-xl overflow-hidden mt-2">
          <div className="bg-gray-50 border-b border-gray-200 px-4 py-3 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <CheckCircle className="w-4 h-4 text-green-500" />
              <span className="text-sm font-semibold text-gray-800">
                PDF parsed — {meta.fields_found.length} fields extracted
              </span>
            </div>
            <div className="flex items-center gap-3">
              <span className={`text-xs font-bold ${confidenceColor}`}>{confidencePct}% confidence</span>
              <button onClick={handleReset} className="text-gray-400 hover:text-gray-600"><X className="w-4 h-4" /></button>
            </div>
          </div>

          <div className="p-4 space-y-2.5 max-h-64 overflow-y-auto">
            {extractedFields.title && <PreviewRow label="Title" value={extractedFields.title} />}
            {extractedFields.client_name && <PreviewRow label="Client" value={extractedFields.client_name} />}
            {extractedFields.description && (
              <PreviewRow label="Description"
                value={extractedFields.description.slice(0, 180) + (extractedFields.description.length > 180 ? "…" : "")}
                multiline />
            )}
            {extractedFields.client_industry && <PreviewRow label="Industry" value={extractedFields.client_industry} />}
            {extractedFields.budget_usd && <PreviewRow label="Budget" value={`$${Number(extractedFields.budget_usd).toLocaleString("en-US")}`} />}
            {extractedFields.timeline_weeks && <PreviewRow label="Timeline" value={`${extractedFields.timeline_weeks} weeks`} />}
            {extractedFields.team_size && <PreviewRow label="Team Size" value={String(extractedFields.team_size)} />}
            {extractedFields.technologies?.length ? <PreviewRow label="Technologies" value={extractedFields.technologies.join(", ")} /> : null}
          </div>

          {meta.fields_missing.length > 0 && (
            <div className="px-4 pb-3">
              <div className="flex items-start gap-2 bg-yellow-50 border border-yellow-200 rounded-lg px-3 py-2">
                <Info className="w-3.5 h-3.5 text-yellow-600 mt-0.5 flex-shrink-0" />
                <p className="text-xs text-yellow-700">
                  Missing: <strong>{meta.fields_missing.join(", ")}</strong> — fill these in manually after applying.
                </p>
              </div>
            </div>
          )}

          <div className="px-4 pb-4 flex gap-2">
            <button onClick={handleApply}
              className="flex-1 bg-brand-600 hover:bg-brand-700 text-white text-sm font-semibold py-2.5 rounded-lg transition-colors flex items-center justify-center gap-2">
              <CheckCircle className="w-4 h-4" /> Apply to form
            </button>
            <button onClick={handleReset}
              className="px-4 py-2.5 border border-gray-200 text-gray-600 text-sm font-medium rounded-lg hover:bg-gray-50 transition-colors">
              Discard
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

function PreviewRow({ label, value, multiline }: { label: string; value: string; multiline?: boolean }) {
  return (
    <div className="flex gap-3">
      <span className="text-xs text-gray-400 w-20 flex-shrink-0 pt-0.5">{label}</span>
      <span className={`text-xs text-gray-800 flex-1 ${multiline ? "leading-relaxed" : "truncate"}`}>{value}</span>
    </div>
  );
}
