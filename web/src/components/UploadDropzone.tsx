import { useRef, useState } from "react";

interface UploadDropzoneProps {
  onFile: (file: File) => void;
  disabled?: boolean;
  fileName?: string | null;
}

export function UploadDropzone({ onFile, disabled, fileName }: UploadDropzoneProps) {
  const [dragging, setDragging] = useState(false);
  const [rejected, setRejected] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  function handleFiles(files: FileList | null) {
    if (!files || files.length === 0) return;
    const f = files[0];
    if (!f.name.toLowerCase().endsWith(".xlsx")) {
      // Don't fail silently — tell the operator why nothing happened.
      setRejected(`"${f.name}" isn't an .xlsx workbook. Please upload an Excel .xlsx file.`);
      return;
    }
    setRejected(null);
    onFile(f);
  }

  return (
    <div>
      <div
        onDragOver={(e) => {
          e.preventDefault();
          if (!disabled) setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          if (!disabled) handleFiles(e.dataTransfer.files);
        }}
        className={`flex flex-col items-center rounded-card border-2 border-dashed p-6 text-center transition-colors ${
          dragging ? "border-accent bg-accent/5" : "border-border bg-surface-2"
        } ${disabled ? "opacity-50" : ""}`}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
          className="sr-only"
          disabled={disabled}
          onChange={(e) => {
            handleFiles(e.target.files);
            // Reset so selecting the SAME file again still fires onChange
            // (otherwise re-uploading the same workbook silently does nothing).
            e.target.value = "";
          }}
        />
        <svg width="34" height="34" viewBox="0 0 24 24" fill="none" aria-hidden="true"
             className={`mb-2 ${dragging ? "text-accent" : "text-text-secondary"}`}>
          <path d="M12 16V4m0 0L7.5 8.5M12 4l4.5 4.5" stroke="currentColor" strokeWidth="1.6"
                strokeLinecap="round" strokeLinejoin="round" />
          <path d="M4 14v3a3 3 0 0 0 3 3h10a3 3 0 0 0 3-3v-3" stroke="currentColor" strokeWidth="1.6"
                strokeLinecap="round" strokeLinejoin="round" />
        </svg>
        <p className="mb-1 font-display text-base">
          {fileName ? `Selected: ${fileName}` : "Drag & drop your workbook (.xlsx)"}
        </p>
        <p className="mb-3 text-sm text-text-secondary">or</p>
        <button
          type="button"
          disabled={disabled}
          onClick={() => inputRef.current?.click()}
          className="hover-lift min-h-[44px] rounded-control bg-accent px-4 text-sm font-semibold text-bg hover:bg-accent-hover disabled:opacity-50"
        >
          {fileName ? "Choose a different file" : "Choose file"}
        </button>
      </div>
      {rejected && (
        <p role="alert" className="mt-2 text-sm text-error">
          {rejected}
        </p>
      )}
    </div>
  );
}
