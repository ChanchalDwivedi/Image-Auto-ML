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
  ["Describe your classes", "Name the project and describe each class."],
  ["Analyze requirements", "Review class descriptions for clarity and visual feasibility."],
  ["Collect images", "Gather suitable images for each class."],
  ["Validate images", "Reject corrupt, duplicate, or uncertain images."],
  ["Prepare dataset", "Explore, balance, and split the dataset."],
  ["Train models", "Train the selected models in a managed sequence."],
  ["Compare results", "Evaluate on the same held-out images."],
  ["Test predictions", "Test a model in the playground."],
  ["Export model", "Download verified model packages."],
] as const;
