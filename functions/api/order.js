// POST /api/order  {product, format?, region?}  ->  {id}
// Creates a PayPal order at the price set in config (never from the browser).
import { CONFIG, json, fail, money, quote, invoiceCode, paypal, configured, catalog } from "../../shop/lib.js";

export async function onRequestPost({ request, env }) {
  if (!configured(env)) return fail("The shop is not switched on yet.", 503);
  let input;
  try {
    input = await request.json();
  } catch {
    return fail("Bad request.");
  }
  const { product, format, region } = input || {};
  const q = quote(product, format, region);
  if (!q) return fail("Unknown product or option.");

  const p = q.product;
  const cur = CONFIG.currency;
  let name;
  if (p.covers === "song") {
    const song = (await catalog(request, env)).songs[format];
    if (!song) return fail("Unknown song.");
    name = `${song.n} — MP3 download`;
  } else {
    name = p.physical ? `${p.name} — ${CONFIG.formats[format]}`
      : p.covers === "book" ? `${p.name} (PDF + EPUB download)` : `${p.name} (MP3 download)`;
  }
  const breakdown = { item_total: { currency_code: cur, value: money(p.price) } };
  if (q.shipping) breakdown.shipping = { currency_code: cur, value: money(q.shipping) };

  const body = {
    intent: "CAPTURE",
    purchase_units: [{
      reference_id: "default",
      invoice_id: invoiceCode(),
      custom_id: [product, format || "", region || ""].join("|"),
      description: "Selah Sound Collective — songs from Scripture",
      soft_descriptor: "SELAHSOUND",
      amount: { currency_code: cur, value: money(q.total), breakdown },
      items: [{
        name: name.slice(0, 127),
        sku: product,
        quantity: "1",
        category: p.physical ? "PHYSICAL_GOODS" : "DIGITAL_GOODS",
        unit_amount: { currency_code: cur, value: money(p.price) },
      }],
    }],
    application_context: {
      brand_name: "Selah Sound Collective",
      shipping_preference: p.physical ? "GET_FROM_FILE" : "NO_SHIPPING",
      user_action: "PAY_NOW",
    },
  };

  try {
    const order = await paypal(env, "POST", "/v2/checkout/orders", body);
    return json({ id: order.id });
  } catch (e) {
    console.error("order failed", e.message);
    return fail("PayPal could not start the checkout. Please try again.", 502);
  }
}
