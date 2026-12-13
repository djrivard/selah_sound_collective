// Shared code for the paid-download shop (Cloudflare Pages Functions).
//
// Cloudflare settings this needs (Pages project > Settings):
//   Bindings  R2 bucket   AUDIO        -> selah-audio
//   Secrets   PAYPAL_SECRET             PayPal REST app secret (live)
//             DL_PREFIX                 private folder in selah-audio for the
//                                       download files and order records
// The PayPal client ID, prices and shipping come from data/site.json, which
// build.py copies into shop/config.js.

import { CONFIG } from "./config.js";

const LIVE = "https://api-m.paypal.com";
const SANDBOX = "https://api-m.sandbox.paypal.com";

export { CONFIG };

export function json(data, status = 200, headers = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", ...headers },
  });
}

export function fail(message, status = 400, extra = {}) {
  return json({ error: message, ...extra }, status);
}

export function money(n) {
  return (Math.round(n * 100) / 100).toFixed(2);
}

function apiBase(env) {
  // PAYPAL_API is only ever set for local testing against a fake PayPal.
  return env.PAYPAL_API || (CONFIG.paypalEnv === "sandbox" ? SANDBOX : LIVE);
}

export function configured(env) {
  return Boolean(env.AUDIO && env.PAYPAL_SECRET && env.DL_PREFIX && clientId(env));
}

function clientId(env) {
  return env.PAYPAL_CLIENT_ID || CONFIG.paypalClientId;
}

export class PayPalError extends Error {
  constructor(status, body) {
    super(`PayPal ${status}: ${JSON.stringify(body).slice(0, 300)}`);
    this.status = status;
    this.body = body;
  }
  issue() {
    return (this.body && this.body.details && this.body.details[0] && this.body.details[0].issue) || "";
  }
}

async function accessToken(env) {
  const r = await fetch(`${apiBase(env)}/v1/oauth2/token`, {
    method: "POST",
    headers: {
      authorization: "Basic " + btoa(`${clientId(env)}:${env.PAYPAL_SECRET}`),
      "content-type": "application/x-www-form-urlencoded",
    },
    body: "grant_type=client_credentials",
  });
  const body = await r.json().catch(() => ({}));
  if (!r.ok || !body.access_token) throw new PayPalError(r.status, body);
  return body.access_token;
}

export async function paypal(env, method, path, body) {
  const token = await accessToken(env);
  const r = await fetch(`${apiBase(env)}${path}`, {
    method,
    headers: {
      authorization: `Bearer ${token}`,
      "content-type": "application/json",
      prefer: "return=representation",
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new PayPalError(r.status, data);
  return data;
}

// What a product costs, from config — the browser never sets a price.
export function quote(product, format, region) {
  const p = CONFIG.products[product];
  if (!p) return null;
  if (p.covers === "song") {
    // single song: `format` carries the song's slug
    return /^[a-z0-9-]{1,80}$/.test(format || "") ? { product: p, shipping: 0, total: p.price } : null;
  }
  if (!p.physical) return { product: p, shipping: 0, total: p.price };
  if (!CONFIG.formats[format]) return null;
  const shipping = CONFIG.shipping[region];
  if (shipping === undefined) return null;
  return { product: p, shipping, total: p.price + shipping };
}

export function randomId(bytes = 24) {
  const a = crypto.getRandomValues(new Uint8Array(bytes));
  return btoa(String.fromCharCode(...a)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

export function invoiceCode() {
  const alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"; // no 0/O, 1/I
  const a = crypto.getRandomValues(new Uint8Array(8));
  return "SSC-" + Array.from(a, (b) => alphabet[b % alphabet.length]).join("");
}

function key(env, path) {
  return `${env.DL_PREFIX.replace(/\/+$/, "")}/${path}`;
}

export async function readRecord(env, path) {
  const obj = await env.AUDIO.get(key(env, path));
  return obj ? obj.json() : null;
}

export async function writeRecord(env, path, data) {
  await env.AUDIO.put(key(env, path), JSON.stringify(data), {
    httpMetadata: { contentType: "application/json" },
  });
}

export function fileKey(env, path) {
  return key(env, path);
}

// The public list of songs and albums (no secrets), built by build.py.
export async function catalog(request, env) {
  const r = await env.ASSETS.fetch(new URL("/downloads/catalog.json", request.url));
  if (!r.ok) throw new Error("catalog missing");
  return r.json();
}

// Which testaments a product unlocks.
export function testaments(product) {
  const p = CONFIG.products[product];
  if (!p || p.covers === "song" || p.covers === "book") return [];
  return p.covers === "all" ? ["ot", "nt"] : [p.covers];
}

// Whether a product includes The Book of Lyrics (PDF + EPUB): the book on its
// own, and the Complete Collection in both forms.
export function hasBook(product) {
  const p = CONFIG.products[product];
  return Boolean(p && CONFIG.book && (p.covers === "book" || p.covers === "all"));
}

export async function tokenRecord(env, token) {
  if (!token || !/^[A-Za-z0-9_-]{20,64}$/.test(token)) return null;
  return readRecord(env, `tokens/${token}.json`);
}
