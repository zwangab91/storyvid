"""Vercel function: Paperwing Studio's hosted API (paperwing/webapp/hosted.py).

vercel.json rewrites every /api/<path> (and /classic/api/<path>) request here; the pages themselves (Paperwing's
screens from paperwing/ui at /, the classic studio from paperwing/webapp/static at /classic/) are served by Vercel.
Its dependencies are api/requirements.txt (requests only), not the repository's requirements.txt.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from paperwing.webapp.hosted import HostedHandler  # noqa: E402


class handler(HostedHandler):  # Vercel's Python runtime serves a BaseHTTPRequestHandler subclass named `handler`
    pass
