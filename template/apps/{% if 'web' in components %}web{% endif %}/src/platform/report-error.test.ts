// managed by project-template: change it upstream
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MAX_BODY_BYTES, reportError } from "./report-error";

const fetchMock = vi.fn<typeof fetch>();

function sentBody(): Record<string, unknown> {
  const body = fetchMock.mock.calls[0]?.[1]?.body;
  if (typeof body !== "string") throw new Error("no JSON body was sent");
  return JSON.parse(body) as Record<string, unknown>;
}

beforeEach(() => {
  fetchMock.mockReset();
  fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
  vi.stubGlobal("fetch", fetchMock);
  vi.stubGlobal("window", {
    location: {
      origin: "http://web.test",
      pathname: "/orders",
      search: "?token=s3cret",
      hash: "#x",
    },
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("reportError", () => {
  it("posts the message, the digest and the page to /client-errors with keepalive", () => {
    reportError(Object.assign(new Error("boom"), { digest: "1234" }));
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0] ?? [];
    expect(url).toBe("/client-errors");
    expect(init).toMatchObject({ method: "POST", keepalive: true });
    expect(sentBody()).toEqual({ message: "boom", digest: "1234", url: "http://web.test/orders" });
  });

  it("leaves the query string and the hash out of the page it reports", () => {
    reportError(new Error("boom"));
    expect(JSON.stringify(sentBody())).not.toContain("s3cret");
  });

  it("cuts the fields to the sizes the route accepts", () => {
    reportError(Object.assign(new Error("m".repeat(900)), { digest: "d".repeat(200) }));
    const body = sentBody();
    expect(String(body.message)).toHaveLength(500);
    expect(String(body.digest)).toHaveLength(64);
    expect(JSON.stringify(body).length).toBeLessThan(MAX_BODY_BYTES);
  });

  it("never throws when fetch throws", () => {
    fetchMock.mockImplementation(() => {
      throw new TypeError("blocked");
    });
    expect(() => reportError(new Error("boom"))).not.toThrow();
  });

  it("never rejects when the request fails", async () => {
    const unhandled = vi.fn();
    process.on("unhandledRejection", unhandled);
    fetchMock.mockRejectedValue(new TypeError("offline"));
    reportError(new Error("boom"));
    await new Promise((resolve) => setTimeout(resolve, 0));
    process.off("unhandledRejection", unhandled);
    expect(unhandled).not.toHaveBeenCalled();
  });

  it("never throws without a window", () => {
    vi.stubGlobal("window", undefined);
    expect(() => reportError(new Error("boom"))).not.toThrow();
  });
});
