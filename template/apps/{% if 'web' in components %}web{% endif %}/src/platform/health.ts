// managed by project-template: change it upstream
import "server-only";

/** The liveness answer for GET /health, the same shape as the api's; probes must never get a cached copy. */
export function healthResponse(release: string): Response {
  return Response.json({ status: "ok", release }, { headers: { "cache-control": "no-store" } });
}
