// managed by project-template: change it upstream
import "server-only";

// Bounded repeats and a final alphabetic label keep this linear, and keep `fn@url`, `fn@path:1:2` and `pkg@1.2.3` frames intact.
export const EMAIL_PATTERN =
  /[\w.+-]{1,64}@[A-Za-z0-9-]{1,63}(?:\.[A-Za-z0-9-]{1,63}){0,8}\.[A-Za-z]{2,24}/g;
const LONG_DIGIT_RUN = /\d{8,}/g;
const LINE_BREAK = /\r\n|\r|\n/g;
// Control characters other than the line feed; the pattern exists to match them.
// eslint-disable-next-line no-control-regex -- matching control characters is the point
const CONTROL = /[\u0000-\u0009\u000b-\u001f\u007f]/g;

/** Text kept past a cut, so an email or a digit run that crosses the cut is still found whole and scrubbed. */
export const SCRUB_MARGIN = 320;

/** Strips emails and long digit runs (phone, card and account numbers), then cuts the text to `max` characters. */
export function scrubText(text: string, max = Number.POSITIVE_INFINITY): string {
  return text
    .slice(0, max + SCRUB_MARGIN)
    .replace(LINE_BREAK, "\n")
    .replace(CONTROL, "")
    .replace(EMAIL_PATTERN, "[email]")
    .replace(LONG_DIGIT_RUN, "[number]")
    .slice(0, max);
}

/** Makes a value safe for a single-line field: line breaks become the two characters \n, so a report cannot forge a log line. */
export function oneLine(text: string): string {
  return text.replace(LINE_BREAK, "\\n").replace(CONTROL, "");
}

/** A single-line field: bounded first, then escaped and scrubbed. */
export function scrubLine(text: string, max: number): string {
  return scrubText(oneLine(text.slice(0, max + SCRUB_MARGIN)), max);
}
