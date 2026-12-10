// GET /api/status -> which shop settings are in place (yes/no only, never values).
// Used to check the Cloudflare setup without switching the shop on.
import { CONFIG, json, fileKey } from "../../shop/lib.js";

export async function onRequestGet({ env }) {
  const status = {
    storageLinked: Boolean(env.AUDIO),
    paypalSecretSet: Boolean(env.PAYPAL_SECRET),
    privateFolderSet: Boolean(env.DL_PREFIX),
    paypalClientIdSet: Boolean(env.PAYPAL_CLIENT_ID || CONFIG.paypalClientId),
    downloadFilesFound: false,
  };
  if (env.AUDIO && env.DL_PREFIX) {
    try {
      status.downloadFilesFound = Boolean(await env.AUDIO.head(fileKey(env, "zip/other.zip")));
    } catch {
      status.downloadFilesFound = false;
    }
  }
  return json(status);
}
