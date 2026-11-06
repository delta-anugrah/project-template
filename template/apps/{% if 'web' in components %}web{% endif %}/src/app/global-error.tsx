"use client";

import { NextIntlClientProvider } from "next-intl";
import { useEffect } from "react";
import "./globals.css";
import { ErrorNotice } from "@/components/error-notice";
import { DEFAULT_LOCALE } from "@/i18n/default-locale";
import { MESSAGES } from "@/i18n/messages";
import { errorDigest } from "@/platform/error-digest";
import { reportError } from "@/platform/report-error";

export default function GlobalError({
  error,
  retry,
}: {
  error: Error & { digest?: string };
  retry: () => void;
}) {
  useEffect(() => {
    reportError(error);
  }, [error]);
  // This page replaces the root layout, so it brings its own provider and the default locale's messages.
  return (
    <html lang={DEFAULT_LOCALE}>
      <body>
        <NextIntlClientProvider locale={DEFAULT_LOCALE} messages={MESSAGES[DEFAULT_LOCALE]}>
          <ErrorNotice digest={errorDigest(error)} onRetry={retry} />
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
