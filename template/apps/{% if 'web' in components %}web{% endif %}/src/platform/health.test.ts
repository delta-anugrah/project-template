// managed by project-template: change it upstream
import { describe, expect, it } from "vitest";
import { healthResponse } from "./health";

describe("healthResponse", () => {
  it("web health answers the release", async () => {
    const response = healthResponse("1.2.3+abc123");
    expect(response.status).toBe(200);
    expect(response.headers.get("cache-control")).toBe("no-store");
    expect(await response.json()).toEqual({ status: "ok", release: "1.2.3+abc123" });
  });
});
