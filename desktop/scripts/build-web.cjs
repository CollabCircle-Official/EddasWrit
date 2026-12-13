const { spawnSync } = require("node:child_process");
const path = require("node:path");

const root = path.resolve(__dirname, "..", "..");
const env = {
  ...process.env,
  DESKTOP_BUILD: "1",
  NEXT_PUBLIC_BACKEND_URL: "http://127.0.0.1:8765",
};
const nextBin = path.join(root, "frontend", "node_modules", "next", "dist", "bin", "next");
const result = spawnSync(process.execPath, [nextBin, "build"], { cwd: path.join(root, "frontend"), env, stdio: "inherit" });
if (result.error) console.error(result.error);
process.exit(result.status ?? 1);
