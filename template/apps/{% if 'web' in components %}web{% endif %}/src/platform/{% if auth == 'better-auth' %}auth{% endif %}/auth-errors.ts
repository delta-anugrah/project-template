// managed by project-template: change it upstream
const TOO_MANY_REQUESTS = 429;

/** The keys under `auth.errors` in the message files; each one must exist in every locale. */
export const AUTH_ERROR_KEYS = [
  "INVALID_EMAIL_OR_PASSWORD",
  "EMAIL_NOT_VERIFIED",
  "PASSWORD_TOO_SHORT",
  "PASSWORD_TOO_LONG",
  "INVALID_EMAIL",
  "INVALID_TOKEN",
  "TOKEN_EXPIRED",
  "RATE_LIMITED",
  "generic",
] as const;

export type AuthErrorKey = (typeof AUTH_ERROR_KEYS)[number];

/** What a Better Auth client call reports on failure; only the code and the status are read, never its English message. */
export type AuthError = { code?: string | undefined; status?: number | undefined };

function isKnown(code: string | undefined): code is AuthErrorKey {
  return AUTH_ERROR_KEYS.some((key) => key === code);
}

/** The message key for a Better Auth error: its code, a rate-limit status, or the generic key for anything else. */
export function authErrorKey(error: AuthError): AuthErrorKey {
  if (isKnown(error.code) && error.code !== "generic") return error.code;
  return error.status === TOO_MANY_REQUESTS ? "RATE_LIMITED" : "generic";
}
