import test from "node:test";
import assert from "node:assert/strict";

function makeMemoryStorage() {
  const store = new Map();
  return {
    getItem: (key) => (store.has(key) ? store.get(key) : null),
    setItem: (key, value) => store.set(key, String(value)),
    removeItem: (key) => store.delete(key),
  };
}

globalThis.window = { sessionStorage: makeMemoryStorage() };

import {
  AUTH_TOKEN_KEY,
  canDelete,
  canUpload,
  canVerify,
  canViewAll,
  clearToken,
  getToken,
  getUser,
  isAuthenticated,
  ROLES,
  setToken,
  setUser,
  validateLogin,
} from "./auth.mjs";

test("canUpload allows JUDGE, LAWYER and ADMIN", () => {
  assert.equal(canUpload(ROLES.JUDGE), true);
  assert.equal(canUpload(ROLES.LAWYER), true);
  assert.equal(canUpload(ROLES.ADMIN), true);
});

test("canViewAll allows ADMIN, LAWYER, JUDGE", () => {
  assert.equal(canViewAll(ROLES.ADMIN), true);
  assert.equal(canViewAll(ROLES.LAWYER), true);
  assert.equal(canViewAll(ROLES.JUDGE), true);
});

test("canDelete is ADMIN-only", () => {
  assert.equal(canDelete(ROLES.ADMIN), true);
  assert.equal(canDelete(ROLES.JUDGE), false);
  assert.equal(canDelete(ROLES.LAWYER), false);
});

test("canVerify is JUDGE-only", () => {
  assert.equal(canVerify(ROLES.JUDGE), true);
  assert.equal(canVerify(ROLES.ADMIN), false);
  assert.equal(canVerify(ROLES.LAWYER), false);
});

test("token storage roundtrip via session storage", () => {
  setToken("abc.def.ghi");
  assert.equal(getToken(), "abc.def.ghi");
  assert.equal(isAuthenticated(), true);
  clearToken();
  assert.equal(getToken(), null);
  assert.equal(isAuthenticated(), false);
});

test("user storage roundtrip", () => {
  setUser({ email: "judge@justicechain.local", role: ROLES.JUDGE });
  assert.deepEqual(getUser(), { email: "judge@justicechain.local", role: ROLES.JUDGE });
  clearToken();
  assert.equal(getUser(), null);
});

test("validateLogin flags missing fields and weak passwords", () => {
  assert.equal(validateLogin("", "").email, "Enter a valid email address.");
  assert.equal(validateLogin("a@b.co", "short").password, "Password must be at least 8 characters.");
  assert.deepEqual(validateLogin("judge@justicechain.local", "Judge@123"), {});
});

test("AUTH_TOKEN_KEY constant matches storage key", () => {
  assert.equal(AUTH_TOKEN_KEY, "justicechain.token");
});