import { check } from "k6";
import http from "k6/http";
import { baseUrl, steadyRate } from "./shared.js";

const BASE_URL = baseUrl();
const OK = 200;
const CREATED = 201;
// Each iteration sends two requests, and the api allows 300 a minute per client IP.
const ITERATIONS_PER_SECOND = 2;
const ORDER = JSON.stringify({ customerRef: "load-customer", amountMinor: 1999, currency: "EUR" });

export const options = {
  scenarios: { orders: steadyRate(ITERATIONS_PER_SECOND) },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    "http_req_duration{name:create}": ["p(95)<500"],
    "http_req_duration{name:read}": ["p(95)<300"],
    checks: ["rate>0.99"],
  },
};

/** A dev session (AUTH_DEV_SESSIONS, local and test only) with a tenant per virtual user; staging needs your real auth here. */
function sessionHeaders() {
  return {
    "x-dev-user": "load-user",
    "x-dev-tenant": `load-${__VU}`,
    "x-dev-permissions": "orders:create,orders:read",
  };
}

/** Creates an order with a fresh Idempotency-Key, then reads it back in the same tenant. */
export default function () {
  const headers = sessionHeaders();
  const created = http.post(`${BASE_URL}/orders`, ORDER, {
    headers: {
      ...headers,
      "content-type": "application/json",
      "idempotency-key": crypto.randomUUID(),
    },
    tags: { name: "create" },
  });
  if (!check(created, { "create answers 201": (r) => r.status === CREATED })) return;
  const read = http.get(`${BASE_URL}/orders/${created.json("id")}`, {
    headers,
    tags: { name: "read" },
  });
  check(read, { "read answers 200": (r) => r.status === OK });
}
