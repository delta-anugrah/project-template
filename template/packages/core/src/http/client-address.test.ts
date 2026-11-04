// managed by project-template: change it upstream
import { describe, expect, it } from "vitest";
import { clientAddress } from "./client-address.js";

const CHAIN = "6.6.6.6, 10.0.0.1, 192.0.2.7";

describe("clientAddress", () => {
  it("picks the nth address from the right", () => {
    expect(clientAddress(CHAIN, 1)).toBe("192.0.2.7");
    expect(clientAddress(CHAIN, 2)).toBe("10.0.0.1");
    expect(clientAddress(CHAIN, 3)).toBe("6.6.6.6");
  });

  it("ignores the header at zero hops", () => {
    expect(clientAddress(CHAIN, 0)).toBeUndefined();
  });

  it("returns undefined when the chain is shorter than hops", () => {
    expect(clientAddress(CHAIN, 4)).toBeUndefined();
    expect(clientAddress("192.0.2.7", 2)).toBeUndefined();
  });

  it("returns undefined for a missing or blank header or entry", () => {
    expect(clientAddress(null, 1)).toBeUndefined();
    expect(clientAddress("", 1)).toBeUndefined();
    expect(clientAddress("192.0.2.7, ", 1)).toBeUndefined();
  });
});
