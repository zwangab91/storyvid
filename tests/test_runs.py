"""The site's run API (paperwing/webapp/runs.py): Auto Produce's estimate and its run on Cloud Run, the .mp4 render as a
run, a run's progress, stopping it, tickets for the studio's Gemini service, and the film's fix budget. Offline: the
site over tests/gcs_fake.py, Cloud Run as tests/test_cloudrun.py's FakeRun."""
from __future__ import annotations

import hashlib
import json
import time

from paperwing import cloudrun as C
from paperwing import fixes, ticket
from paperwing.webapp import runs as R
from tests.site_fixtures import KEY, bucket, signed, studio  # noqa: F401  (pytest fixtures)
from tests.test_cloudrun import CFG as RUN_CFG, FakeRun, Token

SA = "paperwing-store@proj.iam.gserviceaccount.com"  # tests/site_fixtures.py's storage account


def site(studio, **env):
    run = FakeRun()
    return studio(cloud=C.CloudRun(RUN_CFG, creds=Token(), session=run), **env), run


def started(run) -> dict:
    """The inputs of the newest run the site started."""
    body = [c for c in run.calls if c[0] == "POST" and c[1].endswith(":run")][-1][2]
    return {v["name"]: v["value"] for v in body["overrides"]["containerOverrides"][0]["env"]}


def draft_change(h, change) -> dict:
    """A change made in Paperwing's screens, kept in the film's draft (not saved as a version)."""
    js = h["json"]
    film = js("GET", f"/api/ui/project?key={KEY}")[1]["project"]
    change(film)
    sv = film["storyvidStorage"]
    code, out = js("POST", "/api/ui/save", {"key": KEY, "base": sv["version"], "draftGen": sv["draftGen"],
                                            "project": film})
    assert code == 200, out
    return out


def checkpoint(st, base, what, project, usd, by="local", files=None):
    """A run's checkpoint on version `base`: its spend.json goes on from that version's (as a run's does)."""
    rec = st.record("films", KEY, base) or {}
    calls = json.loads((rec.get("records") or {}).get("spend.json") or "{}").get("calls") or []
    st.put_working(st.checkpoint_object("films", KEY), {
        "format": 1, "kind": "checkpoint", "state": "open", "area": "films", "film": KEY, "base": base,
        "saved": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "what": what, "by": by, "files": files or {},
        "records": {"project.json": json.dumps(project), "spend.json": json.dumps({"calls": [*calls, {"usd": usd}]})}})


# ---------------------------------------------------------------------------------------------- Auto Produce
def test_auto_produce_shows_its_estimate_saves_the_draft_and_starts_a_film_run(studio, bucket, monkeypatch):
    monkeypatch.setenv("PAPERWING_SERVICE_URL", "https://paperwing-api-1.us-east1.run.app")
    h, run = site(studio)
    js = h["json"]
    h["login"]()
    draft_change(h, lambda film: film.update(title="Renamed before the run"))
    code, est = js("POST", "/api/ui/run/estimate", {"key": KEY, "mode": "smart-complete"})
    assert code == 200 and est["draft"] is True and est["latest"] == 1, est
    assert est["spentUsd"] == 3.25 and est["parallel"] == R.PARALLEL and est["maxBudgetUsd"] == C.MAX_RUN_USD
    assert est["reviewUsd"] > 0 and est["totalUsd"] == round(est["estimate"]["usd"] + est["reviewUsd"], 2)
    assert est["totalUsd"] + 1 <= est["suggestedBudgetUsd"] <= C.MAX_RUN_USD
    assert js("POST", "/api/ui/run/estimate", {"key": KEY, "review": False})[1]["reviewUsd"] == 0
    assert js("POST", "/api/ui/run/estimate", {"key": KEY, "mode": "fresh-rebuild"})[1]["estimate"]["usd"] > \
        est["estimate"]["usd"]  # a rebuild makes everything again

    for bad, why in (({"budget": 0}, "above 0"), ({"budget": 101}, "at most 100"), ({"budget": "4"}, "number"),
                     ({"budget": 4, "parallel": 9}, "parallel"), ({"kind": "anything"}, "kind")):
        code, err = js("POST", "/api/ui/run/start", {"key": KEY, "kind": "produce", **bad})
        assert code == 400 and why in err["error"], (bad, err)
    assert not [c for c in run.calls if c[0] == "POST"] and bucket["st"].latest_number("films", KEY) == 1

    code, out = js("POST", "/api/ui/run/start", {"key": KEY, "kind": "produce", "mode": "smart-complete",
                                                 "budget": 4.5})
    assert code == 200 and out["savedVersion"] == 2, out  # the draft became the film's next version first
    st = bucket["st"]
    assert st.latest_number("films", KEY) == 2 and st.history("films", KEY)[-1].get("label") == "before Auto Produce"
    env = started(run)
    assert env["FILM"] == KEY and env["AREA"] == "films" and env["MANIFEST"] == "" and env["DRY_RUN"] == "false"
    assert env["BUDGET_USD"] == "4.50" and env["MODE"] == "smart-complete" and env["PAPERWING_REVIEW"] == "on"
    assert env["PAPERWING_PARALLEL"] == "3" and env["EXPORT_ONLY"] == "false" and "Auto Produce" in env["NOTE"]
    assert out["run"]["target"] == f"films/{KEY}" and out["run"]["status"] == "queued"

    # one run of a film at a time; while it goes no ticket is given for the film (its version would go on top)
    code, err = js("POST", "/api/ui/run/start", {"key": KEY, "kind": "produce", "budget": 2})
    assert code == 409 and err["job"]["id"] == out["run"]["id"], err
    code, err = js("POST", "/api/ui/ticket", {"key": KEY})
    assert code == 409 and err["job"]["id"] == out["run"]["id"], err
    assert len([c for c in run.calls if c[1].endswith(":run")]) == 1


def test_options_reach_the_run(studio, bucket):
    h, run = site(studio)
    h["login"]()
    code, out = h["json"]("POST", "/api/ui/run/start", {"key": KEY, "kind": "produce", "mode": "fresh-rebuild",
                                                        "budget": 12, "review": False, "parallel": 1})
    assert code == 200 and out["savedVersion"] is None, out  # no draft: nothing to save first
    env = started(run)
    assert (env["MODE"], env["BUDGET_USD"], env["PAPERWING_REVIEW"], env["PAPERWING_PARALLEL"]) == \
        ("fresh-rebuild", "12.00", "", "")
    assert env["PAPERWING_BEATS"] == ""  # no Film length given: Paperwing's 5 to 8


def test_auto_produce_offers_beats_from_the_story_text_when_the_director_is_asked(studio, bucket):
    """A run that makes a new storyboard (a fresh rebuild) is priced for each Film length: "story", as many beats as the
    story text needs (first: what the dialog picks), and Paperwing's 5 to 8; the choice reaches the job."""
    from paperwing import pipeline as P
    h, run = site(studio)
    js = h["json"]
    h["login"]()
    code, est = js("POST", "/api/ui/run/estimate", {"key": KEY, "mode": "smart-complete"})
    assert code == 200 and "lengths" not in est  # the film keeps its storyboard: no Director, no length to pick
    code, est = js("POST", "/api/ui/run/estimate", {"key": KEY, "mode": "fresh-rebuild"})
    assert code == 200 and [x["beats"] for x in est["lengths"]] == ["story", None], est
    story, paperwing = est["lengths"]
    assert paperwing["estimate"] == est["estimate"] and paperwing["totalUsd"] == est["totalUsd"]
    film = js("GET", f"/api/ui/project?key={KEY}")[1]["project"]
    assert story["estimate"]["beats"] == P.story_beats(film["sourceText"], film["language"])
    for x in est["lengths"]:
        assert x["minutes"] == round((x["estimate"]["beats"] * R.BEAT_SEC + 6) / 60, 1)
        assert x["totalUsd"] == round(x["estimate"]["usd"] + x["reviewUsd"], 2) <= x["suggestedBudgetUsd"]
    for bad in (35, "all", True):
        code, err = js("POST", "/api/ui/run/start", {"key": KEY, "kind": "produce", "budget": 9, "beats": bad})
        assert code == 400 and "story" in err["error"], (bad, err)
    code, out = js("POST", "/api/ui/run/start", {"key": KEY, "kind": "produce", "mode": "fresh-rebuild",
                                                 "budget": 30, "beats": "story"})
    assert code == 200, out
    env = started(run)
    assert env["PAPERWING_BEATS"] == "story" and "beats from the story text" in env["NOTE"]


def test_the_render_is_a_run_that_needs_every_clip(studio, bucket):
    h, run = site(studio)
    js = h["json"]
    h["login"]()
    draft_change(h, lambda film: film["scenes"][1].pop("videoClipUrl"))
    code, err = js("POST", "/api/ui/run/start", {"key": KEY, "kind": "export"})
    assert code == 400 and "beat 2 has none" in err["error"], err
    assert bucket["st"].latest_number("films", KEY) == 1 and not [c for c in run.calls if c[0] == "POST"]
    assert js("POST", "/api/ui/discard", {"key": KEY})[0] == 200
    code, out = js("POST", "/api/ui/run/start", {"key": KEY, "kind": "export", "budget": 99, "mode": "fresh-rebuild"})
    assert code == 200, out
    env = started(run)
    assert env["EXPORT_ONLY"] == "true" and env["BUDGET_USD"] == "" and env["MODE"] == "" and env["FILM"] == KEY
    assert env["PAPERWING_REVIEW"] == "" and out["run"]["exportOnly"] is True


# ---------------------------------------------------------------------------------------------- progress, stop
def test_progress_comes_from_the_runs_checkpoint_and_its_log(studio, bucket, monkeypatch):
    monkeypatch.setattr(R, "_logs", {})
    h, run = site(studio)
    js = h["json"]
    h["login"]()
    code, st = js("GET", f"/api/ui/run?key={KEY}")
    assert code == 200 and st == {"key": KEY, "latest": 1, "run": None, "active": False}
    run.add("r-other", {"FILM": "pw_red_r3", "AREA": "films", "BUDGET_USD": "3.00"}, running=1)  # another film's
    run.add("r-dry", {"FILM": KEY, "AREA": "films", "DRY_RUN": "true"}, running=1)  # saves nothing
    assert js("GET", f"/api/ui/run?key={KEY}")[1]["run"] is None
    run.add("r-going", {"FILM": KEY, "AREA": "films", "BUDGET_USD": "4.50"}, started="2026-12-09T10:00:00Z", running=1)
    run.logs["r-going"] = ["starting", "", "beat 1: keyframe", "beat 1: clip"]
    h["app"]._cloud_runs = None
    st = js("GET", f"/api/ui/run?key={KEY}")[1]
    assert st["active"] and st["run"]["execution"] == "r-going" and "progress" not in st
    assert st["log"] == ["starting", "beat 1: keyframe", "beat 1: clip"]
    v1 = bucket["st"].record("films", KEY)
    kf = v1["files"]["media/kf-1.jpg"]
    checkpoint(bucket["st"], 1, "1 clip", {"title": "Fake Story", "scenes": [
        {"keyframeImage": "media/kf-1.jpg", "videoClipUrl": "media/c.mp4"}]}, 0.73,
        by="Cloud Run execution r-going", files={"media/kf-1.jpg": kf})
    h["app"]._cloud_runs = None
    st = js("GET", f"/api/ui/run?key={KEY}")[1]
    # what this run spent (the film had spent $3.25 before it), not the film's total, beside the run's budget
    assert st["progress"]["what"] == "1 clip" and st["progress"]["base"] == 1
    assert st["progress"]["spentUsd"] == 0.73 and st["progress"]["filmSpentUsd"] == 3.98
    # the film as the run has it, with links, so every screen can show it: a file the run has uploaded is a link,
    # one it has not uploaded yet is null, as one not made
    scene = st["progress"]["project"]["scenes"][0]
    assert signed(scene["keyframeImage"], kf["object"]) and scene["videoClipUrl"] is None

    # the view password follows progress but stops nothing
    hv, _ = site(studio, STUDIO_VIEW_PASSWORD="view-pass")
    hv["login"]("view-pass")
    hv["app"]._cloud = h["app"]._cloud
    assert hv["json"]("GET", f"/api/ui/run?key={KEY}")[1]["run"]["execution"] == "r-going"
    assert hv["json"]("POST", "/api/ui/run/cancel", {"key": KEY, "execution": "r-going"})[0] == 403

    assert js("POST", "/api/ui/run/cancel", {"key": KEY, "execution": "r-other"})[0] == 404  # not this film's
    assert js("POST", "/api/ui/run/cancel", {"key": KEY, "execution": "nope"})[0] == 404
    code, out = js("POST", "/api/ui/run/cancel", {"key": KEY, "execution": "r-going"})
    assert code == 200 and out["run"]["status"] == "completed" and out["run"]["conclusion"] == "cancelled", out
    st = js("GET", f"/api/ui/run?key={KEY}")[1]
    assert st["active"] is False and st["run"]["execution"] == "r-going" and "progress" not in st
    # its checkpoint stays open (the next run carries on from it), but a stopped run no longer holds the film
    assert bucket["st"].working(bucket["st"].checkpoint_object("films", KEY))[0]["state"] == "open"
    assert h["app"].run_before_save(KEY) is None
    code, out = js("POST", "/api/ui/run/start", {"key": KEY, "kind": "produce", "budget": 2})
    assert code == 200 and started(run)["FILM"] == KEY, out


def test_an_open_checkpoint_of_a_run_started_elsewhere_holds_the_film(studio, bucket):
    h, run = site(studio)
    h["login"]()
    checkpoint(bucket["st"], 1, "1 clip", {"title": "Fake Story", "scenes": []}, 0.73)  # e.g. a local make
    assert h["app"].run_before_save(KEY)["id"] == "checkpoint"
    assert h["json"]("POST", "/api/ui/run/start", {"key": KEY, "kind": "produce", "budget": 2})[0] == 409
    # one that names an execution Cloud Run does not list (older than its newest 50) holds it too, until the time limit
    checkpoint(bucket["st"], 1, "1 clip", {"title": "Fake Story", "scenes": []}, 0.73, by="Cloud Run execution r-gone")
    assert h["app"].run_before_save(KEY)["id"] == "checkpoint"


# ---------------------------------------------------------------------------------------------- who may spend
def test_only_the_studio_password_spends(studio, bucket, monkeypatch):
    monkeypatch.setenv("PAPERWING_SERVICE_URL", "https://paperwing-api-1.us-east1.run.app")
    h, run = site(studio, STUDIO_VIEW_PASSWORD="view-pass")
    js = h["json"]
    h["login"]("view-pass")
    assert js("POST", "/api/ui/run/estimate", {"key": KEY})[0] == 200  # seeing the price costs nothing
    for path, body in (("/api/ui/run/start", {"kind": "produce", "budget": 3}), ("/api/ui/run/start", {"kind": "export"}),
                       ("/api/ui/ticket", {}), ("/api/ui/fix-budget", {"capUsd": 20})):
        code, err = js("POST", path, {"key": KEY, **body})
        assert code == 403, (path, code, err)
    assert js("POST", "/api/ui/fix-budget", {"key": KEY})[0] == 200
    assert not [c for c in run.calls if c[0] == "POST"]
    # signed out: nothing at all
    h["call"]("POST", "/api/logout", {})
    assert js("POST", "/api/ui/run/estimate", {"key": KEY})[0] == 401
    assert js("GET", f"/api/ui/run?key={KEY}")[0] == 401


def test_a_golden_master_starts_nothing(studio, bucket, monkeypatch):
    monkeypatch.setenv("PAPERWING_SERVICE_URL", "https://paperwing-api-1.us-east1.run.app")
    h, run = site(studio)
    js = h["json"]
    h["login"]()
    assert js("POST", "/api/ui/lock", {"key": KEY, "locked": True})[0] == 200
    for path, body in (("/api/ui/run/start", {"kind": "produce", "budget": 3}), ("/api/ui/run/start", {"kind": "export"}),
                       ("/api/ui/ticket", {})):
        code, err = js("POST", path, {"key": KEY, **body})
        assert code == 409 and err.get("locked") is True, (path, err)
    assert not [c for c in run.calls if c[0] == "POST"]


# ---------------------------------------------------------------------------------------------- tickets, fix budget
def test_a_ticket_names_one_film_and_is_signed_by_the_sites_account(studio, bucket, monkeypatch):
    monkeypatch.delenv("PAPERWING_SERVICE_URL", raising=False)
    h, run = site(studio)
    js = h["json"]
    h["login"]()
    code, err = js("POST", "/api/ui/ticket", {"key": KEY})
    assert code == 503 and "not set up" in err["error"]
    monkeypatch.setenv("PAPERWING_SERVICE_URL", "https://paperwing-api-1.us-east1.run.app/")
    before = int(time.time())
    code, t = js("POST", "/api/ui/ticket", {"key": KEY})
    assert code == 200 and t["url"] == "https://paperwing-api-1.us-east1.run.app", t
    head, body, sig = t["token"].split(".")
    claims = json.loads(ticket.unb64url(body))
    assert claims["iss"] == SA and claims["aud"] == ticket.AUDIENCE and claims["role"] == "edit"
    assert (claims["area"], claims["film"]) == ("films", KEY) and claims["exp"] == t["expires"]
    assert before <= claims["iat"] and claims["exp"] - claims["iat"] == ticket.LIFETIME
    assert ticket.unb64url(sig) == hashlib.sha256(f"{head}.{body}".encode()).digest()  # tests/gcs_fake.py's signBlob
    assert t["budget"]["capUsd"] == fixes.DEFAULT_CAP and t["budget"]["spentUsd"] == 0
    assert js("POST", "/api/ui/ticket", {"key": "exp~tortoise-try"})[0] == 400  # an experiment is not edited here
    assert js("POST", "/api/ui/ticket", {"key": "pw_nothing"})[0] == 404


def test_the_service_address_comes_from_the_settings():
    cfg = {"projectNumber": "720381184131", "cloudRun": {"service": "paperwing-api", "region": "us-east1"}}
    assert R.service_url(cfg) == "https://paperwing-api-720381184131.us-east1.run.app"
    assert R.service_url({"projectNumber": "1", "cloudRun": {"region": "us-east1"}}) is None


def test_the_fix_budget_is_read_by_anyone_signed_in_and_set_by_the_studio(studio, bucket):
    h, run = site(studio)
    js = h["json"]
    h["login"]()
    code, b = js("POST", "/api/ui/fix-budget", {"key": KEY})
    assert code == 200 and b["budget"]["capUsd"] == fixes.DEFAULT_CAP and b["budget"]["fixes"] == 0
    for bad in (-1, fixes.MAX_CAP + 1, "5", True, None):
        assert js("POST", "/api/ui/fix-budget", {"key": KEY, "capUsd": bad})[0] == 400, bad
    code, b = js("POST", "/api/ui/fix-budget", {"key": KEY, "capUsd": 12})
    assert code == 200 and b["budget"]["capUsd"] == 12 and b["budget"]["capBy"] == "studio", b
    led, _ = fixes.read(bucket["st"].b, "films", KEY)
    assert led["capUsd"] == 12
    assert js("POST", "/api/ui/fix-budget", {"key": KEY, "capUsd": 0})[1]["budget"]["leftUsd"] == 0  # fixes off
