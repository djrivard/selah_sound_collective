// POST /api/recover  {email, invoice}  ->  {token}
// For buyers who lost their link: the email they paid with plus the order
// number (SSC-XXXXXXXX, shown after purchase and on the PayPal receipt).
import { json, fail, readRecord, configured } from "../../shop/lib.js";

export async function onRequestPost({ request, env }) {
  if (!configured(env)) return fail("The shop is not switched on yet.", 503);
  let email, invoice;
  try {
    ({ email, invoice } = await request.json());
  } catch {
    return fail("Bad request.");
  }
  email = String(email || "").trim().toLowerCase();
  invoice = String(invoice || "").trim().toUpperCase().replace(/\s+/g, "");
  if (invoice && !invoice.startsWith("SSC-")) invoice = "SSC-" + invoice;
  const nope = fail("We could not find an order with that email and order number. " +
                    "Check your PayPal receipt, or write to hello@selahsoundcollective.com.", 404);
  if (!email || !/^SSC-[A-Z0-9]{8}$/.test(invoice)) return nope;
  const rec = await readRecord(env, `orders/${invoice}.json`);
  if (!rec || rec.email !== email || rec.revoked) return nope;
  return json({ token: rec.token });
}
