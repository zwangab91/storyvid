"""Fixtures shared by the bucket tests: films saved with paperwing.store into tests/gcs_fake.py and the hosted
handler on an ephemeral port, with the fake GitHub for runs."""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.request

import pytest

from paperwing import gcs, store as S
from paperwing.webapp import github as G
from paperwing.webapp import hosted as H
from tests.gcs_fake import STATIC_TOKEN, FakeGCS
from tests.test_webapp_hosted import KEY, FakeGitHub, NoRedirect, project_files

BUCKET = "proj-paperwing"
SA = "paperwing-store@proj.iam.gserviceaccount.com"
CFG = {"bucket": BUCKET, "serviceAccount": SA, "projectNumber": "1", "pool": "paperwing"}


def write_folder(root: str, files: dict, key: str) -> str:
    for path, data in files.items():
        if not path.startswith(key + "/"):
            continue
        full = os.path.join(root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb" if isinstance(data, bytes) else "w") as f:
            f.write(data)
    return os.path.join(root, key)


@pytest.fixture()
def bucket(tmp_path):
    fake = FakeGCS(BUCKET, SA)
    st = S.Store(gcs.Bucket(BUCKET, gcs.Credentials(CFG, static_token=STATIC_TOKEN, session=fake), session=fake),
                 log=lambda *a: None)
    files = project_files(time.time() - 600)
    folder = write_folder(str(tmp_path), files, KEY)
    st.push(folder, "films", KEY, by="test")
    with open(os.path.join(folder, "media", "clip-2.mp4"), "wb") as f:
        f.write(b"\0\0\0\x18ftypmp42 a new take")
    st.push(folder, "experiments", "tortoise-try", by="test", base=st.record("films", KEY), note="new motion prompt")
    return {"fake": fake, "st": st, "folder": folder}


@pytest.fixture()
def studio(bucket, monkeypatch):
    for name in list(os.environ):
        if name.startswith(("STUDIO_", "VERCEL_")) or name in ("GITHUB_TOKEN", "GEMINI_API_KEY"):
            monkeypatch.delenv(name)
    monkeypatch.setattr(H, "FAIL_DELAY", 0)
    servers = []

    def start(**env):
        env = {"STUDIO_REPO": "owner/storyvid", "STUDIO_PASSWORD": "edit-pass", "STUDIO_STORE": "gcs",
               "STUDIO_WORKFLOW_REF": "main", **env}
        s = H.Settings(env)
        app = H.HostedApp(s, G.GitHub(s.repo, s.branch, s.token, session=FakeGitHub()), store=bucket["st"])
        srv = H.make_server(app, "127.0.0.1", 0)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        servers.append(srv)
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        jar = {}

        def js(method, path, body=None, headers=None):
            data = json.dumps(body).encode() if body is not None else None
            h = {"Origin": base} if method in ("POST", "PATCH") else {}
            if data is not None:
                h["Content-Type"] = "application/json"
            if jar.get("c"):
                h["Cookie"] = jar["c"]
            h.update(headers or {})
            req = urllib.request.Request(base + path, data=data, method=method, headers=h)
            try:
                with urllib.request.build_opener(NoRedirect).open(req, timeout=30) as r:
                    code, hd, raw = r.status, dict(r.headers), r.read()
            except urllib.error.HTTPError as e:
                code, hd, raw = e.code, dict(e.headers), e.read()
            if "Set-Cookie" in hd:
                jar["c"] = hd["Set-Cookie"].split(";")[0]
            return code, json.loads(raw.decode() or "null")

        return {"app": app, "json": js, "base": base,
                "login": lambda: js("POST", "/api/login", {"password": "edit-pass"})}

    yield start
    for srv in servers:
        srv.shutdown()
        srv.server_close()
