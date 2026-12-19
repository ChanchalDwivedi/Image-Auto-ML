export const homeSections = [
  { label: "Home", href: "/#home" },
  { label: "Features", href: "/#features" },
  { label: "How It Works", href: "/#how-it-works" },
  { label: "Architectures", href: "/#architectures" },
] as const;

export const architectures = [
  {
    name: "ResNet50",
    note: "Established CNN baseline with a larger footprint than lightweight alternatives.",
    fit: "A useful comparison baseline when resources allow.",
  },
  {
    name: "EfficientNetV2-S",
    note: "Designed to balance model capacity and computational efficiency.",
    fit: "Consider when the accuracy and resource tradeoff matters.",
  },
  {
    name: "MobileNetV3-Large",
    note: "Mobile-oriented CNN with a comparatively compact design.",
    fit: "Consider for constrained inference environments.",
  },
  {
    name: "ConvNeXt-Tiny",
    note: "Modern convolutional architecture with a larger compute profile.",
    fit: "Compare against the CNN baseline on the same held-out data.",
  },
  {
    name: "ViT-B/16",
    note: "Transformer architecture with different data and compute demands.",
    fit: "Evaluate only when resources and sample quality support it.",
  },
] as const;

export const workflow = [
  ["Define Your Idea", "Define the project, classes and selected model architectures."],
  ["Let AI Prepare Your Data", "Collect, validate, clean and organize relevant images."],
  ["Train Your Models", "Train selected architectures and follow actual project progress."],
  ["Compare and Discover", "Explore model performance, comparisons and analytics."],
  ["Test, Download and Use", "Test predictions and integrate trained models into other applications."],
] as const;
