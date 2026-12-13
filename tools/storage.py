"""Put files into the selah-audio bucket and read public audio back.

Two ways in, picked automatically:
  * SSC_UPLOAD_SECRET set  -> the site's private upload route (/api/upload),
    which writes through the site's own storage connection. No Cloudflare keys.
  * CF_ACCOUNT / CF_ACCESS_KEY / CF_TOKEN / DL_PREFIX set -> direct R2 (S3) access.

Keys are written the same way for both:
  "<slug>.mp3"          public streaming audio (the route never overwrites these)
  "dl/mp3/<slug>.mp3"   private download copy ("dl/" = the private folder)
  "dl/zip/<album>.zip"  private album ZIP
  "dl/book/<name>.pdf|.epub"  The Book of Lyrics (private)

    python3 tools/storage.py put <local file> <key>
    python3 tools/storage.py head <key>
"""
import hashlib
import os
import pathlib
import sys

SITE = os.environ.get("SSC_SITE", "https://selahsoundcollective.com")
AUDIO = "https://audio.selahsoundcollective.com"
BUCKET = "selah-audio"
CHUNK = 50 * 1024 * 1024        # multipart part size for the upload route
SINGLE_MAX = 90 * 1024 * 1024   # larger files go up in parts


def _type(key):
    return {"zip": "application/zip", "pdf": "application/pdf",
            "epub": "application/epub+zip"}.get(key.rsplit(".", 1)[-1], "audio/mpeg")


class RouteStorage:
    def __init__(self, secret):
        import requests
        self.s = requests.Session()
        self.s.headers["x-upload-auth"] = secret
        self.url = f"{SITE}/api/upload"

    def _check(self, r):
        if r.status_code >= 400:
            raise RuntimeError(f"upload route {r.status_code}: {r.text[:200]}")
        return r.json()

    def head(self, key):
        return self._check(self.s.get(self.url, params={"key": key, "op": "head"}, timeout=60))

    def put(self, local, key):
        local = pathlib.Path(local)
        size = local.stat().st_size
        if size <= SINGLE_MAX:
            with open(local, "rb") as f:
                return self._check(self.s.put(self.url, params={"key": key}, data=f,
                                              headers={"content-length": str(size)}, timeout=900))
        up = self._check(self.s.post(self.url, params={"key": key, "op": "mpu-start"}, timeout=60))
        uid, parts = up["uploadId"], []
        try:
            with open(local, "rb") as f:
                n = 1
                while True:
                    chunk = f.read(CHUNK)
                    if not chunk:
                        break
                    r = self._check(self.s.put(self.url, params={"key": key, "op": "mpu-part", "uploadId": uid,
                                                                 "part": n}, data=chunk, timeout=900))
                    parts.append({"partNumber": r["part"], "etag": r["etag"]})
                    n += 1
            return self._check(self.s.post(self.url, params={"key": key, "op": "mpu-finish", "uploadId": uid},
                                           json=parts, timeout=300))
        except Exception:
            try:
                self.s.post(self.url, params={"key": key, "op": "mpu-abort", "uploadId": uid}, timeout=60)
            finally:
                raise


class S3Storage:
    def __init__(self):
        import boto3
        from botocore.config import Config
        e = os.environ
        self.prefix = e["DL_PREFIX"].strip("/")
        self.c = boto3.client(
            "s3", endpoint_url=f"https://{e['CF_ACCOUNT']}.r2.cloudflarestorage.com",
            aws_access_key_id=e["CF_ACCESS_KEY"],
            aws_secret_access_key=hashlib.sha256(e["CF_TOKEN"].encode()).hexdigest(),
            config=Config(signature_version="s3v4", retries={"max_attempts": 6}), region_name="auto")

    def _key(self, key):
        return f"{self.prefix}/{key[3:]}" if key.startswith("dl/") else key

    def head(self, key):
        try:
            h = self.c.head_object(Bucket=BUCKET, Key=self._key(key))
            return {"exists": True, "size": h["ContentLength"]}
        except Exception:
            return {"exists": False, "size": None}

    def put(self, local, key):
        if not key.startswith("dl/") and self.head(key)["exists"]:
            raise RuntimeError(f"{key} already exists; use a new name")
        self.c.upload_file(str(local), BUCKET, self._key(key), ExtraArgs={"ContentType": _type(key)})
        return {"ok": True, "size": pathlib.Path(local).stat().st_size}


def storage():
    secret = os.environ.get("SSC_UPLOAD_SECRET")
    if not secret and os.environ.get("SSC_UPLOAD_SECRET_FILE"):
        secret = pathlib.Path(os.environ["SSC_UPLOAD_SECRET_FILE"]).read_text().strip()
    if secret:
        return RouteStorage(secret)
    if os.environ.get("CF_ACCESS_KEY"):
        return S3Storage()
    raise SystemExit("No upload access: set SSC_UPLOAD_SECRET (upload route) or the CF_* keys.")


def fetch_public(audio_key, dest):
    """Download a song's public streaming MP3."""
    import requests
    dest = pathlib.Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(f"{AUDIO}/{audio_key}", stream=True, timeout=300) as r:
        r.raise_for_status()
        tmp = dest.with_suffix(dest.suffix + ".part")
        with open(tmp, "wb") as f:
            for b in r.iter_content(1 << 20):
                f.write(b)
        tmp.replace(dest)
    return dest


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "head":
        print(storage().head(sys.argv[2]))
    elif len(sys.argv) >= 4 and sys.argv[1] == "put":
        print(storage().put(sys.argv[2], sys.argv[3]))
    else:
        print(__doc__)
