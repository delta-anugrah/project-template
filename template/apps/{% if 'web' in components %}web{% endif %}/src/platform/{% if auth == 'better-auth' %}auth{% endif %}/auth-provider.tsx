// managed by project-template: change it upstream
"use client";

import { createContext, useContext, useMemo, type ReactNode } from "react";
import { createWebAuthClient, type WebAuthClient } from "./auth-client";

type AuthContextValue = { client: WebAuthClient; googleEnabled: boolean };

const AuthContext = createContext<AuthContextValue | null>(null);

/** Reading the session when the pages load makes the api send back its refreshed cookie, which the resolver cannot do. */
function SessionRefresh({ client }: { client: WebAuthClient }): null {
  client.useSession();
  return null;
}

export function AuthProvider({
  apiUrl,
  googleEnabled,
  children,
}: {
  apiUrl: string;
  googleEnabled: boolean;
  children: ReactNode;
}) {
  const value = useMemo(
    () => ({ client: createWebAuthClient(apiUrl), googleEnabled }),
    [apiUrl, googleEnabled],
  );
  return (
    <AuthContext value={value}>
      <SessionRefresh client={value.client} />
      {children}
    </AuthContext>
  );
}

function useAuthContext(): AuthContextValue {
  const value = useContext(AuthContext);
  if (value === null) throw new Error("useAuthClient needs an AuthProvider above it");
  return value;
}

export function useAuthClient(): WebAuthClient {
  return useAuthContext().client;
}

export function useGoogleEnabled(): boolean {
  return useAuthContext().googleEnabled;
}
