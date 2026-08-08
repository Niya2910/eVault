export const UP = "UP";
export const OFFLINE = "OFFLINE";
export const DEGRADED = "DEGRADED";

export function classifyStatus(payload, error) {
  if (error || !payload || typeof payload.gateway !== "string") {
    return { overall: OFFLINE, gateway: OFFLINE, services: [] };
  }

  const gatewayStatus = payload.gateway.toUpperCase() === "UP" ? UP : OFFLINE;
  const services = Array.isArray(payload.services) ? payload.services : [];

  const normalized = services.map((item) => ({
    service: item && item.service ? item.service : "unknown",
    status: item && item.status ? item.status.toUpperCase() : OFFLINE,
  }));

  if (gatewayStatus === OFFLINE) {
    return { overall: OFFLINE, gateway: OFFLINE, services: normalized };
  }
  if (normalized.length === 0) {
    return { overall: OFFLINE, gateway: OFFLINE, services: normalized };
  }
  if (normalized.every((item) => item.status === UP)) {
    return { overall: UP, gateway: UP, services: normalized };
  }
  return { overall: DEGRADED, gateway: UP, services: normalized };
}