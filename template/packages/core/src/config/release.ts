// managed by project-template: change it upstream
const SHORT_SHA_LENGTH = 7;

/** The release every process reports, `<version>+<short sha>`; scripts/smoke-image.mjs imports it too, so it has no imports. */
export function releaseOf({
  APP_VERSION,
  GIT_SHA,
}: {
  APP_VERSION: string;
  GIT_SHA: string;
}): string {
  return `${APP_VERSION}+${GIT_SHA.slice(0, SHORT_SHA_LENGTH)}`;
}
