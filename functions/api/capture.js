// POST /api/capture  {orderID}  ->  {token, invoice}
// Checks the approved order against our prices (and, for the USB/disc set, the
// shipping destination), takes the payment, records the order and hands back a
// private download key.
import {
  CONFIG, json, fail, quote, paypal, PayPalError, randomId,
  readRecord, writeRecord, configured, catalog,
} from "../../shop/lib.js";

function firstCapture(order) {
  const pu = (order.purchase_units || [])[0] || {};
  return ((pu.payments || {}).captures || [])[0] || null;
}

export async function onRequestPost({ request, env }) {
  if (!configured(env)) return fail("The shop is not switched on yet.", 503);
  let orderID;
  try {
    ({ orderID } = await request.json());
  } catch {
    return fail("Bad request.");
  }
  if (!orderID || !/^[A-Z0-9-]{8,40}$/.test(orderID)) return fail("Bad order reference.");

  // Already handled (double click, page refresh)?
  const done = await readRecord(env, `byorder/${orderID}.json`);
  if (done) return json({ token: done.token, invoice: done.invoice });

  let order;
  try {
    order = await paypal(env, "GET", `/v2/checkout/orders/${orderID}`);
  } catch (e) {
    console.error("get order failed", e.message);
    return fail("We could not find that PayPal order.", 404);
  }

  const pu = (order.purchase_units || [])[0] || {};
  const [product, format, region] = String(pu.custom_id || "").split("|");
  const q = quote(product, format, region);
  if (!q) return fail("This order does not match any product.", 400);
  const amount = pu.amount || {};
  if (amount.currency_code !== CONFIG.currency || Math.abs(Number(amount.value) - q.total) > 0.001) {
    return fail("The order amount does not match the price.", 400);
  }

  const isSong = q.product.covers === "song";
  if (isSong && !(await catalog(request, env)).songs[format]) return fail("This order is for an unknown song.", 400);

  if (q.product.physical) {
    const cc = (((pu.shipping || {}).address || {}).country_code || "").toUpperCase();
    if (!cc) return fail("Please add a shipping address in PayPal.", 409, { reason: "shipping" });
    if ((cc === "CA") !== (region === "ca")) {
      const msg = region === "ca"
        ? "You chose Canadian shipping, but the PayPal address is outside Canada. Please choose “Outside Canada” and try again. You have not been charged."
        : "You chose shipping outside Canada, but the PayPal address is in Canada. Please choose “Canada” and try again. You have not been charged.";
      return fail(msg, 409, { reason: "shipping" });
    }
  }

  if (order.status !== "COMPLETED") {
    try {
      order = await paypal(env, "POST", `/v2/checkout/orders/${orderID}/capture`, {});
    } catch (e) {
      const issue = e instanceof PayPalError ? e.issue() : "";
      if (issue === "INSTRUMENT_DECLINED") return fail("Your payment method was declined.", 402, { reason: "declined" });
      if (issue === "ORDER_ALREADY_CAPTURED") {
        const again = await readRecord(env, `byorder/${orderID}.json`);
        if (again) return json({ token: again.token, invoice: again.invoice });
        order = await paypal(env, "GET", `/v2/checkout/orders/${orderID}`);
      } else {
        console.error("capture failed", e.message);
        return fail("PayPal could not complete the payment. You have not been charged.", 502);
      }
    }
  }

  const cap = firstCapture(order);
  if (!cap || !["COMPLETED", "PENDING"].includes(cap.status)) {
    return fail("The payment did not go through. You have not been charged.", 402);
  }

  const payer = order.payer || {};
  const ship = ((order.purchase_units || [])[0] || {}).shipping || {};
  const invoice = pu.invoice_id || `PP-${orderID}`;
  const token = randomId(24);
  const record = {
    invoice,
    orderId: orderID,
    captureId: cap.id,
    status: cap.status,
    product,
    format: format || null,
    region: region || null,
    amount: Number(amount.value),
    currency: amount.currency_code,
    email: String(payer.email_address || "").toLowerCase(),
    name: [((payer.name || {}).given_name || ""), ((payer.name || {}).surname || "")].join(" ").trim(),
    shipTo: ship.name ? ship.name.full_name : null,
    country: ((ship.address || {}).country_code) || null,
    created: new Date().toISOString(),
    token,
  };
  await writeRecord(env, `tokens/${token}.json`,
                    { invoice, product, format: record.format, song: isSong ? format : undefined,
                      email: record.email, created: record.created });
  await writeRecord(env, `orders/${invoice}.json`, record);
  await writeRecord(env, `byorder/${orderID}.json`, { invoice, token });
  return json({ token, invoice });
}
