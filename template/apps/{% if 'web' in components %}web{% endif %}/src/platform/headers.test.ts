// managed by project-template: change it upstream
import { describe, expect, it } from "vitest";
import { securityHeaders } from "./headers";

const NONCE = "bm9uY2UtdmFsdWU=";

function directives(csp: string | undefined): Map<string, string> {
  const entries = (csp ?? "").split(";").map((part) => part.trim().split(/\s+/));
  return new Map(entries.map(([name = "", ...values]) => [name, values.join(" ")]));
}

describe("securityHeaders", () => {
  it("csp holds the nonce and no unsafe-inline", () => {
    const csp = securityHeaders(NONCE)["Content-Security-Policy"];
    const policy = directives(csp);
    expect(policy.get("script-src")).toBe(`'self' 'nonce-${NONCE}' 'strict-dynamic'`);
    expect(policy.get("style-src")).toBe(`'self' 'nonce-${NONCE}'`);
    expect(policy.get("object-src")).toBe("'none'");
    expect(policy.get("frame-ancestors")).toBe("'none'");
    expect(csp).not.toContain("unsafe-inline");
    expect(csp).not.toContain("unsafe-eval");
  });

  it("sets the standard security headers", () => {
    expect(securityHeaders(NONCE)).toMatchObject({
      "Strict-Transport-Security": "max-age=63072000; includeSubDomains",
      "X-Content-Type-Options": "nosniff",
      "X-Frame-Options": "DENY",
      "Referrer-Policy": "strict-origin-when-cross-origin",
      "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
      "Cross-Origin-Opener-Policy": "same-origin",
    });
  });

  it("allows eval and inline styles only in development", () => {
    const policy = directives(
      securityHeaders(NONCE, { development: true })["Content-Security-Policy"],
    );
    expect(policy.get("script-src")).toBe(`'self' 'nonce-${NONCE}' 'strict-dynamic' 'unsafe-eval'`);
    expect(policy.get("style-src")).toBe("'self' 'unsafe-inline'");
  });

  it("uses a fresh nonce per call", () => {
    const first = securityHeaders("a")["Content-Security-Policy"];
    expect(securityHeaders("b")["Content-Security-Policy"]).not.toBe(first);
  });
});
