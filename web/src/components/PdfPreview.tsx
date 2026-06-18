import { useEffect } from "react";

interface PdfPreviewProps {
  url: string | null;
  title: string;
}

export function PdfPreview({ url, title }: PdfPreviewProps) {
  // Revoke the object URL when it changes / unmounts to avoid leaks.
  useEffect(() => {
    return () => {
      if (url) URL.revokeObjectURL(url);
    };
  }, [url]);

  if (!url) return null;
  return (
    <div className="overflow-hidden rounded-card border border-border bg-surface-2">
      <iframe title={title} src={url} className="h-[600px] w-full" />
    </div>
  );
}
