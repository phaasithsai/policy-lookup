"""Vercel WSGI adapter for the same Flask routes used by the local server."""
import os
import sys
from pathlib import Path
from urllib.parse import parse_qs

os.environ["POLICY_COMPACT"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ml"))
from desk import lookup, report
from service import create_app

paths = {p.rsplit("/", 1)[1]: p for p in
         ("/api/lookup", "/api/report", "/api/case", "/healthz", "/extension.zip")}
hosts = {os.environ.get("VERCEL_URL"), os.environ.get("VERCEL_BRANCH_URL")}
if os.environ.get("VERCEL_ENV") == "production":
    hosts.add(os.environ.get("VERCEL_PROJECT_PRODUCTION_URL"))
app = create_app(lookup, report, deployment_hosts=hosts - {None, ""})
serve = app.wsgi_app

def dispatch(environ, start_response):
    path = environ.get("PATH_INFO")
    if path in ("/api/policy", "/api/policy.py"):
        key = parse_qs(environ.get("QUERY_STRING", "")).get("endpoint", [""])[0]
        path = paths.get(key)
    if path not in paths.values():
        start_response("404 Not Found", [("Content-Type", "text/plain")])
        return [b"Not found"]
    environ["PATH_INFO"] = path
    environ["wsgi.url_scheme"] = "https"
    return serve(environ, start_response)

app.wsgi_app = dispatch
