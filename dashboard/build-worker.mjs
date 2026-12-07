import { createHash } from "node:crypto";
import { readdir, readFile, writeFile } from "node:fs/promises";

const paths = ["index.html", "manifest.webmanifest", "ila-192.png", "ila-512.png",
  ...(await readdir("dist/assets")).map(name => "assets/" + name)];
const hash = createHash("sha256");
for (const path of paths) hash.update(await readFile("dist/" + path));
const cache = "ila-shell-" + hash.digest("hex").slice(0, 16);
await writeFile("dist/sw.js", `
const name = ${JSON.stringify(cache)};
const paths = ${JSON.stringify(paths.map(path => "/" + path))};
self.addEventListener("install", event => event.waitUntil(
  caches.open(name).then(cache => cache.addAll(paths))
));
self.addEventListener("activate", event => event.waitUntil(
  caches.keys().then(keys => Promise.all(keys.filter(k => k.startsWith("ila-shell-") && k !== name).map(k => caches.delete(k)))).then(() => self.clients.claim())
));
self.addEventListener("fetch", event => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || url.origin !== location.origin) return;
  const route = event.request.mode === "navigate" && /^\\/(?:$|student(?:\\/|$)|teacher(?:\\/|$)|admin(?:\\/|$))/.test(url.pathname);
  if (route || paths.includes(url.pathname)) event.respondWith(caches.open(name).then(async cache =>
    (await cache.match(route ? "/index.html" : url.pathname)) || fetch(event.request)));
});
`);
