export type ModelDetailData = {
  project: { id: string; name: string };
  run: { id: string; dataset_id: string; status: string; created_at: string; test_size: number; selected_architectures?: string[]; recommended_architecture?: string | null };
  model: { architecture: string; status: string; accuracy: number | null; macro_precision: number | null; macro_recall: number | null; macro_f1: number | null; weighted_precision: number | null; weighted_recall: number | null; weighted_f1: number | null; correct: number | null; incorrect: number | null; latency_ms: number | null; end_to_end_latency_ms: number | null; duration_seconds: number | null; artifact_size_bytes: number | null; total_params: number | null; trainable_params: number | null; best_epoch: number | null; score: number | null };
  history: Array<{ architecture?: string; epoch: number; train_accuracy: number | null; val_accuracy: number | null; train_loss: number | null; val_loss: number | null; val_f1: number | null; learning_rate: number | null }>;
  confusion: { labels: string[]; raw: number[][]; normalized: number[][] } | null;
  classes: Array<{ label: string; support: number; precision: number | null; recall: number | null; f1: number | null }>;
  dataset: { counts: Record<string, number | null>; splits: Record<string, number | null>; dimensions: string | null; formats: Record<string, number> | null; source: string | null; license: string | null; expired: boolean };
  technical: { framework: string | null; weights: string | null; transfer_learning: string | null; preprocess: Record<string, unknown>; class_map: Record<string, number>; config: Record<string, unknown>; seed: number | null; hardware: Record<string, unknown>; versions: Record<string, string>; artifact_available: boolean; retention: string | null };
};
