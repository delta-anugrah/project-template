// managed by project-template: change it upstream
const LOOPBACK = "127.0.0.1";
const ALL_INTERFACES = "0.0.0.0";
const LOOPBACK_ENVS: readonly string[] = ["local", "test"];

/** LISTEN_HOST when set; otherwise a laptop or test run stays off the LAN and a server listens on every interface. */
export function listenHost(config: { APP_ENV: string; LISTEN_HOST: string }): string {
  if (config.LISTEN_HOST !== "") return config.LISTEN_HOST;
  return LOOPBACK_ENVS.includes(config.APP_ENV) ? LOOPBACK : ALL_INTERFACES;
}
