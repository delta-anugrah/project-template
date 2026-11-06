"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { useAuthClient } from "@/platform/auth/auth-provider";
import { AuthShell } from "../_components/auth-shell";
import { EmailField, Field, PasswordField } from "../_components/field";
import { FormError } from "../_components/form-error";
import { useAuthAction } from "../_components/use-auth-action";

export default function SignUpPage() {
  const t = useTranslations("auth");
  const client = useAuthClient();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const { failure, pending, run } = useAuthAction();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    // Sign-up signs the user in; a full page load starts from the session the new cookie holds.
    if (await run(() => client.signUp.email({ name, email, password })))
      window.location.assign("/account");
  }

  return (
    <AuthShell title={t("signUp.title")}>
      <form onSubmit={(event) => void submit(event)} className="flex flex-col gap-4">
        <Field
          id="name"
          label={t("name")}
          autoComplete="name"
          required
          value={name}
          onValue={setName}
        />
        <EmailField value={email} onValue={setEmail} />
        <PasswordField isNew value={password} onValue={setPassword} />
        <FormError message={failure} />
        <Button type="submit" disabled={pending}>
          {t("signUp.submit")}
        </Button>
      </form>
      <p className="text-sm">
        {t("signUp.haveAccount")}{" "}
        <Link href="/sign-in" className="underline">
          {t("signUp.signInLink")}
        </Link>
      </p>
    </AuthShell>
  );
}
