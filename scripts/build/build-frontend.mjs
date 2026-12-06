// Builds the dashboard into src/ios_update_helper/web/static without third-party packages.
// Uses Node's built-in TypeScript type stripping (Node >= 22.13). Type checking is done separately
// with `npx tsc --noEmit` (see package.json / CI).
import { stripTypeScriptTypes } from "node:module";
import { copyFileSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const out = join(root, "src", "ios_update_helper", "web", "static");
mkdirSync(out, { recursive: true });

const ts = readFileSync(join(root, "frontend", "src", "main.ts"), "utf8");
const js = stripTypeScriptTypes(ts, { mode: "strip" });
writeFileSync(join(out, "app.js"), js);

for (const f of readdirSync(join(root, "frontend", "public"))) {
  copyFileSync(join(root, "frontend", "public", f), join(out, f));
}
copyFileSync(join(root, "assets", "logo.svg"), join(out, "logo.svg"));
console.log(`Dashboard built into ${out}`);
