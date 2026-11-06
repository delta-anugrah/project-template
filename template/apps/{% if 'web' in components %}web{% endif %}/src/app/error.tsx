"use client";

import { useEffect } from "react";
import { ErrorNotice } from "@/components/error-notice";
import { errorDigest } from "@/platform/error-digest";
import { reportError } from "@/platform/report-error";

export default function ErrorPage({
  error,
  retry,
}: {
  error: Error & { digest?: string };
  retry: () => void;
}) {
  useEffect(() => {
    reportError(error);
  }, [error]);
  return <ErrorNotice digest={errorDigest(error)} onRetry={retry} />;
}
