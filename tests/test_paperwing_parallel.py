"""studio.run's `parallel` (the manifest's "parallel", PAPERWING_PARALLEL): independent paid steps at the same time.

Off (absent, 0 or 1), a run sends Paperwing's requests in Paperwing's order from one thread. On, it must send the
same requests (compared body by body, in any order) and end with the same project, only sooner: the sheets after the
anchor together, each clip as soon as its own keyframe is drawn, the cues beside the keyframes; and a budget stop
must count the calls in flight. Offline, against tests/paperwing_fake.py.
"""
import base64
import json
import os
import re
import shutil
import sys
import threading
import time

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from paperwing import cinema, genai, manifest as M  # noqa: E402
from paperwing import studio as S  # noqa: E402
from paperwing.genai import Client, Ledger, StopRun  # noqa: E402
from paperwing.measure import compute_target_video_duration_sec  # noqa: E402
from paperwing.studio import Studio, custom_project, run  # noqa: E402
from paperwing_fake import FakeGemini  # noqa: E402

NOW = 1795000000000  # every id and stamp the studio makes from the clock, so two runs can be compared
STORY = ("Once a quick brown hare laughed at a slow green tortoise. The tortoise only smiled. "
         "She said they should race to the old oak. The hare agreed at once. The animals gathered at dawn. "
         "The fox waved a red leaf to start. The hare shot ahead like an arrow. The tortoise walked on, step by step.")
LINES = ["The hare ran to the oak.", "The tortoise walked on slowly.", "The fox waved a red leaf.",
         "The hare fell asleep in the shade.", "The tortoise passed him by."]
CAST = [{"id": "hare", "name": "Hare", "role": "Boaster", "description": "A brown hare."},
        {"id": "tortoise", "name": "Tortoise", "role": "Hero", "description": "A green tortoise."},
        {"id": "fox", "name": "Fox", "role": "Starter", "description": "A red fox."},
        {"id": "owl", "name": "Owl", "role": "Judge", "description": "A grey owl."}]


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch):
    monkeypatch.setattr(S, "now_ms", lambda: NOW)


def quiet(*a, **k):
    pass


def text(body) -> str:
    return json.dumps(body, ensure_ascii=False)


def kind(url, body) -> str:
    if url.endswith("/interactions"):
        return "clip"
    if "streamGenerateContent" in url:
        return "cue"
    if "banana" in url or "image" in url:
        return "sheet" if "visual development reference sheet" in text(body) else "keyframe"
    return "text"


def requests_sent(fake) -> list[tuple[str, str]]:
    return [(c[1], json.dumps(c[2], sort_keys=True)) for c in fake.calls]


class Timed(FakeGemini):
    """Answers like FakeGemini (images seeded by request), after a pause per kind of call; records when each call
    started and ended, and on which thread."""

    def __init__(self, delays=None, **kw):
        kw.setdefault("seed_by_request", True)
        super().__init__(**kw)
        self.delays = delays or {}
        self.spans = []  # (kind, body, start, end, thread name)

    def post(self, url, headers=None, json=None, timeout=None, stream=False):
        t0 = time.monotonic()
        k = kind(url, json)
        time.sleep(self.delays.get(k, 0))
        r = super().post(url, headers=headers, json=json, timeout=timeout, stream=stream)
        with self.lock:
            self.spans.append((k, json, t0, time.monotonic(), threading.current_thread().name))
        return r


def studio(out, fake, lines=LINES, cast=CAST[:2], budget=None, tag=True) -> Studio:
    """A story with its beats already written (no storyboard call): one beat per line, every other beat tagged with the
    whole cast, the last beat somber."""
    ai = Client(api_key="test", ledger=Ledger(os.path.join(str(out), "spend.json"), budget), session=fake, log=quiet)
    p = custom_project("The Tortoise and the Hare", "龟兔赛跑", "en", STORY)
    p["scenes"] = [{"id": f"{p['id']}-b{i + 1}", "index": i + 1, "title": f"Beat {i + 1}", "narrationText": line,
                    "translationText": f"第{i + 1}拍", "visualPrompt": "A hare under a tree",
                    "motionPrompt": "The hare hops left to right", "backgroundTone": "daylight-paper",
                    "musicMood": "somber-tense" if i == len(lines) - 1 else "heroic-warm", "referenceMode": "full",
                    "durationSec": 8, "keyframeStatus": "idle", "videoStatus": "idle", "motionMode": "cutout-2d",
                    "narrationStatus": "idle"} for i, line in enumerate(lines)]
    if cast:
        p["characters"] = [{**c, "referenceSheetStatus": "idle"} for c in cast]
        for i, s in enumerate(p["scenes"]):
            s["characterIds"] = [c["id"] for c in cast] if (i % 2 == 0 or not tag) else []
    p["musicCues"] = {"heroic-warm": {"prompt": "HEROIC", "status": "idle"},
                      "somber-tense": {"prompt": "SOMBER", "status": "idle"}}
    return Studio(p, str(out), ai, log=quiet)


def reopen(src, dst, fake, budget=None, log=quiet) -> Studio:
    shutil.copytree(src, dst)
    ai = Client(api_key="test", ledger=Ledger(os.path.join(str(dst), "spend.json"), budget), session=fake, log=quiet)
    return Studio.open(str(dst), ai, log=log)


def outcome(out) -> dict:
    """The project as a run left it, without what differs by the clock or the order calls were answered in."""
    with open(os.path.join(str(out), "project.json"), encoding="utf-8") as f:
        p = json.loads(re.sub(r"onetake-\d+", "onetake-T", f.read()))  # One-Take tracks are stamped with the time
    p.pop("updatedAt", None)
    for s in p["scenes"]:
        s.pop("videoInteractionId", None)  # the fake numbers interactions by arrival
    return p


def spend(out) -> list:
    with open(os.path.join(str(out), "spend.json"), encoding="utf-8") as f:
        calls = json.load(f)["calls"]
    return sorted((c["model"], c["purpose"], c["usd"], json.dumps(c["tokens"], sort_keys=True)) for c in calls)


def no_generating(p) -> bool:
    flags = [p.get("referenceSheetStatus"), p.get("musicStatus")]
    flags += [c.get("status") for c in (p.get("musicCues") or {}).values()]
    flags += [c.get("referenceSheetStatus") for c in p.get("characters") or []]
    flags += [s.get(k) for s in p["scenes"] for k in ("narrationStatus", "keyframeStatus", "videoStatus")]
    return "generating" not in flags


def overlaps(a, b) -> bool:
    return a[2] < b[3] and b[2] < a[3]


def most_at_once(spans) -> int:
    edges = sorted([(s[2], 1) for s in spans] + [(s[3], -1) for s in spans], key=lambda e: (e[0], e[1]))
    n = best = 0
    for _, d in edges:
        n += d
        best = max(best, n)
    return best


# --------------------------------------------------------------------------- off: Paperwing's order, one thread


def test_off_sends_paperwings_requests_in_paperwings_order_from_one_thread(tmp_path):
    sent = {}
    for name, kw in (("default", {}), ("one", {"parallel": 1}), ("zero", {"parallel": 0})):
        fake = Timed(seed_by_request=False)
        st = Studio(custom_project("The Tortoise and the Hare", "龟兔赛跑", "en", STORY), str(tmp_path / name),
                    Client(api_key="test", ledger=Ledger(), session=fake, log=quiet), log=quiet)
        run(st, **kw)
        sent[name] = requests_sent(fake)
        assert {s[4] for s in fake.spans} == {threading.current_thread().name}  # no worker thread
    assert sent["default"] == sent["one"] == sent["zero"]
    kinds = [kind(u, json.loads(b)) for u, b in sent["default"]]
    order = ["sheet", "keyframe", "clip", "cue"]  # Auto Produce's steps 3-6, each finished before the next starts
    last = {k: max(i for i, x in enumerate(kinds) if x == k) for k in order}
    first = {k: min(i for i, x in enumerate(kinds) if x == k) for k in order}
    assert all(last[a] < first[b] for a, b in zip(order, order[1:]))
    clips = [json.loads(b) for u, b in sent["default"] if u.endswith("/interactions")]
    narr = [s["narrationText"] for s in st.p["scenes"]]
    assert [next(i for i, n in enumerate(narr) if n in text(c)) for c in clips] == list(range(len(narr)))


def test_a_manifest_without_parallel_runs_the_studio_as_it_always_did(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(M, "run_studio", lambda studio, **kw: seen.append(kw))
    monkeypatch.setattr(M, "Client", lambda **kw: Client(session=FakeGemini(), **{**kw, "api_key": "test"}))
    monkeypatch.setattr(cinema, "export_story_film", quiet)
    for var in ("PAPERWING_STAGES", "PAPERWING_MINUTES", "PAPERWING_PARALLEL"):
        monkeypatch.delenv(var, raising=False)
    for i, extra in enumerate(({}, {"parallel": 0}, {"parallel": 1}, {"parallel": 3})):
        mf = tmp_path / f"m{i}.json"
        mf.write_text(json.dumps({"kind": "paperwing", "pilot": "pilot-kuafu", "budget_usd": 9, "minutes": 9, **extra}))
        M.run(str(mf), str(tmp_path / f"out{i}"), log=quiet)
    assert seen == [{"mode": "smart-complete"}] * 3 + [{"mode": "smart-complete", "parallel": 3}]
    monkeypatch.setenv("PAPERWING_PARALLEL", "2")  # the environment overrides the manifest, the command line both
    M.run(str(tmp_path / "m3.json"), str(tmp_path / "out3"), log=quiet)
    M.run(str(tmp_path / "m0.json"), str(tmp_path / "out0"), log=quiet, parallel=5)
    assert seen[-2:] == [{"mode": "smart-complete", "parallel": 2}, {"mode": "smart-complete", "parallel": 5}]


# --------------------------------------------------------------------------- on: the same requests, the same film


def test_a_fresh_rebuild_sends_the_same_requests_and_makes_the_same_film(tmp_path):
    runs = {}
    for par in (1, 4):
        fake = Timed(delays={"clip": 0.05, "keyframe": 0.02})
        out = tmp_path / f"p{par}"
        st = Studio(custom_project("The Tortoise and the Hare", "龟兔赛跑", "en", STORY), str(out),
                    Client(api_key="test", ledger=Ledger(str(out / "spend.json")), session=fake, log=quiet),
                    log=quiet)
        run(st, mode="fresh-rebuild", parallel=par)
        runs[par] = (sorted(requests_sent(fake)), outcome(out), spend(out), fake)
    assert runs[1][0] == runs[4][0]
    assert runs[1][1] == runs[4][1] and runs[1][2] == runs[4][2]
    p = runs[4][1]
    assert all(s.get("videoClipUrl") and s["videoStatus"] == "ready" for s in p["scenes"]) and no_generating(p)
    assert len({s[4] for s in runs[4][3].spans}) > 1  # the clips ran on worker threads


@pytest.mark.parametrize("mode", ["smart-complete", "fresh-rebuild"])
def test_a_resumed_run_sends_the_same_requests_and_makes_the_same_film(tmp_path, mode):
    """A film part-made by a first run (a failed sheet, keyframe, clip and cue; one stale clip), finished by a second
    run one at a time and `parallel` at a time. In the fresh rebuild of the later stages, the first character's sheet
    and beat 2's keyframe fail: the second sheet anchors the rest, and beat 2 is animated from its old keyframe, as
    Auto Produce's clip step does."""
    def first_fail(m, u, b):
        t = text(b)
        return (("A green tortoise." in t and "CHARACTER SPECIFICATION" in t) or ('\\"Beat 3\\"' in t and "banana" in u)
                or (u.endswith("/interactions") and LINES[0] in t) or "SOMBER" in t)
    st = studio(tmp_path / "base", FakeGemini(fail=first_fail), cast=CAST)
    run(st)
    st.update_scene(st.p["scenes"][3]["id"], {"videoRenderedNarrationText": "an older line"})
    base = st.p
    assert not base["scenes"][0].get("videoClipUrl") and not base["scenes"][2].get("keyframeImage")
    if mode == "fresh-rebuild":
        def again_fail(m, u, b):
            t = text(b)
            return ("A brown hare." in t and "CHARACTER SPECIFICATION" in t) or ('\\"Beat 2\\"' in t and "banana" in u)
        stages = ("sheets", "keyframes", "videos", "music")
    else:
        again_fail, stages = None, S.STAGES
    runs = {}
    for par in (1, 4):
        fake = Timed(delays={"clip": 0.05, "sheet": 0.02}, fail=again_fail)
        st = reopen(tmp_path / "base", tmp_path / f"p{par}", fake)
        run(st, stages=stages, mode=mode, parallel=par)
        runs[par] = (sorted(requests_sent(fake)), outcome(tmp_path / f"p{par}"), spend(tmp_path / f"p{par}"), fake)
    assert runs[1][0] == runs[4][0]
    assert runs[1][1] == runs[4][1] and runs[1][2] == runs[4][2]
    p, calls = runs[4][1], runs[4][3].calls
    assert no_generating(p) and all(s.get("videoClipUrl") for s in p["scenes"])
    clips = [c for c in calls if c[1].endswith("/interactions")]
    if mode == "smart-complete":  # beat 1 (no clip), beat 3 (drawn now), beat 4 (stale); the tortoise; the somber cue
        assert sorted(next(i for i, n in enumerate(LINES) if n in text(c[2])) for c in clips) == [0, 2, 3]
        assert sum(kind(c[1], c[2]) == "sheet" for c in calls) == 1
    else:  # every beat, beat 2 from the keyframe it had
        assert len(clips) == len(LINES) and p["scenes"][1]["keyframeStatus"] == "error"
        assert p["scenes"][1]["keyframeImage"] == base["scenes"][1]["keyframeImage"]


def test_sheets_after_the_first_one_drawn_are_drawn_together(tmp_path):
    fail = lambda m, u, b: "A brown hare." in text(b) and "CHARACTER SPECIFICATION" in text(b)  # noqa: E731
    runs = {}
    for par in (1, 4):
        fake = Timed(delays={"sheet": 0.3}, fail=fail)
        st = studio(tmp_path / f"p{par}", fake, cast=CAST)
        run(st, stages=("sheets",), mode="fresh-rebuild", parallel=par)
        runs[par] = (requests_sent(fake), outcome(tmp_path / f"p{par}"), fake)
    assert sorted(runs[1][0]) == sorted(runs[4][0]) and runs[1][1] == runs[4][1]
    spans = runs[4][2].spans
    # the hare's fails, the tortoise's is drawn alone (it is the anchor), then the fox's and the owl's at once
    assert ["A brown hare." in text(s[1]) for s in spans[:2]] == [True, False]
    assert spans[1][3] <= min(s[2] for s in spans[2:]) and overlaps(spans[2], spans[3])
    tortoise = next(c for c in runs[4][1]["characters"] if c["id"] == "tortoise")
    anchored = [s[1] for s in spans[2:]]
    sheet = open(tmp_path / "p4" / tortoise["referenceSheetImage"], "rb").read()
    assert all(base64.b64encode(sheet).decode() in text(b) for b in anchored)


@pytest.mark.parametrize("stages", [("music",), ("keyframes",), ("sheets", "keyframes")])
def test_stages_with_nothing_to_overlap_run_in_paperwings_order(tmp_path, stages):
    seen = {}
    for par in (1, 4):
        fake = Timed()
        st = studio(tmp_path / f"p{par}", fake)
        st.p["characters"][1]["referenceSheetImage"] = "/src/assets/images/pilot_kuafu_collage_1795424786895.jpg"
        run(st, stages=stages, parallel=par)
        seen[par] = requests_sent(fake)
    assert seen[1] == seen[4]


# --------------------------------------------------------------------------- when each clip starts


def test_each_clip_starts_after_its_own_keyframe_and_clips_overlap_keyframes_and_each_other(tmp_path):
    """A fresh rebuild of the pictures and clips of a finished film: every beat already has a keyframe, so a clip that
    started early would send the old one."""
    st = studio(tmp_path / "base", FakeGemini())
    run(st)
    fake = Timed(delays={"keyframe": 0.25, "clip": 0.6})
    st = reopen(tmp_path / "base", tmp_path / "p3", fake)
    t0 = time.monotonic()
    run(st, stages=("keyframes", "videos"), mode="fresh-rebuild", parallel=3)
    wall = time.monotonic() - t0
    kf = {i: s for s in fake.spans if s[0] == "keyframe" for i in range(len(LINES)) if f'\\"Beat {i + 1}\\"' in text(s[1])}
    clips = {i: s for s in fake.spans if s[0] == "clip" for i, n in enumerate(LINES) if n in text(s[1])}
    assert sorted(kf) == sorted(clips) == list(range(len(LINES)))
    for i, s in enumerate(st.p["scenes"]):
        assert clips[i][2] >= kf[i][3]  # asked for once its own keyframe came back
        new = base64.b64encode(open(st.path(s["keyframeImage"]), "rb").read()).decode()
        assert clips[i][1]["input"][0]["data"] == new  # and with that keyframe, not the old one
    assert any(overlaps(c, k) for c in clips.values() for k in kf.values())
    assert any(overlaps(a, b) for a in clips.values() for b in clips.values() if a is not b)
    assert most_at_once(fake.spans) <= 3  # the keyframe being drawn counts as one of the three
    one_at_a_time = sum(s[3] - s[2] for s in fake.spans)
    assert wall < one_at_a_time - 1.0
    assert [s[4] for s in kf.values()] == [threading.current_thread().name] * len(LINES)  # keyframes stay here


def test_clips_and_cues_start_at_once_when_no_keyframe_is_drawn(tmp_path):
    st = studio(tmp_path / "base", FakeGemini())
    run(st, stages=("voices", "sheets", "keyframes"))
    fake = Timed(delays={"clip": 0.5, "cue": 0.5})
    st = reopen(tmp_path / "base", tmp_path / "p8", fake)
    run(st, stages=("videos", "music"), parallel=8)
    assert all(s.get("videoClipUrl") for s in st.p["scenes"])
    first_clips = [s for s in fake.spans if s[0] == "clip"]
    assert len(first_clips) == len(LINES) and most_at_once(first_clips) == len(LINES)
    cues = [s for s in fake.spans if s[0] == "cue"]
    assert len(cues) == 2 and not overlaps(cues[0], cues[1])  # the cues one after another, as step 6 makes them
    assert any(overlaps(c, k) for c in cues for k in first_clips)


# --------------------------------------------------------------------------- stops and failures


class ExactClips(Timed):
    """Clips billed at exactly their estimate (no input tokens), so a test can hold the spend to the budget."""

    def post(self, url, headers=None, json=None, timeout=None, stream=False):
        r = super().post(url, headers=headers, json=json, timeout=timeout, stream=stream)
        if url.endswith("/interactions") and r.status_code == 200:
            r._data["usage"]["total_input_tokens"] = 0
        return r


def test_a_budget_stop_counts_the_clips_in_flight(tmp_path):
    lines = ["The hare ran to the oak."] * 5  # five clips of the same length
    st = studio(tmp_path / "base", FakeGemini(), lines=lines)
    run(st, stages=("voices", "sheets", "keyframes"))
    spent = st.ai.ledger.total
    secs = compute_target_video_duration_sec(st.p["scenes"][0], "auto", "en")
    clip_usd = secs * genai.VIDEO_TOKENS_PER_SEC * 12.0 / 1e6
    budget = round(spent + 2.5 * clip_usd, 4)
    fake = ExactClips(delays={"clip": 0.5})
    st = reopen(tmp_path / "base", tmp_path / "p5", fake, budget=budget)
    with pytest.raises(StopRun, match="in flight|budget"):
        run(st, stages=("videos",), parallel=5)  # all five start together: only two fit
    assert sum(1 for c in fake.calls if c[1].endswith("/interactions")) == 2
    assert st.ai.ledger.total <= budget
    with open(tmp_path / "p5" / "spend.json", encoding="utf-8") as f:
        assert json.load(f)["total_usd"] <= budget
    p = outcome(tmp_path / "p5")
    assert no_generating(p)
    assert sorted(s["videoStatus"] for s in p["scenes"]) == ["idle"] * 3 + ["ready"] * 2
    assert not st.ai.ledger._reserved  # nothing left reserved


def test_a_stop_while_drawing_keyframes_waits_for_the_clips_in_flight(tmp_path):
    st = studio(tmp_path / "base", FakeGemini())
    run(st, stages=("voices", "sheets"))
    fake = Timed(delays={"clip": 0.6, "keyframe": 0.1})
    st = reopen(tmp_path / "base", tmp_path / "p3", fake)
    st.ai.ledger.deadline = time.time() + 0.6  # the time limit falls while the first clips are being made
    with pytest.raises(StopRun, match="time limit"):
        run(st, parallel=3)
    p = outcome(tmp_path / "p3")
    assert no_generating(p)
    started = [s for s in fake.spans if s[0] == "clip"]
    assert started and all(p["scenes"][i]["videoStatus"] == "ready" for i, n in enumerate(LINES)
                           if any(n in text(s[1]) for s in started))  # every clip asked for landed
    assert not any(s.get("videoClipUrl") for s in p["scenes"] if not s.get("keyframeImage"))


def test_a_failed_clip_is_marked_and_the_others_land(tmp_path):
    fail = lambda m, u, b: u.endswith("/interactions") and LINES[1] in text(b)  # noqa: E731
    fake = Timed(delays={"clip": 0.2}, fail=fail)
    st = studio(tmp_path / "p3", fake)
    run(st, parallel=3)
    p = st.p
    assert p["scenes"][1]["videoStatus"] == "error" and "fake failure" in p["scenes"][1]["videoError"]
    assert all(s.get("videoClipUrl") and s["videoStatus"] == "ready" for i, s in enumerate(p["scenes"]) if i != 1)
    assert no_generating(p) and p["musicCues"]["somber-tense"].get("audio")


def test_any_other_error_ends_the_run_after_the_steps_in_flight(tmp_path, monkeypatch):
    """A clip whose file cannot be written ends a one-at-a-time run; with `parallel`, nothing new starts, the clips in
    flight finish and are saved, and the error is raised."""
    real = Studio.media

    def media(self, url, name):
        if name.endswith("-b2") and name.startswith("video-"):
            time.sleep(0.2)
            raise OSError("disk full")
        return real(self, url, name)
    monkeypatch.setattr(Studio, "media", media)
    fake = Timed(delays={"clip": 0.5, "keyframe": 0.05})
    st = studio(tmp_path / "p2", fake)
    with pytest.raises(OSError, match="disk full"):
        run(st, parallel=2)
    p = outcome(tmp_path / "p2")
    assert no_generating(p)
    clipped = [i for i, n in enumerate(LINES) if any(s[0] == "clip" and n in text(s[1]) for s in fake.spans)]
    assert 1 in clipped and len(clipped) < len(LINES)  # the run stopped asking for clips
    assert all(p["scenes"][i].get("videoClipUrl") for i in clipped if i != 1)


# --------------------------------------------------------------------------- the ledger, the client, the option


def test_the_ledger_counts_calls_other_threads_have_in_flight(tmp_path):
    ledger = Ledger(str(tmp_path / "spend.json"), budget_usd=1.5)
    ledger.check(1.0, "a clip")
    ledger.check(1.0, "the same clip, checked again")  # one thread, one call: its own reservation is not counted
    errors = []

    def other():
        try:
            ledger.check(1.0, "another clip")
        except StopRun as e:
            errors.append(str(e))
    t = threading.Thread(target=other)
    t.start()
    t.join()
    assert errors and "$1.00 more in flight" in errors[0]
    ledger.accepted("gemini-omni-1.2-flash", "video (10s)", 1.0)  # recorded: no longer in flight, now spent
    assert ledger.in_flight() == 0 and ledger._reserved == {}
    ledger.release()
    t = threading.Thread(target=other)
    t.start()
    t.join()
    assert len(errors) == 2 and "in flight" not in errors[1]  # spent $1.00 now, and $1.00 more would pass $1.50
    one = Ledger(budget_usd=1.0)
    with pytest.raises(StopRun, match=r"\(spent \$0.00, next about \$1.50\)$"):  # one thread: as it always was
        one.check(1.5, "x")


def test_a_failed_call_gives_back_what_it_reserved():
    ledger = Ledger(budget_usd=10)
    fake = FakeGemini(fail=lambda m, u, b: True)
    ai = Client(api_key="test", ledger=ledger, session=fake, log=quiet)
    with pytest.raises(genai.GeminiError):
        ai.generate_content("gemini-nano-banana-2.1", "a hare", {}, purpose="keyframe")
    with pytest.raises(genai.GeminiError):
        ai.interactions_create({"model": "gemini-omni-1.2-flash", "response_format": {"duration": "8s"}})
    assert ledger._reserved == {} and ledger.records == []


def test_each_thread_gets_its_own_http_session_unless_one_is_given():
    ai = Client(api_key="test", log=quiet)
    mine = ai.http
    theirs = []
    t = threading.Thread(target=lambda: theirs.extend([ai.http, ai.http]))
    t.start()
    t.join()
    assert ai.http is mine and theirs[0] is theirs[1] and theirs[0] is not mine
    fake = FakeGemini()
    shared = Client(api_key="test", session=fake, log=quiet)
    t = threading.Thread(target=lambda: theirs.append(shared.http))
    t.start()
    t.join()
    assert shared.http is fake and theirs[-1] is fake


def test_paperwing_parallel_is_a_whole_number_from_1_to_8(tmp_path, monkeypatch):
    assert M.parallel_from({}, {}) == 1
    assert M.parallel_from({"parallel": 0}, {}) == M.parallel_from({"parallel": 1}, {}) == 1
    assert M.parallel_from({"parallel": 4}, {}) == 4
    assert M.parallel_from({"parallel": 4}, {"PAPERWING_PARALLEL": " 6 "}) == 6
    assert M.parallel_from({"parallel": 4}, {"PAPERWING_PARALLEL": ""}) == 4
    assert M.parallel_from({"parallel": 4}, {"PAPERWING_PARALLEL": "2"}, given=8) == 8
    for bad in ("0", "9", "-1", "2.5", "two", "4x", "²"):
        with pytest.raises(M.ManifestError, match="PAPERWING_PARALLEL must be a whole number from 1 to 8"):
            M.parallel_from({}, {"PAPERWING_PARALLEL": bad})
    for bad in (9, -1, 2.5, "4", True, [2]):
        with pytest.raises(M.ManifestError, match='"parallel" must be a whole number from 0 to 8'):
            M.parallel_from({"parallel": bad}, {})
    for bad in (0, 9):
        with pytest.raises(M.ManifestError, match="--parallel"):
            M.parallel_from({}, {}, given=bad)
    # a bad value is refused before anything is made or paid for, a dry run included
    fake = FakeGemini()
    monkeypatch.setattr(M, "Client", lambda **kw: Client(session=fake, **{**kw, "api_key": "test"}))
    monkeypatch.delenv("PAPERWING_STAGES", raising=False)
    mf = tmp_path / "m.json"
    mf.write_text(json.dumps({"kind": "paperwing", "pilot": "pilot-kuafu", "budget_usd": 9, "minutes": 9}))
    monkeypatch.setenv("PAPERWING_PARALLEL", "12")
    for dry in (True, False):
        with pytest.raises(M.ManifestError, match="PAPERWING_PARALLEL"):
            M.run(str(mf), str(tmp_path / "out"), dry_run=dry, log=quiet)
    monkeypatch.delenv("PAPERWING_PARALLEL")
    mf.write_text(json.dumps({"kind": "paperwing", "pilot": "pilot-kuafu", "budget_usd": 9, "minutes": 9,
                              "parallel": 20}))
    with pytest.raises(M.ManifestError, match='"parallel"'):
        M.load(str(mf))
    assert fake.calls == [] and not os.path.exists(tmp_path / "out" / "spend.json")
    with pytest.raises(ValueError):
        run(studio(tmp_path / "s", fake), stages=(), parallel=-1)


def test_the_command_lines_take_parallel(tmp_path, monkeypatch):
    from paperwing import __main__ as cli
    from storyvid import assets
    with pytest.raises(SystemExit):
        cli.main(["run", str(tmp_path), "--parallel", "9"])
    seen = []
    monkeypatch.setattr(cli, "run", lambda studio, stages, **kw: seen.append(kw))
    monkeypatch.setattr(cli, "Client", lambda **kw: Client(session=FakeGemini(), **{**kw, "api_key": "test"}))
    studio(tmp_path / "proj", FakeGemini())
    cli.main(["run", str(tmp_path / "proj")])
    cli.main(["run", str(tmp_path / "proj"), "--parallel", "4"])
    assert seen == [{"mode": "smart-complete"}, {"mode": "smart-complete", "parallel": 4}]
    images = tmp_path / "images.json"
    images.write_text(json.dumps({"model": "gemini-nano-banana-2.1", "image_size": "1K", "assets": [
        {"id": "a", "prompt": "a hare"}]}))
    with pytest.raises(assets.AssetError, match="Paperwing manifests"):
        assets.run(str(images), str(tmp_path / "img"), dry_run=True, parallel=4)
    got = []
    monkeypatch.setattr(M, "run", lambda *a, **kw: got.append(kw.get("parallel")) or {})
    mf = tmp_path / "pw.json"
    mf.write_text(json.dumps({"kind": "paperwing", "pilot": "pilot-kuafu"}))
    assets.main([str(mf), "--out", str(tmp_path / "pw"), "--dry-run", "--parallel", "3"])
    assets.main([str(mf), "--out", str(tmp_path / "pw"), "--dry-run"])
    assert got == [3, None]
