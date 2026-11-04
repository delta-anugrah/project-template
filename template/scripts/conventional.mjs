// managed by project-template: change it upstream

/** The one Conventional Commit pattern: check-pr, the version suggestion and the release notes all read it. */
export const CONVENTIONAL_TITLE =
  /^(?<type>build|chore|ci|docs|feat|fix|perf|refactor|revert|style|test)(?:\((?<scope>[a-z0-9-]+)\))?(?<bang>!)?: \S/;

const BREAKING_FOOTER = /^BREAKING[ -]CHANGE: \S/m;
const SECURITY_SUFFIX = "[SECURITY]";
const SECURITY_SCOPE = "security";

/** @typedef {{ type: string; scope: string | null; breaking: boolean; security: boolean }} ParsedCommit */

/** @param {string} subject @param {string} [body] @returns {ParsedCommit | null} null when the subject is not a Conventional Commit */
export function parseCommit(subject, body = "") {
  const groups = CONVENTIONAL_TITLE.exec(subject)?.groups;
  if (groups === undefined) return null;
  const scope = groups.scope ?? null;
  return {
    type: groups.type ?? "",
    scope,
    breaking: groups.bang !== undefined || BREAKING_FOOTER.test(body),
    security: subject.includes(SECURITY_SUFFIX) || scope === SECURITY_SCOPE,
  };
}
