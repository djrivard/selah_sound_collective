// GET /api/access?k=KEY  ->  what this download key unlocks
import { CONFIG, json, fail, tokenRecord, testaments, hasBook, configured } from "../../shop/lib.js";

export async function onRequestGet({ request, env }) {
  if (!configured(env)) return fail("The shop is not switched on yet.", 503);
  const k = new URL(request.url).searchParams.get("k");
  const rec = await tokenRecord(env, k);
  if (!rec || rec.revoked) return fail("That download link is not valid.", 404);
  const p = CONFIG.products[rec.product] || {};
  return json({
    product: rec.product,
    productName: p.name,
    physical: Boolean(p.physical),
    formatName: p.physical ? (CONFIG.formats[rec.format] || null) : null,
    invoice: rec.invoice,
    testaments: testaments(rec.product),
    book: hasBook(rec.product),
    songs: p.covers === "song" ? [rec.song] : null,
  });
}
