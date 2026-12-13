# storyvid: painted-paper picture-book films

Paperwing Animation Studios' film pipeline. A public-domain story becomes a narrated painted-paper picture-book film.
The Director writes 5–8 beats (Paperwing's), or as many as the story needs (`"beats": "story"`, the long films).
Each beat gets:

- a narrated line;
- a keyframe painted from the cast's sheets;
- one Gemini Omni clip that starts on that keyframe.

Mood music runs under the narration, and the film is exported as Paperwing Studio's Screening Room exports it.

```
manifest (paperwing/runs/*.json: the story, budget_usd, minutes)
   │
   ▼  GitHub Actions (cloud-run.yml) starts ─► Cloud Run job paperwing-run (paperwing/job.py)
   │
   ▼  python -m paperwing make: Paperwing's Auto Produce, ported to Python, the same Gemini requests
      storyboard ─► One-Take narration ─► cast sheets ─► keyframes ─► clips ─► mood cues ─► WebM + MP4
   │
   ▼  every paid file as it lands, and the run as one version at its end
 private Google Cloud Storage bucket: films/<id>, experiments/<id>
   │
   ▼
 https://paperwing-studio.vercel.app/ (behind a sign-in): Paperwing's own screens over the bucket
```

- **How it works:** [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). The bucket and its versions are in
  [docs/STORAGE.md](docs/STORAGE.md), runs in [docs/CLOUD_RUN.md](docs/CLOUD_RUN.md) and the site in
  [docs/VERCEL.md](docs/VERCEL.md).
- **Working in the repo** (commands, rules, spending): [CLAUDE.md](CLAUDE.md).
- **Proposed multi-model pipeline:** [design and execution modes](docs/MULTIMODEL_PIPELINE_DESIGN.md), covering
  image, video, speech, and music routing, including the agent-assisted ChatGPT image handoff and a dramatic film
  mode. The [Tianmu creative brief](docs/TIANMU_CREATIVE_BRIEF.md) defines the film's performance and visual direction.
  Its [screenplay and pilot package](paperwing/runs/tianmu/README.md) contains the Mandarin dramatic draft, English
  captions, and a 90-second pilot shot plan.
  Documentation only; existing production defaults are unchanged.

```bash
pip install -r requirements.txt                  # plus ffmpeg on PATH
python -m pytest -q tests/                       # all offline
python -m paperwing make paperwing/runs/pw_red_r3.json --out /tmp/red --dry-run   # the plan and the estimate
gh workflow run cloud-run.yml -f manifest=paperwing/runs/pw_red_r3.json -f dry_run=false   # a paid run
```

Paid runs happen only on Cloud Run, under each manifest's budget. Stories must be free to use: public-domain tales,
in translations published before 1931 or retold in our own words.
