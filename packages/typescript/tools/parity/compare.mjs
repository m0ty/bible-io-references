// Compares two result files produced from the same corpus.
//
// Usage: node tools/parity/compare.mjs CORPUS DART_RESULTS TS_RESULTS

import { isDeepStrictEqual } from "node:util";
import { readFileSync } from "node:fs";

const [corpus, left, right] = process.argv
  .slice(2)
  .map((path) => readFileSync(path, "utf8").split("\n").filter(Boolean));
if (corpus.length !== left.length || corpus.length !== right.length) {
  console.error(
    `line counts differ: ${corpus.length} cases, ${left.length} Dart, ${right.length} TypeScript`,
  );
  process.exit(1);
}
let differences = 0;
const byOperation = {};
for (let index = 0; index < corpus.length; index++) {
  const operation = JSON.parse(corpus[index]).op;
  byOperation[operation] = (byOperation[operation] ?? 0) + 1;
  if (isDeepStrictEqual(JSON.parse(left[index]), JSON.parse(right[index]))) continue;
  if (differences++ < 25) {
    console.log(
      `case ${index + 1}: ${corpus[index]}\n  dart: ${left[index]}\n  ts:   ${right[index]}`,
    );
  }
}
console.log(`${corpus.length} observations, ${differences} differences`, byOperation);
process.exit(differences === 0 ? 0 : 1);
