import test from "node:test";
import assert from "node:assert/strict";

import { classifyStatus, UP, OFFLINE, DEGRADED } from "../lib/status.mjs";

test("classifies full outage (fetch error) as OFFLINE", () => {
  const result = classifyStatus(null, new Error("network down"));
  assert.equal(result.overall, OFFLINE);
  assert.equal(result.gateway, OFFLINE);
});

test("classifies empty payload as OFFLINE", () => {
  const result = classifyStatus(undefined, undefined);
  assert.equal(result.overall, OFFLINE);
});

test("classifies all services up as UP", () => {
  const result = classifyStatus(
    {
      gateway: "UP",
      services: [
        { service: "identity-service", status: "UP" },
        { service: "vault-service", status: "UP" },
      ],
    },
    undefined
  );
  assert.equal(result.overall, UP);
  assert.equal(result.gateway, UP);
  assert.equal(result.services.length, 2);
});

test("classifies partial outage as DEGRADED", () => {
  const result = classifyStatus(
    {
      gateway: "UP",
      services: [
        { service: "identity-service", status: "UP" },
        { service: "vault-service", status: "OFFLINE" },
      ],
    },
    undefined
  );
  assert.equal(result.overall, DEGRADED);
  assert.equal(result.services[1].status, OFFLINE);
});

test("classifies gateway down as OFFLINE", () => {
  const result = classifyStatus(
    { gateway: "DOWN", services: [] },
    undefined
  );
  assert.equal(result.overall, OFFLINE);
  assert.equal(result.gateway, OFFLINE);
});