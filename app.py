"""Step 5: connect the browser to the Python functions using standard WSGI."""
import json
import os
from pathlib import Path
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIServer, make_server

from documents import extract_pages, sections
import model
from study import generate

ROOT = Path(__file__).parent
FILES = {
    "/": ("static/index.html", "text/html; charset=utf-8"),
    "/style.css": ("static/style.css", "text/css"),
    "/app.js": ("static/app.js", "text/javascript"),
    "/paper.svg": ("static/paper.svg", "image/svg+xml"),
    "/sample.pdf": ("examples/binary-search.pdf", "application/pdf"),
}
MAX_UPLOAD = 10 * 1024 * 1024


def api(path, body):
    if path == "/api/read":
        pages = extract_pages(body)
        return {"parts": sections(pages), "pages": len(pages), "empty": pages.count("")}
    try:
        data = json.loads(body)
    except ValueError as error:
        raise ValueError("Invalid study request.") from error
    if not isinstance(data, dict) or not isinstance(data.get("task"), str):
        raise ValueError("Choose a study tool.")
    return generate(data["task"], data.get("parts"), data.get("question", ""))


def application(env, start_response):
    path, method = env["PATH_INFO"], env["REQUEST_METHOD"]
    status = "200 OK"
    mime = "application/json"
    try:
        if method == "GET" and path in FILES:
            name, mime = FILES[path]
            result = (ROOT / name).read_bytes()
        elif method == "GET" and path == "/api/status":
            result = model.status()
        elif method == "POST" and path in ("/api/read", "/api/study"):
            # Browser requests need this custom header. Cross-site forms cannot add it.
            if env.get("HTTP_X_FOLIO") != "1":
                raise ValueError("Open the app in your browser to upload a PDF.")
            size = int(env.get("CONTENT_LENGTH") or 0)
            limit = MAX_UPLOAD if path == "/api/read" else 1_000_000
            if not 0 < size <= limit:
                raise ValueError("Empty or oversized request. The PDF limit is 10 MB.")
            result = api(path, env["wsgi.input"].read(size))
        else:
            status, result = "404 Not Found", {"error": "Page not found."}
    except ValueError as error:
        status, result = "400 Bad Request", {"error": str(error)}
    except RuntimeError as error:
        status, result = "502 Bad Gateway", {"error": str(error)}

    if isinstance(result, dict):
        result = json.dumps(result, ensure_ascii=False).encode()
    start_response(status, [
        ("Content-Type", mime), ("Cache-Control", "no-store"),
        ("X-Content-Type-Options", "nosniff"),
        ("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'"),
    ])
    return [result]


class LabServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    with make_server("127.0.0.1", port, application, server_class=LabServer) as server:
        print(f"Open http://127.0.0.1:{port} in your browser. Press Ctrl+C to stop.", flush=True)
        server.serve_forever()
