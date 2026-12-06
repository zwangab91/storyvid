"""Paperwing's own screens over the bucket (paperwing/webapp/paperwing_ui.py): the Library in Paperwing's order with the
caterpillar pilot as Paperwing ships it, a story's versions, an older version opened read-only, and the screens' saves
becoming versions."""
from __future__ import annotations

import json

from paperwing.studio import pilot_projects
from tests.test_paperwing_bucket_fixtures import bucket, studio  # noqa: F401  (pytest fixtures)
from tests.test_webapp_hosted import KEY, PILOT_ART


def stories(js):
    code, body = js("GET", "/api/ui/projects")
    assert code == 200, body
    return body["projects"]


def test_the_library_is_paperwings_pilots_in_order_then_the_other_films(studio):
    s = studio(STUDIO_VIEW_PASSWORD="view-pass")
    js = s["json"]
    assert js("GET", "/api/ui/projects")[0] == 401
    js("POST", "/api/login", {"password": "view-pass"})
    ps = stories(js)
    pilots = [p["id"] for p in pilot_projects()]
    assert [p["id"] for p in ps[:len(pilots)]] == pilots  # no film of a pilot here: each as Paperwing ships it
    assert ps[0]["id"] == "pilot-caterpillar" and ps[0]["storyvidStorage"]["where"] == "template"
    assert ps[0]["coverImage"].startswith("https://raw.githubusercontent.com/")
    film = ps[-1]
    assert film["storyvidFolder"] == KEY
    st = film["storyvidStorage"]
    assert st["key"] == KEY and st["version"] == st["latest"] == 1 and st["readOnly"] and not st["canSave"]
    assert film["scenes"][0]["keyframeImage"].startswith("https://storage.googleapis.com/")


def test_a_save_from_the_screens_is_the_next_version_with_its_files_kept(studio, bucket):
    s = studio()
    js = s["json"]
    s["login"]()
    film = stories(js)[-1]
    assert film["storyvidStorage"]["canSave"]
    film["scenes"][0]["narrationText"] = "The hare laughs, and laughs."
    code, body = js("POST", "/api/ui/save", {"key": KEY, "base": 1, "project": film, "session": "tab-1"})
    assert code == 200 and body["version"] == 2, body
    rec = bucket["st"].record("films", KEY)
    p = json.loads(rec["records"]["project.json"])
    assert p["scenes"][0]["narrationText"] == "The hare laughs, and laughs."
    assert p["scenes"][0]["keyframeImage"] == "media/kf-1.jpg"  # links went back to references
    assert p["referenceSheetImage"] == PILOT_ART and p["id"] == "custom-1"
    assert "storyvidStorage" not in p and "storyvidFolder" not in p
    h = bucket["st"].history("films", KEY)[-1]
    assert h["what"] == "scene 1: words" and h["session"] == "tab-1" and h["by"] == "studio"
    # nothing changed: no new version; a name makes one
    code, body = js("POST", "/api/ui/save", {"key": KEY, "base": 2, "project": film, "session": "tab-1"})
    assert code == 200 and body["changed"] is False and body["version"] == 2
    code, body = js("POST", "/api/ui/save", {"key": KEY, "base": 2, "project": film, "label": "first cut"})
    assert code == 200 and body["version"] == 3
    assert bucket["st"].history("films", KEY)[-1]["label"] == "first cut"


def test_a_stale_save_a_browser_made_file_and_a_viewer_are_refused(studio):
    s = studio(STUDIO_VIEW_PASSWORD="view-pass")
    js = s["json"]
    js("POST", "/api/login", {"password": "view-pass"})
    film = stories(js)[-1]
    code, body = js("POST", "/api/ui/save", {"key": KEY, "base": 1, "project": film})
    assert code in (401, 403)
    s["login"]()
    film["scenes"][1]["motionPrompt"] = "Faster"
    assert js("POST", "/api/ui/save", {"key": KEY, "base": 1, "project": film})[0] == 200
    code, body = js("POST", "/api/ui/save", {"key": KEY, "base": 1, "project": film})
    assert code == 409 and body["latest"] == 2
    film["scenes"][1]["keyframeImage"] = "data:image/png;base64,AAAA"
    code, body = js("POST", "/api/ui/save", {"key": KEY, "base": 2, "project": film})
    assert code == 400 and "browser" in body["error"]


def test_versions_newest_first_with_experiments_and_an_old_one_opens_read_only(studio):
    s = studio()
    js = s["json"]
    s["login"]()
    film = stories(js)[-1]
    film["sourceText"] = "A new telling."
    js("POST", "/api/ui/save", {"key": KEY, "base": 1, "project": film, "session": "s"})
    code, v = js("GET", f"/api/ui/versions?key={KEY}")
    assert code == 200 and v["latest"] == 2
    assert [x["version"] for x in v["versions"]] == [2, 1] and v["versions"][0]["what"] == "story"
    assert [e["film"] for e in v["experiments"]] == ["tortoise-try"]
    assert v["experiments"][0]["note"] == "new motion prompt"
    code, old = js("GET", f"/api/ui/project?key={KEY}&version=1")
    assert code == 200
    st = old["project"]["storyvidStorage"]
    assert st["version"] == 1 and st["latest"] == 2 and st["readOnly"] and not st["canSave"] and st["canEdit"]
    assert old["project"]["sourceText"] != "A new telling."
    code, new = js("GET", f"/api/ui/project?key={KEY}")
    assert new["project"]["storyvidStorage"]["canSave"] and new["project"]["sourceText"] == "A new telling."
    code, exp = js("GET", f"/api/ui/project?key={v['experiments'][0]['key']}")
    assert code == 200 and exp["project"]["storyvidStorage"]["readOnly"]  # promote an experiment; never save into it


def test_the_first_save_of_a_pilot_without_a_film_creates_the_film(studio, bucket):
    s = studio()
    js = s["json"]
    s["login"]()
    cat = stories(js)[0]
    cat["scenes"][0]["narrationText"] = "A little egg on a leaf."
    code, body = js("POST", "/api/ui/save", {"key": None, "base": 0, "project": cat, "session": "t"})
    assert code == 200 and body["created"] and body["version"] == 1, body
    film = body["key"]
    assert film == "pw_very_hungry_caterpillar"
    p = json.loads(bucket["st"].record("films", film)["records"]["project.json"])
    assert p["id"] == "pilot-caterpillar" and p["coverImage"].startswith("/src/assets/images/pilot_caterpillar_")
    assert js("POST", "/api/ui/save", {"key": None, "base": 0, "project": cat})[0] == 409
    ps = stories(js)
    assert ps[0]["storyvidFolder"] == film and ps[0]["storyvidStorage"]["where"] == "bucket"
