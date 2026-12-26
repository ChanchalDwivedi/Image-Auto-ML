export const ARCHITECTURES = [
  { id: "resnet50", api: "ResNet50", name: "ResNet50", tradeoff: "Established convolutional baseline with a larger model footprint.", illustration: "resnet50.svg" },
  { id: "efficientnet_v2_s", api: "EfficientNetV2-S", name: "EfficientNetV2-S", tradeoff: "Balances model size and compute; training requirements still depend on the data.", illustration: "efficientnetv2-s.svg" },
  { id: "mobilenet_v3_large", api: "MobileNetV3-Large", name: "MobileNetV3-Large", tradeoff: "Designed for smaller devices and lower inference cost.", illustration: "mobilenetv3-large.svg" },
  { id: "convnext_tiny", api: "ConvNeXt-Tiny", name: "ConvNeXt-Tiny", tradeoff: "Modern convolutional design with a larger compute budget.", illustration: "convnext-tiny.svg" },
  { id: "vit_b_16", api: "ViT-B/16", name: "ViT-B/16", tradeoff: "Transformer architecture that can need more data and compute.", illustration: "Advanced Visual Understanding.png" },
] as const;

export type ArchitectureId = (typeof ARCHITECTURES)[number]["id"];
export type ArchitectureApiId = (typeof ARCHITECTURES)[number]["api"];
export type WizardClass = { name: string; description: string };
export type WizardInputs = {
  name: string;
  classes: WizardClass[];
  selected_architectures: ArchitectureId[];
};
export type FieldErrors = Record<string, string>;

export const initialInputs = (): WizardInputs => ({
  name: "",
  classes: [
    { name: "", description: "" },
    { name: "", description: "" },
  ],
  selected_architectures: [],
});

export function normalizeLabel(value: string): string {
  return value.trim().replace(/\s+/g, " ");
}

export function cleanInputs(value: WizardInputs): WizardInputs {
  return {
    name: normalizeLabel(value.name),
    classes: value.classes.map((item) => ({
      name: normalizeLabel(item.name),
      description: item.description.trim(),
    })),
    selected_architectures: [...new Set(value.selected_architectures)],
  };
}

export function toApiArchitectures(ids: ArchitectureId[]): ArchitectureApiId[] {
  return ids.flatMap((id) => {
    const match = ARCHITECTURES.find((item) => item.id === id);
    return match ? [match.api] : [];
  });
}

export function fromApiArchitectures(values: string[] | null | undefined): ArchitectureId[] {
  return (values ?? []).flatMap((value) => {
    const match = ARCHITECTURES.find((item) => item.api === value);
    return match ? [match.id] : [];
  });
}

export function validateDetails(value: WizardInputs): FieldErrors {
  const name = normalizeLabel(value.name);
  if (name.length < 3 || name.length > 80) {
    return { name: "Enter a project name between 3 and 80 characters." };
  }
  return {};
}

export function validateClasses(value: WizardInputs): FieldErrors {
  const errors: FieldErrors = {};
  if (value.classes.length < 2 || value.classes.length > 5) {
    errors.classes = "Add between 2 and 5 image classes.";
  }
  const seen = new Set<string>();
  value.classes.forEach((item, index) => {
    const name = normalizeLabel(item.name);
    const description = item.description.trim();
    if (name.length < 2 || name.length > 50) {
      errors[`classes.${index}.name`] = "Enter a class name between 2 and 50 characters.";
    } else {
      const key = name.toLocaleLowerCase("en-US");
      if (seen.has(key)) errors[`classes.${index}.name`] = "Class names must be unique.";
      seen.add(key);
    }
    if (description.length < 20 || description.length > 500) {
      errors[`classes.${index}.description`] = "Describe visible traits in at least 20 characters (maximum 500).";
    }
  });
  return errors;
}

export function validateArchitectures(value: WizardInputs): FieldErrors {
  const allowed = new Set<string>(ARCHITECTURES.map((item) => item.id));
  if (
    value.selected_architectures.length === 0 ||
    value.selected_architectures.some((id) => !allowed.has(id))
  ) {
    return { selected_architectures: "Select at least one supported architecture." };
  }
  return {};
}

export function validateForDraft(value: WizardInputs): FieldErrors {
  return { ...validateDetails(value), ...validateClasses(value) };
}
