"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { authErrorKey, type AuthError } from "@/platform/auth/auth-errors";

type Outcome = { error: AuthError | null };

/** Runs one Better Auth call; a failure shows translated text, never Better Auth's own, and `run` says whether it worked. */
export function useAuthAction() {
  const t = useTranslations("auth");
  const [failure, setFailure] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  async function run(action: () => Promise<Outcome>): Promise<boolean> {
    setPending(true);
    setFailure(null);
    try {
      const { error } = await action();
      if (error !== null) setFailure(t(`errors.${authErrorKey(error)}`));
      return error === null;
    } catch {
      setFailure(t("errors.generic"));
      return false;
    } finally {
      setPending(false);
    }
  }

  return { failure, pending, run };
}
