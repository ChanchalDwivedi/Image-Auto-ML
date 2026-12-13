export const homeSections = [
  { label: "Home", href: "/#home" },
  { label: "Features", href: "/#features" },
  { label: "How It Works", href: "/#how-it-works" },
  { label: "Supported Architectures", href: "/#architectures" },
  { label: "Showcase", href: "/#showcase" },
  { label: "FAQ", href: "/#faq" },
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
  ["Describe", "Name the project and describe each class."],
  ["Analyze", "Gemini checks ambiguity and visual feasibility."],
  ["Collect", "Find eligible, attributed images."],
  ["Validate", "Reject corrupt, duplicate, or uncertain images."],
  ["Prepare", "Explore, balance, and split the dataset."],
  ["Train", "Train selected architectures sequentially."],
  ["Compare", "Evaluate on the same held-out images."],
  ["Try", "Test a model in the playground."],
  ["Export", "Download verified model packages."],
] as const;
