// The dev harness server: one esbuild bundle of `dev/main.ts`, in memory, served
// on 127.0.0.1:8321 together with `dev/index.html`. The page posts its audit
// results back to `/report` (a POST the page makes itself), so the audit driver
// never needs an `eval` that awaits a promise. No new dependency (esbuild is
// already a devDependency); nothing here is an entry of the shipped bundle.
import esbuild from "esbuild";
import { readFileSync } from "node:fs";
import { createServer } from "node:http";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));

export const HOST = "127.0.0.1";
export const PORT = 8321;

/** The largest `/report` body accepted. A page's audit report is a few hundred KB at
 *  most; a body past this is junk (the dev server listens on loopback, but any page
 *  open in the developer's browser can reach it). */
export const MAX_REPORT_BYTES = 8 * 1024 * 1024;

/** Bundle the dev page in memory and return the JS text. */
export async function bundleDev() {
  const result = await esbuild.build({
    entryPoints: [resolve(here, "main.ts")],
    bundle: true,
    format: "esm",
    target: "es2022",
    write: false,
    sourcemap: false,
    logLevel: "warning",
  });
  return result.outputFiles[0].text;
}

/** Start the server. Returns its url, the collected reports and a close(). */
export async function startServer() {
  const js = await bundleDev();
  const html = readFileSync(resolve(here, "index.html"), "utf8");
  const reports = [];
  const waiters = [];

  const server = createServer((req, res) => {
    const url = req.url ?? "/";
    if (req.method === "POST" && url === "/report") {
      let body = "";
      let size = 0;
      let tooLarge = false;
      req.on("data", (chunk) => {
        size += chunk.length;
        if (size > MAX_REPORT_BYTES) {
          tooLarge = true;
          return; // drop the rest; the answer is the 413 at the end
        }
        body += chunk.toString();
      });
      req.on("end", () => {
        if (tooLarge) {
          res.writeHead(413, { "content-type": "text/plain; charset=utf-8" });
          res.end("report too large");
          return;
        }
        try {
          reports.push(JSON.parse(body));
        } catch {
          reports.push({ error: "bad report body" });
        }
        waiters.splice(0).forEach((wake) => wake());
        // Same-origin only: the page is served from this server, so no CORS header.
        res.writeHead(204);
        res.end();
      });
      return;
    }
    if (url === "/main.js" || url === "/main.ts") {
      res.writeHead(200, { "content-type": "text/javascript; charset=utf-8" });
      res.end(js);
      return;
    }
    if (url === "/" || url.startsWith("/?") || url === "/index.html") {
      res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
      res.end(html);
      return;
    }
    res.writeHead(404, { "content-type": "text/plain; charset=utf-8" });
    res.end("not found");
  });

  await new Promise((resolveReady) => server.listen(PORT, HOST, resolveReady));

  return {
    url: `http://${HOST}:${PORT}`,
    reports,
    /** Wait for the report at `index` (the page posts one per page load). */
    nextReport: (index, timeoutMs = 240_000) =>
      new Promise((resolveReport, rejectReport) => {
        if (reports.length > index) {
          resolveReport(reports[index]);
          return;
        }
        const timer = setTimeout(() => rejectReport(new Error("no report arrived")), timeoutMs);
        waiters.push(() => {
          clearTimeout(timer);
          resolveReport(reports[index]);
        });
      }),
    close: () =>
      new Promise((resolveClosed) => {
        server.close(() => resolveClosed());
      }),
  };
}

if (process.argv[1] !== undefined && process.argv[1].endsWith("serve.mjs")) {
  const started = await startServer();
  // eslint-disable-next-line no-console
  console.log(`PowerGuesser dev harness on ${started.url}`);
}
