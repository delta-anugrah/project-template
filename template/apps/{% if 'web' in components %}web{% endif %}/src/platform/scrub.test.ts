// managed by project-template: change it upstream
import { describe, expect, it } from "vitest";
import { oneLine, scrubText } from "./scrub";

describe("scrubText", () => {
  it("scrubs emails and long digit runs", () => {
    const text = "ana.b+tag@mail.example.test paid 4111111111111111, call 081234567890 at :12:345";
    expect(scrubText(text)).toBe("[email] paid [number], call [number] at :12:345");
  });

  it("keeps short numbers such as line and column positions", () => {
    expect(scrubText("at fn (app.js:1:2345678)")).toBe("at fn (app.js:1:2345678)");
  });

  it("cuts text to the limit", () => {
    expect(scrubText("abcdef", 3)).toBe("abc");
  });
});

describe("oneLine", () => {
  it("escapes newlines and drops other control characters", () => {
    expect(oneLine("a\nb\r\nc\rd\u0000e\u001bf")).toBe("a\\nb\\nc\\ndef");
  });
});
