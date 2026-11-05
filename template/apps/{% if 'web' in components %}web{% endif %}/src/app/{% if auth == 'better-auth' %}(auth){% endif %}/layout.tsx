import type { ReactNode } from "react";
import { authGoogleEnabled, publicApiUrl } from "@/lib/public-env";
import { AuthProvider } from "@/platform/auth/auth-provider";

/** The api's URL and the Google switch are read per request here, then handed to the browser as props. */
export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <AuthProvider apiUrl={publicApiUrl()} googleEnabled={authGoogleEnabled()}>
      {children}
    </AuthProvider>
  );
}
