"""Google Cloud Storage for the pipeline's outputs (docs/STORAGE.md): a small JSON-API client and keyless credentials.

Standard library plus `requests`, so the Vercel function can import it (api/requirements.txt holds only `requests`).

Credentials
    No key file anywhere. A GitHub Actions run or the Vercel production deployment proves who it is with an OIDC token
    (GitHub's from ACTIONS_ID_TOKEN_REQUEST_URL; Vercel's from the request header x-vercel-oidc-token), Google's token
    exchange (STS) turns it into a federated token, and IAM Credentials turns that into a one-hour token for the storage
    service account (Workload Identity Federation, set up by scripts/setup_storage.sh). The service account signs the
    studio's media links with its own Google-held key through signBlob. Locally, PAPERWING_GCS_TOKEN (for example
    `gcloud auth print-access-token`) stands in for all of that.
Writes
    The service account can add files but not delete or overwrite them (except under renders/), so every write here is
    create-only (ifGenerationMatch=0) unless it is a render. A create that finds the name taken raises
    PreconditionFailed; callers that name files by content treat that as "already saved".
Links
    V4 signed URLs, made from the service account's signature. The signing time is rounded down to a 6-hour step, so a
    page reload gets the same URL (the browser's cache works) and every URL stays valid for at least 6 more hours.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import threading
import time
import urllib.parse
import uuid
from datetime import datetime

STORAGE = "https://storage.googleapis.com"
STS = "https://sts.googleapis.com/v1/token"
IAM_CREDENTIALS = "https://iamcredentials.googleapis.com/v1"
SCOPE = "https://www.googleapis.com/auth/cloud-platform"
METADATA = "http://metadata.google.internal/computeMetadata/v1"
HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(HERE, "store.json")

LINK_STEP = 6 * 3600      # signed links are re-made every 6 hours ...
LINK_EXPIRES = 12 * 3600  # ... and each lives 12 hours, so any link handed out works for at least 6 hours

TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp",
         ".wav": "audio/wav", ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".mp4": "video/mp4", ".webm": "video/webm",
         ".json": "application/json", ".txt": "text/plain; charset=utf-8", ".srt": "text/plain; charset=utf-8",
         ".svg": "image/svg+xml"}


def content_type(name: str) -> str:
    return TYPES.get(os.path.splitext(name)[1].lower(), "application/octet-stream")


class StoreError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


class NotFound(StoreError):
    def __init__(self, message: str = "not found"):
        super().__init__(404, message)


class PreconditionFailed(StoreError):
    """A create-only write found the name taken (or a generation did not match)."""

    def __init__(self, message: str = "the object already exists"):
        super().__init__(412, message)


def load_config(path: str | None = None) -> dict | None:
    """The bucket's settings (paperwing/store.json, written from scripts/setup_storage.sh's output), or None."""
    try:
        with open(path or CONFIG_PATH, encoding="utf-8") as f:
            cfg = json.load(f)
    except (OSError, ValueError):
        return None
    return cfg if isinstance(cfg, dict) and cfg.get("bucket") else None


def _session(session=None):
    if session is not None:
        return session
    import requests
    return requests.Session()


def _epoch(rfc3339: str | None) -> float | None:
    if not rfc3339:
        return None
    try:
        return datetime.fromisoformat(rfc3339.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


# ---------------------------------------------------------------------------------------------- subject tokens
def github_oidc_token(audience: str, env=None, session=None) -> str:
    """A GitHub Actions OIDC token for `audience` (the job needs `permissions: id-token: write`)."""
    env = os.environ if env is None else env
    url, bearer = env.get("ACTIONS_ID_TOKEN_REQUEST_URL"), env.get("ACTIONS_ID_TOKEN_REQUEST_TOKEN")
    if not url or not bearer:
        raise StoreError(401, "no GitHub OIDC token: the workflow needs `permissions: id-token: write`")
    sep = "&" if "?" in url else "?"
    r = _session(session).request("GET", f"{url}{sep}audience={urllib.parse.quote(audience, safe='')}",
                                  headers={"Authorization": f"bearer {bearer}"}, timeout=20)
    if r.status_code != 200:
        raise StoreError(401, f"GitHub refused an OIDC token (HTTP {r.status_code})")
    return r.json()["value"]


class VercelToken:
    """The Vercel function's OIDC token. Vercel hands it to each request as the x-vercel-oidc-token header (it lives two
    hours); the handler passes every one it sees to `offer`, and the newest is used."""

    def __init__(self):
        self._token: str | None = None
        self._lock = threading.Lock()

    def offer(self, token: str | None):
        if token:
            with self._lock:
                self._token = token

    def __call__(self) -> str:
        with self._lock:
            token = self._token
        token = token or os.environ.get("VERCEL_OIDC_TOKEN")
        if not token:
            raise StoreError(401, "no Vercel OIDC token yet (it comes with each request to the production deployment)")
        return token


VERCEL_TOKEN = VercelToken()


# ---------------------------------------------------------------------------------------------- credentials
class Credentials:
    """One-hour access tokens for the storage service account, and its signatures.

    subject_token: a function returning a fresh OIDC token (GitHub's or Vercel's), exchanged through `provider`.
    static_token: an access token to use as it is (local use); signing then goes through signBlob with that token."""

    def __init__(self, cfg: dict, subject_token=None, provider: str | None = None, static_token: str | None = None,
                 session=None, metadata: bool = False):
        self.cfg = cfg
        self.service_account = cfg["serviceAccount"]
        self.metadata = metadata  # Cloud Run: the attached service account's tokens, from the metadata server
        self.subject_token = subject_token
        self.provider = provider
        self.static_token = static_token
        self._session = session
        self._token: tuple[str, float] | None = None
        self._lock = threading.Lock()

    @property
    def session(self):
        if self._session is None:
            self._session = _session()
        return self._session

    def provider_name(self, provider: str | None = None) -> str:
        p = provider or self.provider
        return (f"projects/{self.cfg['projectNumber']}/locations/global/workloadIdentityPools/{self.cfg['pool']}"
                f"/providers/{p}")

    def github_audience(self) -> str:
        return "https://iam.googleapis.com/" + self.provider_name(self.cfg.get("githubProvider", "github"))

    def _federated(self) -> str:
        r = self.session.request("POST", STS, data={
            "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
            "audience": "//iam.googleapis.com/" + self.provider_name(),
            "scope": SCOPE,
            "requested_token_type": "urn:ietf:params:oauth:token-type:access_token",
            "subject_token_type": "urn:ietf:params:oauth:token-type:jwt",
            "subject_token": self.subject_token(),
        }, timeout=20)
        if r.status_code != 200:
            raise StoreError(401, f"Google's token exchange refused this identity: {_message(r)}")
        return r.json()["access_token"]

    def access_token(self) -> str:
        if self.static_token:
            return self.static_token
        if self.metadata:
            return self._metadata_token()
        with self._lock:
            if self._token and self._token[1] - time.time() > 300:
                return self._token[0]
            fed = self._federated()
            r = self.session.request(
                "POST", f"{IAM_CREDENTIALS}/projects/-/serviceAccounts/{self.service_account}:generateAccessToken",
                headers={"Authorization": f"Bearer {fed}"}, json={"scope": [SCOPE], "lifetime": "3600s"}, timeout=20)
            if r.status_code != 200:
                raise StoreError(403, f"could not act as {self.service_account}: {_message(r)}")
            b = r.json()
            self._token = (b["accessToken"], _epoch(b.get("expireTime")) or time.time() + 3000)
            return self._token[0]

    def _metadata_token(self) -> str:
        with self._lock:
            if self._token and self._token[1] - time.time() > 300:
                return self._token[0]
            r = self.session.request("GET", METADATA + "/instance/service-accounts/default/token",
                                     headers={"Metadata-Flavor": "Google"}, timeout=10)
            if r.status_code != 200:
                raise StoreError(401, f"the metadata server gave no token: {_message(r)}")
            b = r.json()
            self._token = (b["access_token"], time.time() + float(b.get("expires_in") or 3000))
            return self._token[0]

    def sign(self, data: bytes) -> bytes:
        """The service account's RSA-SHA256 signature of `data` (IAM Credentials signBlob)."""
        r = self.session.request(
            "POST", f"{IAM_CREDENTIALS}/projects/-/serviceAccounts/{self.service_account}:signBlob",
            headers={"Authorization": f"Bearer {self.access_token()}"},
            json={"payload": base64.b64encode(data).decode("ascii")}, timeout=20)
        if r.status_code != 200:
            raise StoreError(403, f"could not sign a media link: {_message(r)}")
        return base64.b64decode(r.json()["signedBlob"])


def credentials_from_env(cfg: dict, env=None, session=None, vercel: bool | None = None) -> Credentials:
    """Credentials for where this runs: PAPERWING_GCS_TOKEN if set; Cloud Run; a GitHub Actions job; the Vercel
    function."""
    env = os.environ if env is None else env
    if env.get("PAPERWING_GCS_TOKEN"):
        return Credentials(cfg, static_token=env["PAPERWING_GCS_TOKEN"].strip(), session=session)
    if env.get("CLOUD_RUN_JOB") or env.get("K_SERVICE"):  # a Cloud Run job or service: its own service account
        return Credentials(cfg, session=session, metadata=True)
    if env.get("ACTIONS_ID_TOKEN_REQUEST_URL"):
        creds = Credentials(cfg, provider=cfg.get("githubProvider", "github"), session=session)
        creds.subject_token = lambda: github_oidc_token(creds.github_audience(), env, creds.session)
        return creds
    if vercel or (vercel is None and env.get("VERCEL")):
        return Credentials(cfg, subject_token=VERCEL_TOKEN, provider=cfg.get("vercelProvider", "vercel"),
                           session=session)
    raise StoreError(401, "no Google Cloud credentials here: set PAPERWING_GCS_TOKEN (gcloud auth print-access-token), "
                          "or run in GitHub Actions, on Cloud Run or on the Vercel deployment")


def _message(r) -> str:
    try:
        b = r.json()
    except ValueError:
        return f"HTTP {r.status_code}"
    err = b.get("error") if isinstance(b, dict) else None
    if isinstance(err, dict):
        return f"HTTP {r.status_code}: {err.get('message') or err}"
    return f"HTTP {r.status_code}: {b.get('error_description') or err or b}"


# ---------------------------------------------------------------------------------------------- bucket
def _q(name: str) -> str:
    return urllib.parse.quote(name, safe="")


class Bucket:
    """One bucket through the JSON API. `session` is anything with requests.Session's `request` (tests pass a fake)."""

    LIST_FIELDS = "items(name,size,generation,updated,contentType,metadata,md5Hash),prefixes,nextPageToken"

    def __init__(self, name: str, creds: Credentials, session=None, base: str = STORAGE, timeout: float = 60.0,
                 retries: int = 3):
        self.name = name
        self.creds = creds
        self._session = session
        self.base = base.rstrip("/")
        self.timeout = timeout
        self.retries = retries
        self._links: dict = {}
        self._links_lock = threading.Lock()

    @property
    def session(self):
        if self._session is None:
            self._session = self.creds.session if self.creds._session is not None else _session()
        return self._session

    def _call(self, method: str, url: str, *, ok=(200,), headers=None, retries: int | None = None, **kw):
        """One request with the service account's token; transient failures are retried (these are storage calls,
        never paid ones). A retried write whose first try landed answers 412: writers that must tell "mine" from
        "someone else's" put a save id in the object's metadata (store.Store.save, put_working). Raises NotFound,
        PreconditionFailed or StoreError."""
        last = None
        for attempt in range(retries or self.retries):
            h = {"Authorization": f"Bearer {self.creds.access_token()}", **(headers or {})}
            data = kw.get("data")
            if hasattr(data, "seek"):
                data.seek(0)
            try:
                r = self.session.request(method, url, headers=h, timeout=self.timeout, **kw)
            except StoreError:
                raise
            except Exception as e:  # network trouble
                last = StoreError(502, f"could not reach Google Cloud Storage: {e}")
                time.sleep(1.5 * (attempt + 1))
                continue
            if r.status_code in ok:
                return r
            if r.status_code == 404:
                raise NotFound(f"gs://{self.name}: not found")
            if r.status_code == 412:
                raise PreconditionFailed()
            if r.status_code in (408, 429) or r.status_code >= 500:
                last = StoreError(502, f"Google Cloud Storage: {_message(r)}")
                time.sleep(1.5 * (attempt + 1))
                continue
            raise StoreError(r.status_code if r.status_code in (400, 401, 403) else 502,
                             f"Google Cloud Storage: {_message(r)}")
        raise last or StoreError(502, "Google Cloud Storage did not answer")

    def _o(self, name: str) -> str:
        return f"{self.base}/storage/v1/b/{_q(self.name)}/o/{_q(name)}"

    # ---- reads
    def meta(self, name: str) -> dict | None:
        try:
            return self._call("GET", self._o(name)).json()
        except NotFound:
            return None

    def read(self, name: str, generation: str | int | None = None) -> bytes:
        params = {"alt": "media"}
        if generation is not None:
            params["generation"] = str(generation)
        return self._call("GET", self._o(name), params=params).content

    def read_json(self, name: str, generation=None):
        return json.loads(self.read(name, generation).decode("utf-8"))

    def download(self, name: str, path: str, generation=None) -> int:
        """Save an object to a file (written whole, then moved into place). -> bytes."""
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        data = self.read(name, generation)
        tmp = f"{path}.part-{uuid.uuid4().hex[:8]}"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
        return len(data)

    def list(self, prefix: str = "", delimiter: str | None = None, start_offset: str | None = None) -> tuple[list, list]:
        """-> (objects, prefixes) under `prefix`, every page."""
        items, prefixes, token = [], [], None
        while True:
            params = {"prefix": prefix, "maxResults": "1000", "fields": self.LIST_FIELDS}
            if delimiter:
                params["delimiter"] = delimiter
            if start_offset:
                params["startOffset"] = start_offset
            if token:
                params["pageToken"] = token
            b = self._call("GET", f"{self.base}/storage/v1/b/{_q(self.name)}/o", params=params).json()
            items += b.get("items") or []
            prefixes += b.get("prefixes") or []
            token = b.get("nextPageToken")
            if not token:
                return items, prefixes

    # ---- writes
    def upload(self, name: str, data: bytes | None = None, path: str | None = None, *, create_only: bool = True,
               metadata: dict | None = None, ctype: str | None = None, if_generation: str | None = None,
               cache_control: str | None = None) -> dict:
        """Save bytes (or a file) as `name`. create_only (the default): fail with PreconditionFailed if it exists.
        if_generation (with create_only=False): replace only that generation of it ("0": only if there is none).
        cache_control: the object's Cache-Control, which its (signed) links are served with."""
        ctype = ctype or content_type(name)
        params = {"name": name}
        if create_only:
            params["ifGenerationMatch"] = "0"
        elif if_generation is not None:
            params["ifGenerationMatch"] = str(if_generation)
        url = f"{self.base}/upload/storage/v1/b/{_q(self.name)}/o"
        body = data if data is not None else open(path, "rb").read()
        if metadata or cache_control:
            boundary = "paperwing-" + uuid.uuid4().hex
            res = {"name": name, "contentType": ctype, "metadata": {k: str(v) for k, v in (metadata or {}).items()}}
            if cache_control:
                res["cacheControl"] = cache_control
            head = json.dumps(res).encode("utf-8")
            payload = (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n").encode() + head + \
                (f"\r\n--{boundary}\r\nContent-Type: {ctype}\r\n\r\n").encode() + body + \
                f"\r\n--{boundary}--\r\n".encode()
            params["uploadType"] = "multipart"
            r = self._call("POST", url, params=params, data=payload,
                           headers={"Content-Type": f"multipart/related; boundary={boundary}"})
        else:
            params["uploadType"] = "media"
            r = self._call("POST", url, params=params, data=body, headers={"Content-Type": ctype})
        return r.json()

    def copy(self, src: str, dst: str, *, create_only: bool = True, source_generation: str | int | None = None) -> dict:
        """Copy inside the bucket (server side; no download). source_generation: copy that generation of `src` or
        nothing (NotFound if it was replaced since)."""
        params = {"ifGenerationMatch": "0"} if create_only else {}
        if source_generation not in (None, ""):
            params["sourceGeneration"] = str(source_generation)
        url = f"{self.base}/storage/v1/b/{_q(self.name)}/o/{_q(src)}/rewriteTo/b/{_q(self.name)}/o/{_q(dst)}"
        while True:
            b = self._call("POST", url, params=params, json={}).json()
            if b.get("done"):
                return b.get("resource") or {}
            params = {**params, "rewriteToken": b["rewriteToken"]}

    # ---- links
    def signed_url(self, name: str, now: float | None = None, disposition: str | None = None) -> str:
        """A V4 signed GET link for `name` (see the module notes on its lifetime)."""
        t = int((now if now is not None else time.time()) // LINK_STEP * LINK_STEP)
        key = (name, t, disposition)
        with self._links_lock:
            got = self._links.get(key)
        if got:
            return got
        url = sign_url(self.name, name, self.creds.service_account, self.creds.sign, t, LINK_EXPIRES, disposition)
        with self._links_lock:
            if len(self._links) > 20000:
                self._links.clear()
            self._links[key] = url
        return url


def sign_url(bucket: str, name: str, service_account: str, signer, t: int, expires: int,
             disposition: str | None = None, host: str = "storage.googleapis.com") -> str:
    """Google's V4 signing for a GET with only the host header signed (UNSIGNED-PAYLOAD)."""
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(t))
    scope = f"{stamp[:8]}/auto/storage/goog4_request"
    path = f"/{bucket}/" + urllib.parse.quote(name, safe="/~")
    query = {"X-Goog-Algorithm": "GOOG4-RSA-SHA256", "X-Goog-Credential": f"{service_account}/{scope}",
             "X-Goog-Date": stamp, "X-Goog-Expires": str(expires), "X-Goog-SignedHeaders": "host"}
    if disposition:
        query["response-content-disposition"] = disposition
    canonical_query = "&".join(f"{urllib.parse.quote(k, safe='-_.~')}={urllib.parse.quote(v, safe='-_.~')}"
                               for k, v in sorted(query.items()))
    canonical = "\n".join(["GET", path, canonical_query, f"host:{host}\n", "host", "UNSIGNED-PAYLOAD"])
    to_sign = "\n".join(["GOOG4-RSA-SHA256", stamp, scope, hashlib.sha256(canonical.encode()).hexdigest()])
    signature = signer(to_sign.encode("utf-8")).hex()
    return f"https://{host}{path}?{canonical_query}&X-Goog-Signature={signature}"


VERCEL_TIMEOUT = 15.0  # seconds per storage call on Vercel, whose function has 60 s in all ...
VERCEL_RETRIES = 2     # ... so one stalled call cannot use them up (2 x 15 s + 1.5 s at most)


def open_bucket(cfg: dict | None = None, env=None, session=None, vercel: bool | None = None) -> Bucket:
    cfg = cfg or load_config()
    if not cfg:
        raise StoreError(500, "paperwing/store.json is missing: run scripts/setup_storage.sh and commit its settings")
    on_vercel = vercel if vercel is not None else bool((os.environ if env is None else env).get("VERCEL"))
    kw = {"timeout": VERCEL_TIMEOUT, "retries": VERCEL_RETRIES} if on_vercel else {}
    return Bucket(cfg["bucket"], credentials_from_env(cfg, env, session, vercel), session=session, **kw)


__all__ = ["Bucket", "Credentials", "NotFound", "PreconditionFailed", "StoreError", "VERCEL_TOKEN", "content_type",
           "credentials_from_env", "github_oidc_token", "load_config", "open_bucket", "sign_url"]
