// Deterministic esbuild build of the PowerGuesser panel.
//
// One ESM bundle, minified, no sourcemap, no absolute paths in the output.
// The default outfile resolves from this file's own location; a
// `--outfile=<path>` argument (resolved against the cwd) overrides it.
import { build } from "esbuild";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));

function parseOutfile(argv) {
  for (const arg of argv) {
    if (arg.startsWith("--outfile=")) {
      return resolve(process.cwd(), arg.slice("--outfile=".length));
    }
  }
  return resolve(
    here,
    "../custom_components/powerguesser/panel/powerguesser-panel.js",
  );
}

const outfile = parseOutfile(process.argv.slice(2));

await build({
  entryPoints: [resolve(here, "src/panel.ts")],
  outfile,
  bundle: true,
  format: "esm",
  target: "es2022",
  minify: true,
  sourcemap: false,
  legalComments: "eof",
  charset: "utf8",
  logLevel: "warning",
});
