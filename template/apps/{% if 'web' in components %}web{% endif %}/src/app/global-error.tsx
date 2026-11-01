"use client";

import "./globals.css";
import { ErrorNotice } from "@/components/error-notice";
import { errorDigest } from "@/lib/error-digest";

export default function GlobalError({ error, retry }: { error: unknown; retry: () => void }) {
  return (
    <html lang="en">
      <body>
        <ErrorNotice digest={errorDigest(error)} onRetry={retry} />
      </body>
    </html>
  );
}
