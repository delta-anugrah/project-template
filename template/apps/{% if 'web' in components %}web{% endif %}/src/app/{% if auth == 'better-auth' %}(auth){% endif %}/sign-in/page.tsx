"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { useAuthClient } from "@/platform/auth/auth-provider";
import { AuthShell } from "../_components/auth-shell";
import { EmailField, PasswordField } from "../_components/field";
import { FormError } from "../_components/form-error";
import { GoogleButton } from "../_components/google-button";
import { useAuthAction } from "../_components/use-auth-action";

export default function SignInPage() {
  const t = useTranslations("auth");
  const client = useAuthClient();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const { failure, pending, run } = useAuthAction();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    // A full page load, so every page starts from the session the new cookie holds.
    if (await run(() => client.signIn.email({ email, password })))
      window.location.assign("/account");
  }

  return (
    <AuthShell title={t("signIn.title")}>
      <form onSubmit={(event) => void submit(event)} className="flex flex-col gap-4">
        <EmailField value={email} onValue={setEmail} />
        <PasswordField value={password} onValue={setPassword} />
        <FormError message={failure} />
        <Button type="submit" disabled={pending}>
          {t("signIn.submit")}
        </Button>
        <GoogleButton pending={pending} run={run} />
      </form>
      <p className="flex flex-col gap-1 text-sm">
        <Link href="/forgot-password" className="underline">
          {t("signIn.forgotLink")}
        </Link>
        <span>
          {t("signIn.noAccount")}{" "}
          <Link href="/sign-up" className="underline">
            {t("signIn.signUpLink")}
          </Link>
        </span>
      </p>
    </AuthShell>
  );
}
