// managed by project-template: change it upstream
import nodemailer, { type Transporter } from "nodemailer";
import { AppError } from "../errors/app-error.js";

export type MailMessage = { to: string; subject: string; text: string };

export interface Mailer {
  send(message: MailMessage): Promise<void>;
}

export type MailerOptions = {
  smtpUrl: string;
  from: string;
  /** Applies to the connection, the greeting and each socket read; defaults to 10 s (PROD-3). */
  timeoutMs?: number;
  /** Replaces the SMTP transport; unit tests inject a fake. */
  transport?: Transporter;
};

const DEFAULT_TIMEOUT_MS = 10_000;
const ERROR_CODE = /^[A-Z][A-Z0-9_]*$/;

/** Nodemailer messages quote the recipient and the server's reply, so only its error code is kept. */
function failureReason(error: unknown): string {
  const code =
    typeof error === "object" && error !== null ? (error as { code?: unknown }).code : undefined;
  return typeof code === "string" && ERROR_CODE.test(code) ? code : "UNKNOWN";
}

export function createMailer(options: MailerOptions): Mailer {
  const { smtpUrl, from, timeoutMs = DEFAULT_TIMEOUT_MS } = options;
  const transport =
    options.transport ??
    nodemailer.createTransport({
      url: smtpUrl,
      connectionTimeout: timeoutMs,
      greetingTimeout: timeoutMs,
      socketTimeout: timeoutMs,
    });
  return {
    async send({ to, subject, text }) {
      try {
        await transport.sendMail({ from, to, subject, text });
      } catch (error) {
        throw new AppError("MAIL_FAILED", "the email could not be sent", {
          cause: new Error(`smtp send failed: ${failureReason(error)}`),
        });
      }
    },
  };
}
