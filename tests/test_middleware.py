"""middleware.ts (the site's sign-in gate on Vercel) accepts exactly the cookies paperwing/webapp/hosted.py signs."""
import json
import os
import shutil
import subprocess
import time

import pytest

from paperwing.webapp.hosted import Auth, Settings

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV = {"STUDIO_PASSWORD": "edit-pass-123", "STUDIO_VIEW_PASSWORD": "view-pass-456",
       "STUDIO_SESSION_SECRET": "s3cret", "STUDIO_READ_TOKEN": "read-token-" + "x" * 30}
HARNESS = r"""
import mw from '%s';
const cases = JSON.parse(process.argv[2]);
const out = [];
for (const c of cases) {
  const r = await mw(new Request('https://studio.example' + c.path, { method: c.method || 'GET', headers: c.headers || {} }));
  out.push({ status: r.status, next: r.headers.get('x-middleware-next'), type: r.headers.get('content-type') });
}
console.log(JSON.stringify(out));
"""


def node_ok():
    if not shutil.which("node"):
        return False
    v = subprocess.run(["node", "--version"], capture_output=True, text=True).stdout.strip().lstrip("v")
    return tuple(int(x) for x in v.split(".")[:2]) >= (22, 6)


@pytest.mark.skipif(not node_ok(), reason="needs Node 22.6+ (--experimental-strip-types)")
def test_middleware_matches_python_auth(tmp_path):
    auth = Auth(Settings({**ENV, "STUDIO_STORE": "gcs"}))
    edit, view = auth.token("edit"), auth.token("view")
    expired = auth.token("view", now=time.time() - 30 * 24 * 3600)
    forged = "edit." + edit.split(".")[1] + "." + "0" * 64
    html = {"accept": "text/html"}
    cases = [
        {"path": "/paperwing/", "headers": html},
        {"path": "/paperwing/", "headers": {**html, "cookie": f"pw_studio={view}"}},
        {"path": "/paperwing/assets/index.js", "headers": {"cookie": f"a=1; pw_studio={edit}"}},
        {"path": "/paperwing/", "headers": {**html, "cookie": f"pw_studio={expired}"}},
        {"path": "/paperwing/", "headers": {**html, "cookie": f"pw_studio={forged}"}},
        {"path": "/paperwing/assets/index.js"},
        {"path": "/paperwing/", "headers": {**html, "authorization": "Bearer " + ENV["STUDIO_READ_TOKEN"]}},
        {"path": "/paperwing/", "method": "POST", "headers": {**html, "authorization": "Bearer " + ENV["STUDIO_READ_TOKEN"]}},
        {"path": "/paperwing/", "headers": {**html, "authorization": "Bearer wrong"}},
    ]
    script = tmp_path / "h.mjs"
    script.write_text(HARNESS % os.path.join(ROOT, "middleware.ts"))
    r = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", str(script), json.dumps(cases)],
                       capture_output=True, text=True, env={**os.environ, **ENV}, timeout=60)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    passed = [g["next"] == "1" for g in got]
    assert passed == [False, True, True, False, False, False, True, False, False]
    assert got[0]["status"] == 401 and got[0]["type"].startswith("text/html")  # the sign-in page
    assert got[5]["status"] == 401 and not (got[5]["type"] or "").startswith("text/html")


@pytest.mark.skipif(not node_ok(), reason="needs Node 22.6+")
def test_middleware_open_without_passwords(tmp_path):
    script = tmp_path / "h.mjs"
    script.write_text(HARNESS % os.path.join(ROOT, "middleware.ts"))
    env = {k: v for k, v in os.environ.items() if not k.startswith("STUDIO_")}
    r = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", str(script),
                        json.dumps([{"path": "/paperwing/"}])], capture_output=True, text=True, env=env, timeout=60)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)[0]["next"] == "1"
