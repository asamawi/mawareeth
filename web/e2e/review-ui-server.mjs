// Starts the local translation review server on a temporary copy of the repo (argv[2]) and
// prints {port, token} as one JSON line. Run with `node --import ./src/test/loader.mjs`.
// The compile command is a no-op, so no .mo file is touched; the spec stops this process.
import { startReviewServer } from "../scripts/review-ui.mjs";

if (!process.argv[2]) {
  console.error("review-ui-server: a temporary repository root argument is required");
  process.exit(2);
}

const server = await startReviewServer({ root: process.argv[2], port: 0, compile: [process.execPath, "-e", ""] });
console.log(JSON.stringify({ port: server.port, token: server.token }));
process.on("SIGTERM", async () => { await server.close(); process.exit(0); });
process.stdin.resume();
process.stdin.on("end", async () => { await server.close(); process.exit(0); });
