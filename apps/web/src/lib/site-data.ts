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

export const faqs = [
  ["What is CLASVIORA AI?", "CLASVIORA AI is a no-code image classification platform designed to help you turn class descriptions into trained, downloadable models."],
  ["Do I need coding or machine learning knowledge?", "No. The planned workflow is designed for people who want to build image classifiers without writing machine learning code."],
  ["Do I need to provide my own dataset?", "The planned workflow collects and prepares eligible images from approved sources. Dataset availability and suitability are not guaranteed."],
  ["Can I train multiple models?", "Yes. You can select individual architectures, recommended models or all five supported architectures for comparison."],
  ["How long does model training take?", "Training time depends on the project, dataset and available resources. CLASVIORA AI will show recorded progress when training is connected; it does not promise a fixed duration."],
  ["Can I download and use trained models?", "The planned product provides verified model packages when an export is available. The current public preview does not create downloadable models."],
  ["Can I test a model before downloading?", "The planned prediction playground lets you test completed models. The current public preview does not run inference."],
  ["How is my data protected?", "The product is designed around private project artifacts, ownership checks and retention controls. Final enforcement and provider configuration still require verification before launch."],
  ["Can I use CLASVIORA AI on mobile devices?", "The responsive web application is designed for mobile browsers, with installable PWA behavior varying by browser and device."],
  ["Who is VIORA?", "VIORA is CLASVIORA's deterministic digital robot companion. VIORA is separate from the AI support assistant and does not fabricate processing progress."],
] as const;
