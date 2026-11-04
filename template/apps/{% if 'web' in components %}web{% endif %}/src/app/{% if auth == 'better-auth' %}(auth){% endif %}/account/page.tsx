"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { useAuthClient } from "@/platform/auth/auth-provider";
import { AuthShell } from "../_components/auth-shell";
import { FormError } from "../_components/form-error";
import { useAuthAction } from "../_components/use-auth-action";
import { useActiveOrganizationName } from "../_components/use-active-organization";

export default function AccountPage() {
  const t = useTranslations("auth");
  const client = useAuthClient();
  const session = client.useSession();
  const { failure, pending, run } = useAuthAction();

  async function signOut() {
    if (await run(() => client.signOut())) window.location.assign("/sign-in");
  }

  const user = session.data?.user;
  const organization = useActiveOrganizationName(
    client,
    user?.id,
    session.data?.session.activeOrganizationId,
  );
  if (session.isPending) {
    return (
      <AuthShell title={t("account.title")}>
        <p role="status">{t("account.loading")}</p>
      </AuthShell>
    );
  }
  if (user === undefined) {
    return (
      <AuthShell title={t("account.title")}>
        <p>{t("account.signedOut")}</p>
        <Link href="/sign-in" className="text-sm underline">
          {t("account.signInLink")}
        </Link>
      </AuthShell>
    );
  }
  return (
    <AuthShell title={t("account.title")}>
      <p>{t("account.signedInAs", { email: user.email })}</p>
      {organization === null ? null : <p>{t("account.organization", { name: organization })}</p>}
      <FormError message={failure} />
      <Button variant="outline" disabled={pending} onClick={() => void signOut()}>
        {t("account.signOut")}
      </Button>
    </AuthShell>
  );
}
