// Whitespace helpers that match the reference implementation exactly.
//
// `String.prototype.trim` leaves U+0085 (next line) in place, while the Dart
// reference trims it, so trimming is spelled out here.

const LEADING = /^[\s\u0085]+/;
const TRAILING = /[\s\u0085]+$/;
const WHITESPACE_RUN = /\s+/g;

/** Removes leading and trailing whitespace, including U+0085. */
export function trim(value: string): string {
  return value.replace(LEADING, "").replace(TRAILING, "");
}

/** Removes leading whitespace, including U+0085. */
export function trimStart(value: string): string {
  return value.replace(LEADING, "");
}

/** Replaces every run of whitespace with one space. */
export function collapseWhitespace(value: string): string {
  return value.replace(WHITESPACE_RUN, " ");
}

/** Whether `value` is empty or only whitespace. */
export function isBlank(value: string): boolean {
  return trim(value).length === 0;
}
