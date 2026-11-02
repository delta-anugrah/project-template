// k6 runs these scripts, not Node: __ENV holds the variables that make load passes in.
const DEFAULT_DURATION = "1m";
const MAX_VIRTUAL_USERS = 50;

/** The target's address without a trailing slash; there is no default, so a run never hits a host by accident. */
export function baseUrl() {
  const url = __ENV.BASE_URL;
  if (!url) throw new Error("set BASE_URL, for example BASE_URL=https://staging.example.com");
  return url.replace(/\/+$/, "");
}

/** A steady number of iterations per second for DURATION; RATE overrides the script's default rate. */
export function steadyRate(defaultRate) {
  return {
    executor: "constant-arrival-rate",
    rate: Number(__ENV.RATE ?? defaultRate),
    timeUnit: "1s",
    duration: __ENV.DURATION ?? DEFAULT_DURATION,
    preAllocatedVUs: defaultRate,
    maxVUs: MAX_VIRTUAL_USERS,
  };
}
