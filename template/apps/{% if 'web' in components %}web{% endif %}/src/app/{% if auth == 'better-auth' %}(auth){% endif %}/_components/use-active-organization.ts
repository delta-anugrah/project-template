"use client";

import { useEffect, useState } from "react";
import type { WebAuthClient } from "@/platform/auth/auth-client";

/** The name of the signed-in user's active organization; with none active it switches to the user's first one. */
export function useActiveOrganizationName(
  client: WebAuthClient,
  userId: string | undefined,
  activeOrganizationId: string | null | undefined,
): string | null {
  const [name, setName] = useState<string | null>(null);

  useEffect(() => {
    if (userId === undefined) return;
    let current = true;
    void (async () => {
      const { data } = await client.organization.list();
      const active = data?.find((organization) => organization.id === activeOrganizationId);
      // Better Auth clears the active organization after a refused switch, so pick the first one again.
      const chosen = active ?? data?.[0];
      if (chosen === undefined || !current) return;
      if (active === undefined) await client.organization.setActive({ organizationId: chosen.id });
      if (current) setName(chosen.name);
    })();
    return () => {
      current = false;
    };
  }, [client, userId, activeOrganizationId]);

  return userId === undefined ? null : name;
}
