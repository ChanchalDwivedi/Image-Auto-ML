import test from "node:test";
import assert from "node:assert/strict";
import { ARCHITECTURES, cleanInputs, fromApiArchitectures, toApiArchitectures, validateClasses, validateDetails } from "../src/lib/wizard/validation.ts";

test("wizard normalizes project and class inputs within the approved limits", () => {
  const value = cleanInputs({ name: "  Garden   birds ", classes: [
    { name: "  Robin ", description: " A red-breasted bird with a small rounded body. " },
    { name: "Blue tit", description: "A small blue and yellow bird with a compact body." },
  ], selected_architectures: [] });
  assert.equal(value.name, "Garden birds");
  assert.equal(value.classes[0].name, "Robin");
  assert.deepEqual(validateDetails(value), {});
  assert.deepEqual(validateClasses(value), {});
});

test("wizard maps all five frontend architecture IDs to canonical API values", () => {
  const ids = ARCHITECTURES.map((item) => item.id);
  const canonical = toApiArchitectures(ids);
  assert.deepEqual(canonical, ["ResNet50", "EfficientNetV2-S", "MobileNetV3-Large", "ConvNeXt-Tiny", "ViT-B/16"]);
  assert.deepEqual(fromApiArchitectures(canonical), ids);
});

test("wizard rejects duplicate class names ignoring case", () => {
  const errors = validateClasses({ name: "Pets", classes: [
    { name: "Cat", description: "A cat with pointed ears, whiskers, and a short snout." },
    { name: " cAT ", description: "A second description that must not reuse the same class label." },
  ], selected_architectures: [] });
  assert.equal(errors["classes.1.name"], "Class names must be unique.");
});

test("wizard rejects visible descriptions shorter than the API's 20-character minimum", () => {
  const errors = validateClasses({ name: "Pets", classes: [
    { name: "Cat", description: "A short description" },
    { name: "Dog", description: "A dog with a longer visible description." },
  ], selected_architectures: [] });
  assert.equal(errors["classes.0.description"], "Describe visible traits in at least 20 characters (maximum 500).");
  assert.equal(errors["classes.1.description"], undefined);
});
