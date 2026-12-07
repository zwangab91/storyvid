"""A stand-in for Google Cloud Storage's JSON API, Google's token exchange (STS), IAM Credentials and GitHub's OIDC
endpoint, answering `requests.Session.request` calls in memory, for testing paperwing.gcs and paperwing.store offline.

It behaves like the bucket scripts/setup_storage.sh makes: no object versioning (a replaced object's old generation
cannot be read), and the service account may replace objects only under renders/ (anything else answers 403).
"""
from __future__ import annotations

import base64
import hashlib
import json as _json
import time
import urllib.parse

SA_TOKEN = "sa-access-token"
STATIC_TOKEN = "local-token"


class Response:
    def __init__(self, status: int, body=None, content: bytes | None = None):
        self.status_code = status
        self._body = body
        self.content = content if content is not None else (_json.dumps(body).encode() if body is not None else b"")

    def json(self):
        if self._body is None:
            return _json.loads(self.content.decode())
        return self._body


class FakeGCS:
    def __init__(self, bucket: str = "proj-paperwing", service_account: str = "paperwing-store@proj.iam.gserviceaccount.com"):
        self.bucket = bucket
        self.service_account = service_account
        self.objects: dict[str, dict] = {}
        self.generation = 1000
        self.calls: list[tuple[str, str]] = []
        self.fail_next: list[int] = []  # statuses to answer the next storage calls with (transient failures)
        self.sts_subjects: list[str] = []
        self.oidc_audiences: list[str] = []
        self.copies: list[tuple[str, str, dict]] = []  # (src, dst, params) of every rewrite asked for

    # ---- helpers for tests
    def put(self, name: str, data: bytes, metadata: dict | None = None, cache_control: str | None = None) -> dict:
        self.generation += 1
        obj = {"name": name, "data": data, "generation": str(self.generation), "metadata": dict(metadata or {}),
               "updated": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())}
        if cache_control:
            obj["cacheControl"] = cache_control
        self.objects[name] = obj
        return obj

    def resource(self, obj: dict) -> dict:
        r = {"name": obj["name"], "bucket": self.bucket, "size": str(len(obj["data"])), "generation": obj["generation"],
             "updated": obj["updated"], "md5Hash": base64.b64encode(hashlib.md5(obj["data"]).digest()).decode()}
        if obj["metadata"]:
            r["metadata"] = obj["metadata"]
        if obj.get("cacheControl"):
            r["cacheControl"] = obj["cacheControl"]
        return r

    def storage_calls(self, method: str | None = None) -> list[str]:
        return [u for m, u in self.calls if "storage" in u and (method is None or m == method)]

    # ---- the session interface
    def request(self, method, url, params=None, headers=None, data=None, json=None, timeout=None):
        self.calls.append((method, url))
        u = urllib.parse.urlsplit(url)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        q.update({k: str(v) for k, v in (params or {}).items()})
        headers = headers or {}
        if u.netloc == "sts.googleapis.com":
            self.sts_subjects.append(data["subject_token"])
            assert data["grant_type"] == "urn:ietf:params:oauth:grant-type:token-exchange"
            return Response(200, {"access_token": "federated", "token_type": "Bearer", "expires_in": 3600})
        if u.netloc == "iamcredentials.googleapis.com":
            assert self.service_account in u.path
            if u.path.endswith(":generateAccessToken"):
                assert headers.get("Authorization") == "Bearer federated"
                return Response(200, {"accessToken": SA_TOKEN, "expireTime": "2099-01-01T00:00:00Z"})
            if u.path.endswith(":signBlob"):
                assert headers.get("Authorization") in (f"Bearer {SA_TOKEN}", f"Bearer {STATIC_TOKEN}")
                payload = base64.b64decode(json["payload"])
                return Response(200, {"keyId": "k", "signedBlob": base64.b64encode(hashlib.sha256(payload).digest()).decode()})
        if u.netloc == "oidc.github.test":
            assert headers.get("Authorization") == "bearer gh-request-token"
            self.oidc_audiences.append(q["audience"])
            return Response(200, {"value": "github-jwt"})
        if u.netloc != "storage.googleapis.com":
            return Response(404, {"error": {"message": f"no fake for {url}"}})
        if "X-Goog-Signature" in q and u.path.startswith(f"/{self.bucket}/"):  # a signed link: no Authorization
            obj = self.objects.get(urllib.parse.unquote(u.path[len(self.bucket) + 2:]))
            return Response(200, content=obj["data"]) if obj else Response(404, {"error": {"message": "NoSuchKey"}})
        if headers.get("Authorization") not in (f"Bearer {SA_TOKEN}", f"Bearer {STATIC_TOKEN}"):
            return Response(401, {"error": {"message": "no credentials"}})
        if self.fail_next:
            return Response(self.fail_next.pop(0), {"error": {"message": "try again"}})
        return self._storage(method, u.path, q, headers, data, json)

    def get(self, url, params=None, headers=None, timeout=None, **kw):
        return self.request("GET", url, params=params, headers=headers, timeout=timeout)

    def _storage(self, method, path, q, headers, data, body):
        parts = path.split("/")
        # /storage/v1/b/<bucket>/o[/<name>[/rewriteTo/b/<bucket>/o/<name>]]   /upload/storage/v1/b/<bucket>/o
        if path.startswith("/upload/storage/v1/b/"):
            assert urllib.parse.unquote(parts[5]) == self.bucket
            return self._upload(q, headers, data)
        assert path.startswith("/storage/v1/b/") and urllib.parse.unquote(parts[4]) == self.bucket
        if len(parts) == 6:  # list
            return self._list(q)
        name = urllib.parse.unquote(parts[6])
        if len(parts) > 7 and parts[7] == "rewriteTo":
            return self._rewrite(name, urllib.parse.unquote(parts[11]), q)
        obj = self.objects.get(name)
        if method != "GET":
            return Response(405, {"error": {"message": "not faked"}})
        if obj is None or (q.get("generation") and q["generation"] != obj["generation"]):
            return Response(404, {"error": {"message": "No such object"}})
        if q.get("alt") == "media":
            return Response(200, content=obj["data"])
        return Response(200, self.resource(obj))

    def _may_write(self, name: str, q: dict):
        exists = name in self.objects
        want = q.get("ifGenerationMatch")
        if want is not None and (exists and self.objects[name]["generation"] != want or not exists and want != "0"):
            return Response(412, {"error": {"message": "At least one of the pre-conditions you specified did not hold."}})
        if exists and not name.startswith("renders/"):  # objectViewer + objectCreator: no overwrite outside renders/
            return Response(403, {"error": {"message": "storage.objects.delete denied"}})
        return None

    def _upload(self, q, headers, data):
        name = q["name"]
        refused = self._may_write(name, q)
        if refused:
            return refused
        metadata, cache_control = {}, None
        if q["uploadType"] == "multipart":
            boundary = headers["Content-Type"].split("boundary=")[1].encode()
            sections = data.split(b"--" + boundary)
            head = sections[1].split(b"\r\n\r\n", 1)[1].rstrip(b"\r\n")
            meta = _json.loads(head)
            assert meta["name"] == name
            metadata = meta.get("metadata") or {}
            cache_control = meta.get("cacheControl")
            assert all(isinstance(v, str) for v in metadata.values())
            content = sections[2].split(b"\r\n\r\n", 1)[1]
            assert content.endswith(b"\r\n")
            content = content[:-2]
        else:
            content = data
        return Response(200, self.resource(self.put(name, bytes(content), metadata, cache_control)))

    def _rewrite(self, src, dst, q):
        obj = self.objects.get(src)
        if obj is None or (q.get("sourceGeneration") and q["sourceGeneration"] != obj["generation"]):
            return Response(404, {"error": {"message": "No such object"}})
        self.copies.append((src, dst, dict(q)))
        refused = self._may_write(dst, q)
        if refused:
            return refused
        new = self.put(dst, obj["data"], obj["metadata"])
        return Response(200, {"kind": "storage#rewriteResponse", "done": True, "resource": self.resource(new)})

    def _list(self, q):
        prefix, delim = q.get("prefix", ""), q.get("delimiter")
        names = sorted(n for n in self.objects if n.startswith(prefix) and n >= q.get("startOffset", ""))
        items, prefixes = [], set()
        for n in names:
            rest = n[len(prefix):]
            if delim and delim in rest:
                prefixes.add(prefix + rest.split(delim, 1)[0] + delim)
            else:
                items.append(self.resource(self.objects[n]))
        start = int(q.get("pageToken") or 0)
        page = 2  # small pages, so paging is exercised
        body = {"items": items[start:start + page]} if items else {}
        if start + page < len(items):
            body["nextPageToken"] = str(start + page)
        if prefixes and start == 0:
            body["prefixes"] = sorted(prefixes)
        return Response(200, body)
