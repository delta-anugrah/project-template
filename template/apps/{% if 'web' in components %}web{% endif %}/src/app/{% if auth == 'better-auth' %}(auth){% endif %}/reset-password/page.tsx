"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { use, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { useAuthClient } from "@/platform/auth/auth-provider";
import { AuthShell } from "../_components/auth-shell";
import { PasswordField } from "../_components/field";
import { FormError } from "../_components/form-error";
import { useAuthAction } from "../_components/use-auth-action";

type SearchParams = Promise<{ token?: string; error?: string }>;

/** The text and the link of a dead end: `kind` picks which of the two messages the page shows. */
function Notice({ kind }: { kind: "invalid" | "done" }) {
  const t = useTranslations("auth");
  const invalid = kind === "invalid";
  return (
    <AuthShell title={t("reset.title")}>
      <p role={invalid ? "alert" : "status"}>{t(invalid ? "reset.invalid" : "reset.done")}</p>
      <Link href={invalid ? "/forgot-password" : "/sign-in"} className="text-sm underline">
        {t(invalid ? "reset.requestNew" : "reset.signInLink")}
      </Link>
    </AuthShell>
  );
}

export default function ResetPasswordPage({ searchParams }: { searchParams: SearchParams }) {
  const t = useTranslations("auth");
  const client = useAuthClient();
  const { token, error } = use(searchParams);
  const [password, setPassword] = useState("");
  const [done, setDone] = useState(false);
  const { failure, pending, run } = useAuthAction();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const newPassword = password;
    if (token !== undefined && (await run(() => client.resetPassword({ newPassword, token }))))
      setDone(true);
  }

  // The api sends an invalid or expired link here with ?error=, and a visit with no token has nothing to reset.
  if (token === undefined || error !== undefined) return <Notice kind="invalid" />;
  if (done) return <Notice kind="done" />;

  return (
    <AuthShell title={t("reset.title")}>
      <form onSubmit={(event) => void submit(event)} className="flex flex-col gap-4">
        <PasswordField
          isNew
          label={t("reset.newPassword")}
          value={password}
          onValue={setPassword}
        />
        <FormError message={failure} />
        <Button type="submit" disabled={pending}>
          {t("reset.submit")}
        </Button>
      </form>
    </AuthShell>
  );
}
