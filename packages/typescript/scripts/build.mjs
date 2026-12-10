// Builds dist/: ES modules with type declarations, plus two single-file
// browser bundles (an ES module and a classic script exposing `BibleIO`).

import { execFileSync } from "node:child_process";
import { chmodSync, readFileSync, rmSync } from "node:fs";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";

const root = fileURLToPath(new URL("..", import.meta.url));
const require = createRequire(import.meta.url);
const { version } = JSON.parse(readFileSync(`${root}package.json`, "utf8"));

if (!readFileSync(`${root}src/index.ts`, "utf8").includes(`export const version = "${version}";`)) {
  throw new Error(`src/index.ts does not export version ${version}; keep it equal to package.json`);
}

rmSync(`${root}dist`, { recursive: true, force: true });
execFileSync(
  process.execPath,
  [require.resolve("typescript/bin/tsc"), "-p", "tsconfig.build.json"],
  {
    cwd: root,
    stdio: "inherit",
  },
);
chmodSync(`${root}dist/bin.js`, 0o755);

const banner = `/*! bible-io-references ${version} | AGPL-3.0-only | https://github.com/m0ty/bible-io-references */`;
const shared = {
  absWorkingDir: root,
  entryPoints: ["src/index.ts"],
  bundle: true,
  minify: true,
  target: "es2022",
  legalComments: "none",
  banner: { js: banner },
};
await build({ ...shared, format: "esm", outfile: "dist/browser/bible-io-references.min.js" });
await build({
  ...shared,
  format: "iife",
  globalName: "BibleIO",
  outfile: "dist/browser/bible-io-references.global.min.js",
});
