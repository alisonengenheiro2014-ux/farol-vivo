import { cp, mkdir, readFile, writeFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";

const require = createRequire(import.meta.url);
const core = dirname(require.resolve("@capacitor/core/package.json"));
const source = new URL("../", import.meta.url);
const output = new URL("www/", import.meta.url);

await mkdir(output, { recursive: true });
for (const item of ["demo.jpg", "logo.png", "icon-192.png", "icon-512.png",
  "apple-touch-icon.png", "manifest.webmanifest", "modelos", "vendor"]) {
  await cp(new URL(item, source), new URL(item, output), { recursive: true });
}
await cp(join(core, "dist", "index.js"), new URL("capacitor-core.js", output));
await cp(new URL("live-photo.js", import.meta.url), new URL("live-photo.js", output));

const html = await readFile(new URL("index.html", source), "utf8");
await writeFile(new URL("index.html", output),
  html.replace("</head>", '<script type="module" src="./live-photo.js"></script>\n</head>')
    .replace('if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});\n', ""));
