#!/usr/bin/env python3
"""
Proxy server for CRM Admin Dashboard.
Serves static files and proxies /api/chat to any OpenAI-compatible LLM API.

Local dev  → set LLM_URL=http://localhost:11434  (Ollama)
Production → set LLM_URL=https://api.groq.com/openai  + LLM_API_KEY (Groq free tier)

Usage:
  python3 server.py          # reads config from .env
"""

import json
import os
import urllib.request
import urllib.error
from http.server import HTTPServer, SimpleHTTPRequestHandler

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    _env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env')
    if os.path.exists(_env_path):
        with open(_env_path) as _f:
            for _line in _f:
                _line = _line.strip()
                if _line and not _line.startswith('#') and '=' in _line:
                    _k, _v = _line.split('=', 1)
                    os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))

# LLM backend config
LLM_URL     = os.environ.get('LLM_URL', 'http://localhost:11434')   # Ollama by default locally
LLM_API_KEY = os.environ.get('LLM_API_KEY', '')                     # Required for Groq/cloud APIs
LLM_MODEL   = os.environ.get('LLM_MODEL', 'llama3.2')               # Model to use

BIND = os.environ.get('BIND', '0.0.0.0')
PORT = int(os.environ.get('PORT', 8080))


class Handler(SimpleHTTPRequestHandler):
    def do_OPTIONS(self):
        self.send_response(200)
        self.end_headers()

    def do_POST(self):
        if self.path == '/api/chat':
            content_length = int(self.headers.get('Content-Length', 0))
            body = json.loads(self.rfile.read(content_length))

            # Always use the server-configured model
            body['model'] = LLM_MODEL

            headers = {
                'Content-Type': 'application/json',
                'User-Agent': 'Mozilla/5.0',
            }
            if LLM_API_KEY:
                headers['Authorization'] = f'Bearer {LLM_API_KEY}'

            req = urllib.request.Request(
                f'{LLM_URL}/v1/chat/completions',
                data=json.dumps(body).encode(),
                headers=headers,
                method='POST'
            )

            try:
                with urllib.request.urlopen(req) as resp:
                    resp_body = resp.read()
                    self.send_response(200)
                    self.send_header('Content-Type', 'application/json')
                    self.end_headers()
                    self.wfile.write(resp_body)
            except urllib.error.HTTPError as e:
                error_body = e.read()
                self.send_response(e.code)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(error_body)
            except urllib.error.URLError as e:
                self.send_response(503)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({'error': f'Cannot reach LLM at {LLM_URL}. Check LLM_URL env var.'}).encode())
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, fmt, *args):
        print(f'[{self.address_string()}] {fmt % args}')


if __name__ == '__main__':
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    server = HTTPServer((BIND, PORT), Handler)
    print(f'Server running at http://{BIND}:{PORT}')
    print(f'LLM URL  : {LLM_URL}')
    print(f'LLM model: {LLM_MODEL}')
    print(f'API key  : {"set" if LLM_API_KEY else "not set (OK for Ollama)"}')
    server.serve_forever()
