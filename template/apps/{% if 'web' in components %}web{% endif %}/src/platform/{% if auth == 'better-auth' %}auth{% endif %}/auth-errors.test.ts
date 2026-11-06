// managed by project-template: change it upstream
import { describe, expect, it } from "vitest";
import { MESSAGES } from "../../i18n/messages";
import { AUTH_ERROR_KEYS, authErrorKey } from "./auth-errors";

describe("authErrorKey", () => {
  it("a known Better Auth code keeps its own message", () => {
    expect(authErrorKey({ code: "INVALID_EMAIL_OR_PASSWORD", status: 401 })).toBe(
      "INVALID_EMAIL_OR_PASSWORD",
    );
    expect(authErrorKey({ code: "USER_ALREADY_EXISTS_USE_ANOTHER_EMAIL", status: 422 })).toBe(
      "USER_ALREADY_EXISTS_USE_ANOTHER_EMAIL",
    );
  });

  it("a rate-limited answer has no code and maps by status", () => {
    expect(authErrorKey({ status: 429 })).toBe("RATE_LIMITED");
  });

  it("an unknown code, or none, is the generic message", () => {
    expect(authErrorKey({ code: "SOMETHING_NEW", status: 400 })).toBe("generic");
    expect(authErrorKey({})).toBe("generic");
    expect(authErrorKey({ code: "generic" })).toBe("generic");
  });

  it("every key it can return has a message in every locale", () => {
    for (const [locale, messages] of Object.entries(MESSAGES)) {
      for (const key of AUTH_ERROR_KEYS) {
        expect(messages.auth.errors[key], `${locale}: ${key}`).toBeTruthy();
      }
    }
  });
});
