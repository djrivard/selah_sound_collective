// Private upload route for site maintenance: puts song audio and paid-download
// files into the selah-audio bucket through the site's own storage connection,
// so no Cloudflare keys have to be created or shared.
//
// Locked by a long random password. Only its SHA-256 fingerprint is stored
// here; the password itself is never written to this repository. A new
// password (and fingerprint) can be set at any time by changing UPLOAD_KEY.
//
// Allowed targets (anything else is refused):
//   <slug>.mp3          public streaming audio; never overwrites an existing file
//   dl/mp3/<slug>.mp3   tagged download copy in the private folder (may replace)
//   dl/zip/<album>.zip  album ZIP in the private folder (may replace)
//   dl/book/<name>.pdf|.epub  The Book of Lyrics in the private folder (may replace)
//
// Requests (header x-upload-auth: <password>):
//   GET  ?key=K&op=head                 -> {exists, size}
//   PUT  ?key=K            body=file    -> single upload (up to ~95 MB)
//   POST ?key=K&op=mpu-start            -> {uploadId}
//   PUT  ?key=K&op=mpu-part&uploadId=U&part=N  body=chunk -> {part, etag}
//   POST ?key=K&op=mpu-finish&uploadId=U  body=[{partNumber, etag}] -> {size}
//   POST ?key=K&op=mpu-abort&uploadId=U
import { json, fail, fileKey } from "../../shop/lib.js";

const UPLOAD_KEY = "068a889100dd259bd4db1473f7240f4019683b72927fc065880ad68a0cbbdc87";

const PUBLIC_MP3 = /^[a-z0-9][a-z0-9-]{0,79}\.mp3$/;
const PRIVATE = /^dl\/(mp3\/[a-z0-9][a-z0-9-]{0,79}\.mp3|zip\/[a-z0-9-]{1,40}\.zip|book\/[a-z0-9][a-z0-9-]{0,59}\.(pdf|epub))$/;
const TYPES = { mp3: "audio/mpeg", zip: "application/zip", pdf: "application/pdf", epub: "application/epub+zip" };

async function sha256hex(text) {
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

function sameText(a, b) {
  if (a.length !== b.length) return false;
  let d = 0;
  for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return d === 0;
}

function target(env, rel) {
  if (PUBLIC_MP3.test(rel)) return { key: rel, overwrite: false, type: "audio/mpeg" };
  if (PRIVATE.test(rel) && env.DL_PREFIX) {
    return {
      key: fileKey(env, rel.slice(3)),
      overwrite: true,
      type: TYPES[rel.split(".").pop()],
    };
  }
  return null;
}

export async function onRequest({ request, env }) {
  if (!env.AUDIO) return fail("Storage is not connected.", 503);
  const pass = request.headers.get("x-upload-auth") || "";
  if (!pass || !sameText(await sha256hex(pass), UPLOAD_KEY)) return fail("Not allowed.", 403);

  const url = new URL(request.url);
  const t = target(env, url.searchParams.get("key") || "");
  if (!t) return fail("That file name is not allowed.", 403);
  const op = url.searchParams.get("op") || "";
  const m = request.method;

  if (m === "GET" && op === "head") {
    const h = await env.AUDIO.head(t.key);
    return json({ exists: Boolean(h), size: h ? h.size : null });
  }

  if (!t.overwrite && (op === "" || op === "mpu-start") && (await env.AUDIO.head(t.key))) {
    return fail("A file with that name already exists; use a new name.", 409);
  }

  if (m === "PUT" && op === "") {
    if (!request.body) return fail("No file sent.");
    const obj = await env.AUDIO.put(t.key, request.body, { httpMetadata: { contentType: t.type } });
    return json({ ok: true, size: obj.size });
  }

  if (m === "POST" && op === "mpu-start") {
    const up = await env.AUDIO.createMultipartUpload(t.key, { httpMetadata: { contentType: t.type } });
    return json({ uploadId: up.uploadId });
  }

  const uploadId = url.searchParams.get("uploadId") || "";
  if (op.startsWith("mpu-") && !uploadId) return fail("Missing uploadId.");

  if (m === "PUT" && op === "mpu-part") {
    const n = Number(url.searchParams.get("part"));
    if (!Number.isInteger(n) || n < 1 || n > 10000 || !request.body) return fail("Bad part.");
    const part = await env.AUDIO.resumeMultipartUpload(t.key, uploadId).uploadPart(n, request.body);
    return json({ part: part.partNumber, etag: part.etag });
  }

  if (m === "POST" && op === "mpu-finish") {
    const parts = await request.json();
    const obj = await env.AUDIO.resumeMultipartUpload(t.key, uploadId).complete(parts);
    return json({ ok: true, size: obj.size });
  }

  if (m === "POST" && op === "mpu-abort") {
    await env.AUDIO.resumeMultipartUpload(t.key, uploadId).abort();
    return json({ ok: true });
  }

  return fail("Unknown request.", 405);
}
