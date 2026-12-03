"""Paperwing Studio, the web app (`python -m paperwing studio`): every stage of a film on one page, with its knobs.

server.py   the local server and JSON API (standard library only)
model.py    what each stage of a project folder holds, what is out of date, and the whitelisted knobs
jobs.py     background jobs: the free film export and paid stage runs (only with GEMINI_API_KEY)
snapshot.py a static read-only build of the app and the projects' media
static/     the page: index.html, app.css, app.js (no build step)
"""
