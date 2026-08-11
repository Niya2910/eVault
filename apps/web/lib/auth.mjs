export const ROLES = {
  ADMIN: "ADMIN",
  JUDGE: "JUDGE",
  LAWYER: "LAWYER",
};

export const AUTH_TOKEN_KEY = "justicechain.token";
export const AUTH_USER_KEY = "justicechain.user";

// NEW RBAC: upload granted to JUDGE, LAWYER and ADMIN.
// (Previously only ADMIN + LAWYER — JUDGE was wrongly excluded.)
const CAN_UPLOAD = new Set([ROLES.JUDGE, ROLES.LAWYER, ROLES.ADMIN]);
const CAN_VIEW_ALL = new Set([ROLES.ADMIN, ROLES.LAWYER, ROLES.JUDGE]);
const CAN_DELETE = new Set([ROLES.ADMIN]);
const CAN_VERIFY = new Set([ROLES.JUDGE]);

export function canUpload(role) {
  return CAN_UPLOAD.has(role);
}

export function canViewAll(role) {
  return CAN_VIEW_ALL.has(role);
}

export function canDelete(role) {
  return CAN_DELETE.has(role);
}

export function canVerify(role) {
  return CAN_VERIFY.has(role);
}

export function canGenerateKeys(role) {
  // RBAC: JUDGE and ADMIN may generate single-use access keys in Judge Lock.
  return role === ROLES.JUDGE || role === ROLES.ADMIN;
}

export function canUnlock(role) {
  // RBAC: only LAWYER may unlock with a Judge-issued key. Judges generate keys
  // (see canGenerateKeys), so the Unlock action is hidden for JUDGE as well as
  // ADMIN.
  return role === ROLES.LAWYER;
}

export function hasRole(user, role) {
  return Boolean(user && user.role === role);
}

export function getToken() {
  if (typeof window === "undefined") return null;
  return window.sessionStorage.getItem(AUTH_TOKEN_KEY);
}

export function setToken(token) {
  if (typeof window === "undefined") return;
  window.sessionStorage.setItem(AUTH_TOKEN_KEY, token);
}

export function clearToken() {
  if (typeof window === "undefined") return;
  window.sessionStorage.removeItem(AUTH_TOKEN_KEY);
  window.sessionStorage.removeItem(AUTH_USER_KEY);
}

export function getUser() {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.sessionStorage.getItem(AUTH_USER_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function setUser(user) {
  if (typeof window === "undefined") return;
  window.sessionStorage.setItem(AUTH_USER_KEY, JSON.stringify(user));
}

export function isAuthenticated() {
  return Boolean(getToken());
}

export function validateLogin(email, password) {
  const errors = {};
  if (!email || !email.includes("@")) errors.email = "Enter a valid email address.";
  if (!password || password.length < 8) errors.password = "Password must be at least 8 characters.";
  return errors;
}