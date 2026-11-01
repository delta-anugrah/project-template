"use client";

import { Button } from "@/components/ui/button";

export interface ErrorNoticeProps {
  digest: string | undefined;
  onRetry: () => void;
}

/** The generic error text every error page shows; never the error message itself (spec 6.1). */
export function ErrorNotice({ digest, onRetry }: ErrorNoticeProps) {
  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col items-center justify-center gap-4 p-6 text-center">
      <h1 className="text-2xl font-semibold">Something went wrong</h1>
      <p className="text-muted-foreground">
        Please try again. If it keeps happening, contact support.
      </p>
      {digest ? (
        <p className="text-sm text-muted-foreground">
          Reference: <code>{digest}</code>
        </p>
      ) : null}
      <Button onClick={onRetry}>Try again</Button>
    </main>
  );
}
