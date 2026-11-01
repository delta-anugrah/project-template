import { Button } from "@/components/ui/button";

export default function HomePage() {
  return (
    <main className="mx-auto flex min-h-screen max-w-2xl flex-col items-center justify-center gap-6 p-6 text-center">
      <h1 className="text-3xl font-semibold">It works</h1>
      <p className="text-muted-foreground">Edit apps/web/src/app/page.tsx to start building.</p>
      <Button>Get started</Button>
    </main>
  );
}
