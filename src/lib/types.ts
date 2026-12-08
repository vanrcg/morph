export type CompressionPreset = "lossless" | "balanced" | "maximum";
export type PageSizeOption = "fit" | "a4" | "letter";
export type OrientationOption = "auto" | "portrait" | "landscape";
export type MarginOption = "none" | "small" | "normal";
export type DpiOption = 150 | 200 | 300;

export interface ConverterInfo {
  id: string;
  label: string;
  category: string;
  sourceExts: string[];
  targetExts: string[];
  maxSizeMb: number;
  optionsSchema?: Record<string, unknown>;
}

export interface FormatsResponse {
  limits: {
    maxFileSizeMb: number;
    maxBatchFiles: number;
  };
  sources: Record<string, string[]>;
  converters: ConverterInfo[];
}

export interface ConvertResponse {
  downloadUrl: string;
  filename: string;
  contentType: string;
  expiresAt: number;
  ttlSeconds: number;
  inputBytes?: number;
  outputBytes?: number;
}

export type QueueStatus = "queued" | "uploading" | "converting" | "ready" | "error";

export interface QueuedFile {
  id: string;
  file: File;
  ext: string;
  status: QueueStatus;
  error?: string;
}
