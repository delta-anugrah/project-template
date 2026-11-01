import { check } from "k6";
import http from "k6/http";
import { baseUrl, steadyRate } from "./shared.js";

const BASE_URL = baseUrl();
const OK = 200;
// The probes allow 600 calls a minute per client IP, so the default rate stays under that.
const CALLS_PER_SECOND = 5;

export const options = {
  scenarios: { ready: steadyRate(CALLS_PER_SECOND) },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<200"],
    checks: ["rate>0.99"],
  },
};

/** The readiness probe also pings the database, so it measures the api and its pool together. */
export default function () {
  const response = http.get(`${BASE_URL}/health/ready`);
  check(response, { "ready answers 200": (r) => r.status === OK });
}
