// managed by project-template: change it upstream
const AI_ATTRIBUTION = [
  /^co-authored-by:.*(claude|anthropic)/i,
  /generated with \[?claude code/i,
  /noreply@anthropic\.com/i,
  /🤖 generated with/iu,
];
const ERROR = 2;
const MAX_HEADER = 72;

/** @param {{ raw?: string | null }} commit @returns {[boolean, string]} */
function noAiAttribution({ raw }) {
  const hit = (raw ?? "").split("\n").find((line) => AI_ATTRIBUTION.some((p) => p.test(line)));
  return [hit === undefined, `AI attribution is not allowed: ${hit}`];
}

export default {
  extends: ["@commitlint/config-conventional"],
  // Without this, Merge, Revert, fixup! and squash! headers skip every rule, the attribution rule too.
  defaultIgnores: false,
  plugins: [{ rules: { "no-ai-attribution": noAiAttribution } }],
  rules: {
    "no-ai-attribution": [ERROR, "always"],
    "header-max-length": [ERROR, "always", MAX_HEADER],
  },
};
