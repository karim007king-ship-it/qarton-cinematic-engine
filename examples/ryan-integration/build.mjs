import { readFile, writeFile, mkdir } from "node:fs/promises";
import { execFileSync } from "node:child_process";
import { build } from "esbuild";

const here = new URL("./", import.meta.url);
const lab = new URL("../cinematic-runtime-lab/", here);
const root = new URL("../../", here);
const read = (base, file) => readFile(new URL(file, base), "utf8");
const [html, css, input] = await Promise.all([read(lab, "index.html"), read(lab, "style.css"), read(here, "runtime.scene.json")]);
const scene = JSON.parse(input);
const assets = Object.fromEntries(await Promise.all(scene.assets.map(async ({ src }) =>
  [src, `data:image/webp;base64,${(await readFile(new URL(src, here))).toString("base64")}`])));
const result = await build({
  entryPoints: [new URL("runtime-lab.js", lab).pathname], bundle: true, write: false,
  format: "esm", platform: "browser", target: ["chrome100"]
});
const commit = process.env.QARTON_PREVIEW_COMMIT ?? execFileSync("git", ["rev-parse", "HEAD"], { cwd: root, encoding: "utf8" }).trim();
const safeJson = value => JSON.stringify(value).replaceAll("<", "\\u003c");
const script = `globalThis.__QARTON_STORY__=${safeJson({ scenes: [scene] })};
globalThis.__QARTON_ASSETS__=${safeJson(assets)};
globalThis.__QARTON_COMMIT__=${safeJson(commit)};
${result.outputFiles[0].text.replace(/<\/script/gi, "<\\/script")}`;
const standalone = html.replace("QARTON — Cinematic Runtime Lab", "QARTON — ريان")
  .replace('<link rel="stylesheet" href="style.css">', `<style>${css}</style>`)
  .replace(/<footer>.*?<\/footer>/u, "<footer>معاينة ريان دون إنترنت</footer>")
  .replace('<script type="module" src="runtime-lab.js"></script>', () => `<script type="module">${script}</script>`);
const dist = new URL("dist/", root);
await mkdir(dist, { recursive: true });
await writeFile(new URL("qarton-ryan-caps09b15.html", dist), standalone);
