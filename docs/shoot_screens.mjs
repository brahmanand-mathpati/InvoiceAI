// Takes the web-app screenshots used in the PDF guide, with headless Edge or Chrome over the DevTools protocol.
// Start the web app first (cd web; npm run dev), then:
//   node docs/shoot_screens.mjs "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" <outDir>
// A fresh browser profile is used, so the 15 demo invoices are seeded. 03-review.png is cropped to the form
// side before it goes in the guide, because headless browsers cannot draw the PDF preview.
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync, rmSync } from "node:fs";
import { join } from "node:path";

const [exe, out] = process.argv.slice(2);
const BASE = "http://localhost:3000";
const profile = join(out, "profile");
rmSync(profile, { recursive: true, force: true });
mkdirSync(out, { recursive: true });

const port = 9333;
const proc = spawn(exe, [
  "--headless=new", `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`,
  "--no-first-run", "--no-default-browser-check", "--hide-scrollbars", "about:blank",
]);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

let targets;
for (let i = 0; i < 50; i++) {
  try { targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json(); if (targets.length) break; } catch {}
  await sleep(300);
}
const page = targets.find((t) => t.type === "page");
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener("open", r));
let id = 0;
const pending = new Map();
ws.addEventListener("message", (e) => {
  const m = JSON.parse(e.data);
  if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
});
const send = (method, params = {}) => new Promise((res, rej) => {
  const n = ++id; pending.set(n, (m) => (m.error ? rej(new Error(method + ": " + m.error.message)) : res(m.result)));
  ws.send(JSON.stringify({ id: n, method, params }));
});
const evalJs = async (expr) => (await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true })).result.value;

await send("Page.enable");
await send("Runtime.enable");

async function view(w, h, dark = false, mobile = false) {
  await send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: mobile ? 2 : 1.5, mobile });
  await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: dark ? "dark" : "light" }, { name: "prefers-reduced-motion", value: "reduce" }] });
}
async function go(path, wait = 3500) {
  await send("Page.navigate", { url: BASE + path });
  await sleep(wait);
}
async function setTheme(t) {
  await evalJs(`localStorage.setItem("theme", "${t}"); true`);
}
async function shot(name) {
  await evalJs("window.scrollTo(0,0); document.querySelectorAll('nextjs-portal').forEach(e => e.remove()); true");
  await sleep(400);
  const { data } = await send("Page.captureScreenshot", { format: "png" });
  writeFileSync(join(out, name + ".png"), Buffer.from(data, "base64"));
  console.log("saved", name);
}

// First visit seeds the 15 demo invoices.
await view(1280, 860);
await go("/", 6000);
await setTheme("light");
await go("/", 4000);
await shot("01-landing");

await view(1280, 1000);
await go("/upload");
await shot("02-upload");

// Run the maths-error sample (stored answer, no key needed) and land on its Review page.
await view(1280, 1180);
await go("/upload");
await evalJs(`[...document.querySelectorAll("button")].find(b => /Try a sample/.test(b.textContent)).click(); true`);
for (let i = 0; i < 40; i++) { await sleep(500); if ((await evalJs("location.pathname")).startsWith("/review")) break; }
await sleep(4000);
await shot("03-review");

await view(1280, 900);
await go("/invoices");
await shot("04-invoices");

await view(1280, 1250);
await go("/dashboard");
await shot("05-dashboard");

// Dark theme.
await setTheme("dark");
await view(1280, 860, true);
await go("/", 4000);
await shot("06-landing-dark");
await view(1280, 1250, true);
await go("/dashboard");
await shot("07-dashboard-dark");

// Phone width.
await setTheme("light");
await view(390, 844, false, true);
await go("/", 4000);
await shot("08-phone-landing");
await go("/invoices");
await shot("09-phone-invoices");

ws.close();
proc.kill();
