// managed by project-template: change it upstream

// Shared by the browser and the route, so a report the browser builds always fits.
export const CLIENT_ERRORS_PATH = "/client-errors";
export const MAX_BODY_BYTES = 4_096;
export const MAX_MESSAGE_CHARS = 500;
export const MAX_DIGEST_CHARS = 64;
export const MAX_URL_CHARS = 2_048;

/** Sends the error an error page caught to the web app's own logging route; never throws, the page must not fail twice. */
export function reportError(error: Error & { digest?: string }): void {
  try {
    // The query string and the hash stay out: they can hold tokens.
    const { origin, pathname } = window.location;
    const report = {
      message: String(error.message).slice(0, MAX_MESSAGE_CHARS),
      digest: error.digest?.slice(0, MAX_DIGEST_CHARS),
      url: `${origin}${pathname}`.slice(0, MAX_URL_CHARS),
    };
    void fetch(CLIENT_ERRORS_PATH, {
      method: "POST",
      keepalive: true,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(report),
    }).catch(() => undefined);
  } catch {
    // A blocked request must never raise a second error.
  }
}
