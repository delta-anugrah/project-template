"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { useAuthClient } from "@/platform/auth/auth-provider";
import { AuthShell } from "../_components/auth-shell";
import { EmailField } from "../_components/field";
import { FormError } from "../_components/form-error";
import { useAuthAction } from "../_components/use-auth-action";

export default function ForgotPasswordPage() {
  const t = useTranslations("auth");
  const client = useAuthClient();
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const { failure, pending, run } = useAuthAction();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const redirectTo = `${window.location.origin}/reset-password`;
    if (await run(() => client.requestPasswordReset({ email, redirectTo }))) setSent(true);
  }

  return (
    <AuthShell title={t("forgot.title")}>
      {sent ? (
        // The same text whether or not the address has an account.
        <p role="status">{t("forgot.sent")}</p>
      ) : (
        <form onSubmit={(event) => void submit(event)} className="flex flex-col gap-4">
          <EmailField value={email} onValue={setEmail} />
          <FormError message={failure} />
          <Button type="submit" disabled={pending}>
            {t("forgot.submit")}
          </Button>
        </form>
      )}
      <p className="text-sm">
        <Link href="/sign-in" className="underline">
          {t("forgot.signInLink")}
        </Link>
      </p>
    </AuthShell>
  );
}
