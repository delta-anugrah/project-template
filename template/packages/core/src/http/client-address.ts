// managed by project-template: change it upstream

/** The client address when `hops` trusted proxies each appended one entry to X-Forwarded-For: the hops-th from the right. */
export function clientAddress(forwardedFor: string | null, hops: number): string | undefined {
  if (hops < 1 || forwardedFor === null) return undefined;
  const address = forwardedFor.split(",").at(-hops)?.trim();
  return address ? address : undefined;
}
