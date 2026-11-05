// managed by project-template: change it upstream
import { createAuthClient } from "better-auth/react";
import { organizationClient } from "better-auth/client/plugins";

/** The browser's Better Auth client; the api's URL arrives from the server at request time, so it is never baked into the build. */
export function createWebAuthClient(apiUrl: string) {
  return createAuthClient({
    baseURL: `${apiUrl}/auth`,
    plugins: [organizationClient()],
    // The api is another origin, so the session cookie travels only when asked for.
    fetchOptions: { credentials: "include" },
  });
}

export type WebAuthClient = ReturnType<typeof createWebAuthClient>;
