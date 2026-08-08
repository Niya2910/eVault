import { test } from "node:test";
import assert from "node:assert/strict";

import {
  trustLabel,
  trustColor,
  verifyMessage,
  LABELS,
  COLORS,
} from "./trust.mjs";

test("trustLabel returns friendly labels", () => {
  assert.equal(trustLabel("PENDING"), "Pending Trust");
  assert.equal(trustLabel("REGISTERED"), "Registered");
  assert.equal(trustLabel("VERIFIED"), "Verified");
  assert.equal(trustLabel("FAILED"), "Integrity Failed");
  assert.equal(trustLabel("NOT_REGISTERED"), "Not Registered");
  assert.equal(trustLabel("TRUST_REGISTRATION_FAILED"), "Registration Failed");
});

test("trustLabel falls back to raw status", () => {
  assert.equal(trustLabel("UNKNOWN"), "UNKNOWN");
});

test("trustColor maps known statuses", () => {
  assert.equal(trustColor("VERIFIED"), COLORS.VERIFIED);
  assert.equal(trustColor("FAILED"), COLORS.FAILED);
  assert.equal(trustColor("nope"), "#94a3b8");
});

test("verifyMessage describes outcomes", () => {
  assert.equal(
    verifyMessage("VERIFIED"),
    "The current file matches the registered cryptographic record.",
  );
  assert.equal(
    verifyMessage("FAILED"),
    "The current file does not match the registered cryptographic record.",
  );
  assert.equal(
    verifyMessage("NOT_REGISTERED"),
    "This asset has no ledger record — register its trust first.",
  );
  assert.equal(verifyMessage(null), "Integrity verification is pending.");
});

test("LABELS and COLORS cover all TRUST_STATUS values", () => {
  const statuses = [
    "PENDING",
    "REGISTERED",
    "VERIFIED",
    "FAILED",
    "NOT_REGISTERED",
    "TRUST_REGISTRATION_FAILED",
  ];
  for (const s of statuses) {
    assert.ok(LABELS[s], `missing label for ${s}`);
    assert.ok(COLORS[s], `missing color for ${s}`);
  }
});