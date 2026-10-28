// managed by project-template: change it upstream
import { withTimeout } from "./timeout.js";

const SIGNALS = ["SIGTERM", "SIGINT"] as const;
const DEFAULT_GRACE_MS = 10_000;

export type ShutdownDeps = {
  app: { close(): Promise<unknown> };
  db: { destroy(): Promise<void> };
  logger: { info(msg: string): void; error(obj: object, msg: string): void };
  exit: (code: number) => void;
  graceMs?: number;
};

type SignalSource = { once(signal: (typeof SIGNALS)[number], listener: () => void): unknown };

async function shutDown(deps: ShutdownDeps): Promise<void> {
  const { app, db, logger, exit, graceMs = DEFAULT_GRACE_MS } = deps;
  logger.info("shutting down");
  let code = 0;
  try {
    await withTimeout(app.close(), graceMs);
  } catch (err) {
    logger.error({ err }, "in-flight requests did not finish in time");
    code = 1;
  }
  try {
    await db.destroy();
  } catch (err) {
    logger.error({ err }, "closing the database pool failed");
    code = 1;
  }
  exit(code);
}

/** On SIGTERM or SIGINT: stop accepting, let in-flight requests finish, close the pool, exit. */
export function installShutdown(source: SignalSource, deps: ShutdownDeps): void {
  let started = false;
  const onSignal = () => {
    if (started) return;
    started = true;
    void shutDown(deps);
  };
  for (const signal of SIGNALS) source.once(signal, onSignal);
}
