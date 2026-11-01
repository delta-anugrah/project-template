// managed by project-template: change it upstream
import "server-only";

const EMAIL = /[^\s@<>()]+@[^\s@<>()]+\.[^\s@<>()]+/g;
const LONG_DIGIT_RUN = /\d{8,}/g;
const LINE_BREAK = /\r\n|\r|\n/g;
// Control characters other than the line feed; the pattern exists to match them.
// eslint-disable-next-line no-control-regex -- matching control characters is the point
const CONTROL = /[\u0000-\u0009\u000b-\u001f\u007f]/g;

/** Strips emails and long digit runs (phone, card and account numbers) and cuts the text to `max` characters. */
export function scrubText(text: string, max = Number.POSITIVE_INFINITY): string {
  return text
    .replace(LINE_BREAK, "\n")
    .replace(CONTROL, "")
    .replace(EMAIL, "[email]")
    .replace(LONG_DIGIT_RUN, "[number]")
    .slice(0, max);
}

/** Makes a value safe for a single-line field: line breaks become the two characters \n, so a report cannot forge a log line. */
export function oneLine(text: string): string {
  return text.replace(LINE_BREAK, "\\n").replace(CONTROL, "");
}
