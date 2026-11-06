// managed by project-template: change it upstream
const AI_ATTRIBUTION = [
  /^co-authored-by:.*(claude|anthropic)/i,
  /generated with \[?claude code/i,
  /noreply@anthropic\.com/i,
  /🤖 generated with/iu,
];
const GIT_MERGE_HEADER =
  /^Merge (?:branch|remote-tracking branch) '[^']+'(?: of \S+)?(?: into \S+)?$/;
const ERROR = 2;
const MAX_HEADER = 72;

/** @param {string} text @returns {string | undefined} the first line that carries AI attribution */
const findAttribution = (text) =>
  text.split("\n").find((line) => AI_ATTRIBUTION.some((p) => p.test(line)));

/** @param {{ raw?: string | null }} commit @returns {[boolean, string]} */
function noAiAttribution({ raw }) {
  const hit = findAttribution(raw ?? "");
  return [hit === undefined, `AI attribution is not allowed: ${hit}`];
}

/** Only git's own merge headers skip the rules, and never with AI attribution in the message. @param {string} message */
const isPlainGitMerge = (message) =>
  GIT_MERGE_HEADER.test(message.split("\n")[0] ?? "") && findAttribution(message) === undefined;

export default {
  extends: ["@commitlint/config-conventional"],
  // The default ignores also skip Revert, fixup!, squash! and Merge pull request headers, and skip every rule for them.
  defaultIgnores: false,
  ignores: [isPlainGitMerge],
  plugins: [{ rules: { "no-ai-attribution": noAiAttribution } }],
  rules: {
    "no-ai-attribution": [ERROR, "always"],
    "header-max-length": [ERROR, "always", MAX_HEADER],
  },
};
