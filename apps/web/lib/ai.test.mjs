import test from "node:test";
import assert from "node:assert/strict";

import {
  INSUFFICIENT_EVIDENCE,
  INDEXED,
  SUPPORTED,
  aiErrorMessage,
  aiStatusColor,
  aiStatusLabel,
  confidenceColor,
  confidenceLabel,
} from "./ai.mjs";

test("confidenceLabel maps supported and insufficient results", () => {
  assert.match(confidenceLabel(SUPPORTED), /Supported/);
  assert.match(confidenceLabel(INSUFFICIENT_EVIDENCE), /Insufficient evidence/);
  assert.equal(confidenceLabel("garbage"), "Unknown");
});

test("confidenceColor signals green for supported, amber for insufficient", () => {
  assert.equal(confidenceColor(SUPPORTED), "#22c55e");
  assert.equal(confidenceColor(INSUFFICIENT_EVIDENCE), "#eab308");
  assert.equal(confidenceColor("garbage"), "#94a3b8");
});

test("aiStatusLabel humanizes every index status", () => {
  assert.equal(aiStatusLabel(INDEXED), "Indexed");
  assert.equal(aiStatusLabel("INDEX_FAILED"), "Index failed");
  assert.equal(aiStatusLabel(undefined), "Unknown");
});

test("aiStatusColor greens indexed and reds failures", () => {
  assert.equal(aiStatusColor(INDEXED), "#22c55e");
  assert.equal(aiStatusColor("INDEX_FAILED"), "#ef4444");
});

test("aiErrorMessage prefers the server detail and maps statuses otherwise", () => {
  assert.equal(aiErrorMessage(400, { detail: "custom" }, "x"), "custom");
  assert.match(aiErrorMessage(0, {}, "fallback"), /fallback/);
  assert.match(aiErrorMessage(503, {}, "x"), /AI provider/);
  const unsupported = aiErrorMessage(400, {}, "x");
  assert.match(unsupported, /PDF/);
});