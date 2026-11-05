// managed by project-template: change it upstream
import nodemailer, { type Transporter } from "nodemailer";
import { afterEach, describe, expect, it, vi } from "vitest";
import { isAppError } from "../errors/app-error.js";
import { serializeError } from "../logger/err-serializer.js";
import { createMailer } from "./mailer.js";

const SMTP_URL = "smtp://user:smtp-pass-canary@127.0.0.1:1025";
const FROM = "no-reply@demo.local";
const MESSAGE = { to: "alice@example.test", subject: "Verify your email", text: "Open the link." };
const TIMEOUT_MS = 10_000;

function fakeTransport(sendMail: () => Promise<unknown>) {
  const spy = vi.fn(sendMail);
  return { spy, transport: { sendMail: spy } as unknown as Transporter };
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("createMailer", () => {
  it("mailer sends from MAIL_FROM with the timeouts set", async () => {
    const fake = fakeTransport(() => Promise.resolve({}));
    const create = vi.spyOn(nodemailer, "createTransport").mockReturnValue(fake.transport as never);
    await createMailer({ smtpUrl: SMTP_URL, from: FROM }).send(MESSAGE);
    expect(create).toHaveBeenCalledWith(
      expect.objectContaining({
        url: SMTP_URL,
        connectionTimeout: TIMEOUT_MS,
        greetingTimeout: TIMEOUT_MS,
        socketTimeout: TIMEOUT_MS,
      }),
    );
    expect(fake.spy).toHaveBeenCalledWith({ from: FROM, ...MESSAGE });
  });

  it("takes the timeout from the options", () => {
    const create = vi.spyOn(nodemailer, "createTransport");
    createMailer({ smtpUrl: SMTP_URL, from: FROM, timeoutMs: 250 });
    expect(create).toHaveBeenCalledWith(
      expect.objectContaining({ connectionTimeout: 250, greetingTimeout: 250, socketTimeout: 250 }),
    );
  });

  it("mailer rejects with an AppError MAIL_FAILED and no address in the message", async () => {
    const refused = Object.assign(new Error(`550 <${MESSAGE.to}> rejected by ${SMTP_URL}`), {
      code: "EENVELOPE",
    });
    const { transport } = fakeTransport(() => Promise.reject(refused));
    const failure = await createMailer({ smtpUrl: SMTP_URL, from: FROM, transport })
      .send(MESSAGE)
      .catch((error: unknown) => error);
    expect(isAppError(failure)).toBe(true);
    expect(failure).toMatchObject({ code: "MAIL_FAILED" });
    const logged = JSON.stringify(serializeError(failure, "/repo"));
    expect(logged).toContain("EENVELOPE");
    for (const secret of [MESSAGE.to, "smtp-pass-canary", "rejected"]) {
      expect(logged).not.toContain(secret);
    }
  });

  it("an error without a usable code is reported as UNKNOWN", async () => {
    const { transport } = fakeTransport(() => Promise.reject(new Error(MESSAGE.to)));
    const failure = await createMailer({ smtpUrl: SMTP_URL, from: FROM, transport })
      .send(MESSAGE)
      .catch((error: unknown) => error);
    expect(JSON.stringify(serializeError(failure, "/repo"))).toContain("UNKNOWN");
    expect(JSON.stringify(serializeError(failure, "/repo"))).not.toContain(MESSAGE.to);
  });
});
