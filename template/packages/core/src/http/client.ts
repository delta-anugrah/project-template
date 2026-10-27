// managed by project-template: change it upstream
import type { Clock } from "../clock.js";
import { currentContext } from "../context.js";
import { AppError } from "../errors/app-error.js";
import { type Breaker, type BreakerOptions, createBreaker } from "./breaker.js";
import { assertPublicUrl, type Resolve } from "./ssrf.js";

export type HttpRequestInit = RequestInit & { idempotent?: boolean; userSupplied?: boolean };

export interface HttpClient {
  request(url: string, init?: HttpRequestInit): Promise<Response>;
}

export type HttpClientOptions = {
  timeoutMs: number;
  retries: number;
  breaker?: BreakerOptions;
  clock: Clock;
  fetchImpl?: typeof fetch;
  sleep?: (ms: number) => Promise<void>;
  random?: () => number;
  resolve?: Resolve;
};

const BASE_DELAY_MS = 100;
const MAX_DELAY_MS = 5000;
const BACKOFF_FACTOR = 2;
const STATUS_REQUEST_TIMEOUT = 408;
const STATUS_TOO_MANY_REQUESTS = 429;
const SERVER_ERROR_MIN = 500;
const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);
const NO_BREAKER: Breaker = { allow: () => true, success: () => {}, failure: () => {} };

const realSleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

type Attempt = { response: Response } | { error: unknown };

function isIdempotent(init: HttpRequestInit): boolean {
  return init.idempotent ?? SAFE_METHODS.has((init.method ?? "GET").toUpperCase());
}

function withRequestId(headers: HeadersInit | undefined): Headers {
  const result = new Headers(headers);
  const requestId = currentContext()?.requestId;
  if (requestId) result.set("x-request-id", requestId);
  return result;
}

function backoff(attempt: number, random: () => number): number {
  return random() * Math.min(MAX_DELAY_MS, BASE_DELAY_MS * BACKOFF_FACTOR ** attempt);
}

function isRetryable(result: Attempt): boolean {
  if ("error" in result) return true;
  const { status } = result.response;
  return (
    status === STATUS_REQUEST_TIMEOUT ||
    status === STATUS_TOO_MANY_REQUESTS ||
    status >= SERVER_ERROR_MIN
  );
}

function settle(result: Attempt): Response {
  if ("error" in result) {
    throw new AppError("UNAVAILABLE", "the upstream service did not answer", {
      cause: result.error,
    });
  }
  return result.response;
}

export function createHttpClient(options: HttpClientOptions): HttpClient {
  const fetchImpl = options.fetchImpl ?? fetch;
  const sleep = options.sleep ?? realSleep;
  const random = options.random ?? Math.random;
  const breaker = options.breaker ? createBreaker(options.breaker, options.clock) : NO_BREAKER;

  async function attempt(url: string, init: RequestInit): Promise<Attempt> {
    if (!breaker.allow()) throw new AppError("UNAVAILABLE", "the upstream circuit is open");
    const timeout = AbortSignal.timeout(options.timeoutMs);
    const signal = init.signal ? AbortSignal.any([init.signal, timeout]) : timeout;
    try {
      const response = await fetchImpl(url, { ...init, signal });
      if (response.status >= SERVER_ERROR_MIN) breaker.failure();
      else breaker.success();
      return { response };
    } catch (error) {
      if (init.signal?.aborted) throw error;
      breaker.failure();
      return { error };
    }
  }

  return {
    async request(url, { idempotent, userSupplied, ...rest } = {}) {
      if (userSupplied) await assertPublicUrl(url, options.resolve);
      const init = { ...rest, headers: withRequestId(rest.headers) };
      const retries = isIdempotent({ ...init, idempotent }) ? options.retries : 0;
      for (let tries = 0; ; tries += 1) {
        const result = await attempt(url, init);
        if (!isRetryable(result) || tries >= retries) return settle(result);
        if ("response" in result) await result.response.body?.cancel();
        await sleep(backoff(tries, random));
      }
    },
  };
}
