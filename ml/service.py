"""Production WSGI entry for Policy Lookup."""
import io
import gzip
import zlib
import os
import json
from urllib.parse import urlsplit
import sys
import zipfile
from pathlib import Path
from threading import BoundedSemaphore

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web/out'
vendor = ROOT / 'ml/vendor'
if vendor.is_dir():
    sys.path.insert(0, str(vendor))

from flask import Flask, abort, jsonify, request, send_file, send_from_directory
from werkzeug.exceptions import HTTPException
from case_files import MAX_BYTES, read_case


def create_app(lookup, report, *, deployment_hosts=None):
    app = Flask('policy_lookup', static_folder=None)
    app.config.update(MAX_CONTENT_LENGTH=12_000_000)
    file_slots = BoundedSemaphore(2)
    match_slots = BoundedSemaphore(2)
    public = os.environ.get('PUBLIC_ORIGIN', '').rstrip('/')
    parsed = urlsplit(public)
    if public and (parsed.scheme != 'https' or not parsed.hostname or parsed.username or
                   parsed.path or parsed.query or parsed.fragment):
        raise ValueError('PUBLIC_ORIGIN must be a single HTTPS origin')
    hosts = {parsed.netloc} if public else {'localhost:3000', '127.0.0.1:3000'}

    if deployment_hosts is not None:
        hosts = set(deployment_hosts) | ({parsed.netloc} if public else set())

    @app.before_request
    def protect():
        if request.path == '/healthz':
            return
        if request.host not in hosts:
            abort(403)
        if request.method == 'POST':
            origin = request.host_url.rstrip('/') if deployment_hosts is not None else (public or request.host_url.rstrip('/'))
            if request.headers.get('Origin', origin) != origin:
                abort(403)
            if request.headers.get('Sec-Fetch-Site') == 'cross-site':
                abort(403)

    @app.after_request
    def headers(response):
        response.headers['Cache-Control'] = ('public, max-age=31536000, immutable'
                                             if request.path.startswith('/_next/static/') and response.status_code == 200
                                             else 'no-store')
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=()'
        response.headers['Content-Security-Policy'] = (
            "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
            "style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; connect-src 'self'; form-action 'self'")
        return response

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify(error={400: 'Invalid request.', 403: 'Request not allowed.',
                              413: 'Upload exceeds the size limit.', 415: 'Unsupported upload format.',
                              429: 'The service is busy. Try again shortly.'}.get(error.code, error.name)), error.code

    @app.errorhandler(Exception)
    def internal_error(error):
        app.logger.error('Request failed (%s)', type(error).__name__)
        return jsonify(error='Unable to process this request. Try again.'), 500

    @app.get('/healthz')
    def health():
        ready = deployment_hosts is not None or (WEB / 'index.html').is_file()
        return jsonify(status='ready' if ready else 'missing frontend'), 200 if ready else 503

    def unpack(limit):
        data = request.get_data(cache=False)
        if request.headers.get("X-Policy-Compression") == "gzip":
            try:
                with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
                    data = stream.read(limit + 1)
            except (OSError, EOFError, ValueError, zlib.error):
                abort(400)
        if len(data) > limit:
            abort(413)
        return data

    @app.post('/api/case')
    def upload():
        if request.mimetype != 'application/octet-stream':
            abort(415)
        if not request.content_length or request.content_length > MAX_BYTES:
            abort(413 if request.content_length else 400)
        if not file_slots.acquire(blocking=False):
            abort(429)
        try:
            data = unpack(MAX_BYTES)
            ext = request.headers.get('X-Case-Type', '').lower()
            try:
                return jsonify(read_case(data, ext))
            except ValueError as error:
                return jsonify(error=str(error)[:200]), 400
            except Exception:
                return jsonify(error='Unable to read this case. Try a clear screenshot or text export.'), 422
        finally:
            file_slots.release()

    @app.post('/api/report')
    @app.post('/api/lookup')
    def analyze():
        if not request.is_json:
            abort(415)
        if not match_slots.acquire(blocking=False):
            abort(429)
        try:
            try:
                body = json.loads(unpack(12_000_000))
            except (ValueError, RecursionError):
                abort(400)
            if not isinstance(body, dict):
                abort(400)
            policies = body.get('policies')
            result = report(policies) if request.path == '/api/report' else lookup(body.get('text'), policies)
            response = jsonify(result)
            if response.content_length > 3_900_000 and 'gzip' in request.accept_encodings:
                compressed = gzip.compress(response.get_data(), compresslevel=3)
                response.set_data(compressed)
                response.headers['Content-Encoding'] = 'gzip'
                response.headers['Vary'] = 'Accept-Encoding'
            return response
        except ValueError as error:
            return jsonify(error=str(error)[:200]), 400
        finally:
            match_slots.release()

    @app.get('/extension.zip')
    def extension():
        data = io.BytesIO()
        with zipfile.ZipFile(data, 'w', zipfile.ZIP_DEFLATED) as archive:
            origin = request.host_url.rstrip('/') if deployment_hosts is not None else (public or request.host_url.rstrip('/'))
            folder = ROOT / 'browser-tools'
            manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf8'))
            host = urlsplit(origin)
            manifest['host_permissions'] = [f'{host.scheme}://{host.hostname}/*']
            archive.writestr('manifest.json', json.dumps(manifest))
            for name in manifest['icons'].values():
                archive.write(folder / name, name)
            code = (folder / 'worker.js').read_text(encoding='utf8')
            archive.writestr('worker.js', code.replace('"http://localhost:3000"', json.dumps(origin), 1))
        data.seek(0)
        return send_file(data, mimetype='application/zip', as_attachment=True, download_name='Policy-Lookup.zip')

    @app.get('/')
    @app.get('/<path:path>')
    def front(path='index.html'):
        assets = {'parser.js': 'app/js/document-parser.js', 'zip.js': 'app/lib/jszip.min.js',
                  }
        if path in assets:
            return send_file(ROOT / assets[path], mimetype='text/javascript')
        return send_from_directory(WEB, path)

    return app


def run(lookup, report):
    from waitress import serve
    if not (WEB / 'index.html').is_file():
        raise SystemExit('Run npm run build first.')
    print('Policy Lookup at http://localhost:3000', flush=True)
    serve(create_app(lookup, report), host='0.0.0.0' if os.getenv('PUBLIC_ORIGIN') else '127.0.0.1',
          port=int(os.getenv('PORT', '3000')), threads=6,
          inbuf_overflow=13000000, outbuf_overflow=64000000,
          max_request_body_size=12_000_001, max_request_header_size=32768,
          channel_timeout=45, connection_limit=64, expose_tracebacks=False)
