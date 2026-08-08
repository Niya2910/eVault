import test from "node:test";
import assert from "node:assert/strict";

import {
  ALLOWED_EXTENSIONS,
  isAllowedFile,
  isTooLarge,
  formatBytes,
  formatDate,
  errorMessageFor,
  extractStatus,
} from "../lib/assets.mjs";

test("allows pdf docx png jpg jpeg", () => {
  assert.deepEqual(ALLOWED_EXTENSIONS, ["pdf", "docx", "png", "jpg", "jpeg"]);
  assert.equal(isAllowedFile({ name: "case.PDF" }), true);
  assert.equal(isAllowedFile({ name: "note.docx" }), true);
  assert.equal(isAllowedFile({ name: "photo.jpeg" }), true);
});

test("rejects unsupported types", () => {
  assert.equal(isAllowedFile({ name: "malware.exe" }), false);
  assert.equal(isAllowedFile({ name: "noextension" }), false);
});

test("flags files above 25MB", () => {
  assert.equal(isTooLarge({ size: 25 * 1024 * 1024 }), false);
  assert.equal(isTooLarge({ size: 25 * 1024 * 1024 + 1 }), true);
});

test("formatBytes renders units", () => {
  assert.equal(formatBytes(0), "0 B");
  assert.equal(formatBytes(1024), "1.0 KB");
  assert.equal(formatBytes(25 * 1024 * 1024), "25.0 MB");
});

test("formatDate handles invalid input", () => {
  assert.equal(formatDate(null), "-");
  assert.equal(formatDate("not-a-date"), "-");
  assert.match(formatDate("2026-08-08T10:00:00Z"), /2026/);
});

test("errorMessageFor maps status codes", () => {
  assert.match(errorMessageFor(400), /Unsupported file type/);
  assert.match(errorMessageFor(413), /too large/i);
  assert.match(errorMessageFor(404), /not found/i);
  assert.match(errorMessageFor(500), /Encryption or storage failed/i);
  assert.match(errorMessageFor(502), /unreachable/i);
  assert.match(errorMessageFor(0), /Upload failed/i);
});

test("extractStatus reads status or getStatus", () => {
  assert.equal(extractStatus({ status: 413 }), 413);
  assert.equal(extractStatus({ getStatus: () => 500 }), 500);
  assert.equal(extractStatus(null), 0);
});