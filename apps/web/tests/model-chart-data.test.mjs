import test from "node:test";
import assert from "node:assert/strict";
import { architecturesForGraphTabs, historyForGraphTab } from "../src/components/dashboard/model-detail/model-chart-data.ts";

const row = (architecture, epoch) => ({
  architecture, epoch, train_accuracy: 0.5, val_accuracy: 0.5,
  train_loss: 0.7, val_loss: 0.8, val_f1: 0.5, learning_rate: 0.001,
});

test("graph tabs follow selected architectures and exclude stale history", () => {
  const history = [row("MobileNetV3-Large", 1), row("ResNet50", 1), row("ConvNeXt-Tiny", 1)];
  assert.deepEqual(architecturesForGraphTabs(["MobileNetV3-Large", "ResNet50"], history), ["MobileNetV3-Large", "ResNet50"]);
});

test("each graph tab receives only its own architecture history", () => {
  const history = [row("MobileNetV3-Large", 1), row("ResNet50", 1), row("MobileNetV3-Large", 2)];
  assert.deepEqual(historyForGraphTab(history, "ResNet50"), [row("ResNet50", 1)]);
  assert.deepEqual(historyForGraphTab(history, "ConvNeXt-Tiny"), []);
});

test("legacy runs infer tabs from history when selected architectures are missing", () => {
  const history = [row("MobileNetV3-Large", 1), row("ResNet50", 1)];
  assert.deepEqual(architecturesForGraphTabs([], history), ["MobileNetV3-Large", "ResNet50"]);
});
