export type ComparisonMetric = {
  model: string;
  status: "evaluated" | "failed" | "pending";
  accuracy: number | null;
  macro_f1: number | null;
  weighted_f1: number | null;
  precision: number | null;
  recall: number | null;
  latency_ms: number | null;
  duration_seconds: number | null;
  artifact_size_bytes: number | null;
  score: number | null;
};

export type ComparisonContext = {
  project_name: string;
  run_id: string;
  class_count: number;
  test_size: number;
  hardware: string;
  precision: string;
  batch_size: number;
  threads: number;
  warmup_runs: number;
  timing_runs: number;
};
