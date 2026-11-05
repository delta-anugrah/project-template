import type { ReactNode } from "react";
import { publicApiUrl } from "@/lib/public-env";
import { AuthProvider } from "@/platform/auth/auth-provider";

/** The api's URL is read per request here, then handed to the browser as a prop. */
export default function AuthLayout({ children }: { children: ReactNode }) {
  return <AuthProvider apiUrl={publicApiUrl()}>{children}</AuthProvider>;
}
