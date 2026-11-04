// managed by project-template: change it upstream
import { parseCommit } from "./conventional.mjs";

const VERSION = /^v?(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$/;
const FIRST_RELEASE = "0.1.0";

/** @typedef {[number, number, number]} Triple */

/** @param {string} input a version typed by a person or read from a tag @returns {string | null} x.y.z without the v, or null when it is not a plain release version */
export function normalizeVersion(input) {
  const match = VERSION.exec(input.trim());
  return match === null ? null : match.slice(1).join(".");
}

/** @param {string} input @returns {Triple} */
function toTriple(input) {
  const normal = normalizeVersion(input);
  if (normal === null) throw new Error(`not a version: ${input}`);
  const [major = 0, minor = 0, patch = 0] = normal.split(".").map(Number);
  return [major, minor, patch];
}

/** @param {string} a @param {string} b @returns {number} negative when a is lower, 0 when equal, positive when higher */
export function compareVersions(a, b) {
  const right = toTriple(b);
  const [first = 0] = toTriple(a)
    .map((part, index) => part - (right[index] ?? 0))
    .filter((diff) => diff !== 0);
  return first;
}

/** @param {{ subject: string; body: string }[]} commits @returns {"major" | "minor" | "patch"} */
function bumpOf(commits) {
  const parsed = commits.map(({ subject, body }) => parseCommit(subject, body));
  if (parsed.some((commit) => commit?.breaking === true)) return "major";
  return parsed.some((commit) => commit?.type === "feat") ? "minor" : "patch";
}

/** @param {string | null} previous the latest release, with or without the v @param {{ subject: string; body: string }[]} commits the commits since it @returns {string} the suggested x.y.z: breaking bumps major (minor while major is 0), feat bumps minor, anything else patch */
export function nextVersion(previous, commits) {
  if (previous === null) return FIRST_RELEASE;
  const [major, minor, patch] = toTriple(previous);
  const bump = bumpOf(commits);
  if (bump === "major" && major > 0) return `${major + 1}.0.0`;
  if (bump !== "patch") return `${major}.${minor + 1}.0`;
  return `${major}.${minor}.${patch + 1}`;
}
