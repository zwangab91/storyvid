"""The site's API (the Vercel function api/studio.py, or python -m paperwing studio locally): Paperwing's own screens
over the films in the bucket.

hosted.py         the HTTP handler: sign-in, routes, the run check before a save
paperwing_ui.py   the stories, a film's versions and drafts, Save Version (Paperwing's screens)
cloud_library.py  Paperwing's Drive panel and Drive Library over the bucket
takes.py          a scene's earlier keyframes and clips, from the film's versions
bucket.py         one version of a film in the bucket, as the screens read and save it
model.py          what the site reads from project.json
"""
