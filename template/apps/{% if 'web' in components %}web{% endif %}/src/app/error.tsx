"use client";

import { ErrorNotice } from "@/components/error-notice";
import { errorDigest } from "@/lib/error-digest";

export default function ErrorPage({ error, retry }: { error: unknown; retry: () => void }) {
  return <ErrorNotice digest={errorDigest(error)} onRetry={retry} />;
}
