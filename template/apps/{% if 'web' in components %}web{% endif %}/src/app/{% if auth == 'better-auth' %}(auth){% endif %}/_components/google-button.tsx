"use client";

import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { useAuthClient, useGoogleEnabled } from "@/platform/auth/auth-provider";
import type { useAuthAction } from "./use-auth-action";

type Action = ReturnType<typeof useAuthAction>;

/** Shown only when the web app's AUTH_GOOGLE_ENABLED is true; Google sends the user back to /account. */
export function GoogleButton({ pending, run }: Pick<Action, "pending" | "run">) {
  const t = useTranslations("auth");
  const client = useAuthClient();
  const enabled = useGoogleEnabled();
  if (!enabled) return null;
  const signIn = () => {
    const callbackURL = `${window.location.origin}/account`;
    return run(() => client.signIn.social({ provider: "google", callbackURL }));
  };
  return (
    <Button variant="outline" disabled={pending} onClick={() => void signIn()}>
      {t("signIn.google")}
    </Button>
  );
}
