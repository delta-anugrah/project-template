// managed by project-template: change it upstream
import { describe, expect, it } from "vitest";
import { loadProcessConfig } from "../config/load.js";
import { newId } from "../ids.js";
import { createMailer } from "./mailer.js";

const MAILPIT_MESSAGES = "http://127.0.0.1:8025/api/v1/messages";

describe("mailer", () => {
  it("mailer reaches mailpit", async () => {
    const config = loadProcessConfig();
    const subject = `Verify your email ${newId()}`;
    await createMailer({ smtpUrl: config.SMTP_URL, from: config.MAIL_FROM }).send({
      to: "alice@example.test",
      subject,
      text: "Open the link.",
    });
    const inbox = await fetch(MAILPIT_MESSAGES);
    expect(await inbox.text()).toContain(subject);
  });
});
