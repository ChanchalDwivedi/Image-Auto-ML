import assert from "node:assert/strict";
import test from "node:test";
import { validateContact, validateGuestDemo } from "../src/lib/validation.ts";

const validClasses = [
  { name: "Healthy leaf", description: "A green leaf with no visible spots" },
  { name: "Diseased leaf", description: "A leaf with visible dark spotting" },
];

test("guest demo accepts distinct described classes and one architecture", () => {
  assert.deepEqual(validateGuestDemo("Leaf classifier", validClasses, ["ResNet50"]), []);
});

test("guest demo rejects duplicates, short descriptions, and empty architecture selection", () => {
  const errors = validateGuestDemo("Leaf classifier", [validClasses[0], { name: " healthy leaf ", description: "too short" }], []);
  assert.ok(errors.some((message) => message.includes("Class names must be different")));
  assert.ok(errors.some((message) => message.includes("description must be")));
  assert.ok(errors.some((message) => message.includes("Select at least one architecture")));
});

test("guest demo enforces project and class count bounds", () => {
  const errors = validateGuestDemo("x", [validClasses[0]], ["ResNet50"]);
  assert.ok(errors.some((message) => message.includes("Project name")));
  assert.ok(errors.some((message) => message.includes("between 2 and 10")));
});

test("contact check accepts valid input without claiming delivery", () => {
  assert.deepEqual(validateContact({ name: "Ada", email: "ada@example.org", subject: "Question", message: "A complete message for review." }), []);
});

test("contact check rejects invalid email and short fields", () => {
  const errors = validateContact({ name: "A", email: "invalid", subject: "x", message: "short" });
  assert.equal(errors.length, 4);
});
