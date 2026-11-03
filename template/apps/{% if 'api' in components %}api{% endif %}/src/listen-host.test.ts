// managed by project-template: change it upstream
import { describe, expect, it } from "vitest";
import { listenHost } from "./listen-host.js";

describe("listenHost", () => {
  it("keeps a laptop or test run on the loopback", () => {
    expect(listenHost({ APP_ENV: "local", LISTEN_HOST: "" })).toBe("127.0.0.1");
    expect(listenHost({ APP_ENV: "test", LISTEN_HOST: "" })).toBe("127.0.0.1");
  });
  it("listens on every interface in staging and prod", () => {
    expect(listenHost({ APP_ENV: "staging", LISTEN_HOST: "" })).toBe("0.0.0.0");
    expect(listenHost({ APP_ENV: "prod", LISTEN_HOST: "" })).toBe("0.0.0.0");
  });
  it("lets LISTEN_HOST win, so a local container can listen on every interface", () => {
    expect(listenHost({ APP_ENV: "local", LISTEN_HOST: "0.0.0.0" })).toBe("0.0.0.0");
    expect(listenHost({ APP_ENV: "prod", LISTEN_HOST: "127.0.0.1" })).toBe("127.0.0.1");
  });
});
