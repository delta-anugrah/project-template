// managed by project-template: change it upstream
import { describe, expect, it } from "vitest";
import { loadProcessConfig } from "../config/load.js";
import { newId } from "../ids.js";
import { createMailer } from "./mailer.js";

// eslint-disable-next-line no-restricted-properties -- MAIL_UI_PORT is a compose.yml variable, not an app setting
const MAILPIT_UI_PORT = process.env["MAIL_UI_PORT"] ?? "8025";
const MAILPIT_MESSAGES = `http://127.0.0.1:${MAILPIT_UI_PORT}/api/v1/messages`;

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
