// GET /dl/mp3/<slug>?k=KEY   one song
// GET /dl/zip/<album>?k=KEY  one album as a ZIP
// Streams the file from private storage after checking the buyer's key.
import { CONFIG, fail, tokenRecord, testaments, catalog, fileKey, configured } from "../../shop/lib.js";

function disposition(name) {
  const ascii = name.replace(/[^\x20-\x7E]/g, "-").replace(/"/g, "'");
  return `attachment; filename="${ascii}"; filename*=UTF-8''${encodeURIComponent(name)}`;
}

export async function onRequestGet({ request, env, params }) {
  if (!configured(env)) return fail("The shop is not switched on yet.", 503);
  const [kind, id] = params.path || [];
  if (!["mp3", "zip"].includes(kind) || !id || !/^[a-z0-9-]+$/.test(id)) return fail("Not found.", 404);

  const rec = await tokenRecord(env, new URL(request.url).searchParams.get("k"));
  if (!rec || rec.revoked) return fail("That download link is not valid.", 403);
  const allowed = testaments(rec.product);

  const cat = await catalog(request, env);
  let item, path, name;
  if (kind === "mp3") {
    item = cat.songs[id];
    path = `mp3/${id}.mp3`;
    name = item && item.file;
  } else {
    item = cat.groups[id];
    path = `zip/${id}.zip`;
    name = item && item.zipFile;
  }
  if (!item) return fail("Not found.", 404);
  const single = (CONFIG.products[rec.product] || {}).covers === "song";
  const ok = single ? kind === "mp3" && id === rec.song : allowed.includes(item.t);
  if (!ok) return fail("This file is not part of your purchase.", 403);

  const obj = await env.AUDIO.get(fileKey(env, path), { range: request.headers });
  if (!obj) return fail("That file is being prepared. Please try again shortly.", 404);

  const headers = new Headers();
  headers.set("content-type", kind === "mp3" ? "audio/mpeg" : "application/zip");
  headers.set("content-disposition", disposition(name));
  headers.set("cache-control", "private, no-store");
  headers.set("accept-ranges", "bytes");
  headers.set("x-robots-tag", "noindex");
  headers.set("etag", obj.httpEtag);
  let status = 200;
  if (obj.range && request.headers.has("range")) {
    const start = obj.range.offset ?? 0;
    const length = obj.range.length ?? obj.size - start;
    headers.set("content-range", `bytes ${start}-${start + length - 1}/${obj.size}`);
    headers.set("content-length", String(length));
    status = 206;
  } else {
    headers.set("content-length", String(obj.size));
  }
  return new Response(obj.body, { status, headers });
}
