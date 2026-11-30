export const MAX_FILE_BYTES = 5 * 1024 * 1024;

/** Upload formats accepted for now. Extend here when the backend supports more. */
export const ALLOWED_TYPES: Record<string, string> = {
  "image/jpeg": "JPG",
  "image/png": "PNG",
  "image/webp": "WEBP",
  "application/pdf": "PDF",
};

export const ACCEPT_ATTR = Object.keys(ALLOWED_TYPES).join(",");
export const ALLOWED_LABEL = Object.values(ALLOWED_TYPES).join(", ");

/** Returns an error message, or null when the file is fine. */
export function validateFile(file: File): string | null {
  if (!ALLOWED_TYPES[file.type]) return `Only ${ALLOWED_LABEL} files are supported for now.`;
  if (file.size > MAX_FILE_BYTES) return "File is over 5 MB. Please compress and try again.";
  return null;
}

export function formatBytes(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}
