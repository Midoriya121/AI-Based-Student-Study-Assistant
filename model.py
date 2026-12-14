"""Step 3: the only module that communicates with Ollama."""
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request

BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b").strip()


def check_config():
    url = urlsplit(BASE_URL)
    if url.scheme not in ("http", "https") or not url.hostname or url.username or url.query or url.fragment:
        raise RuntimeError("Set OLLAMA_BASE_URL to the root URL of your Ollama server.")
    if url.hostname not in ("localhost", "127.0.0.1", "::1"):
        if os.getenv("ALLOW_REMOTE_OLLAMA") != "1" or url.scheme != "https":
            raise RuntimeError("Remote Ollama requires explicit opt-in and HTTPS.")
    if not MODEL or "cloud" in MODEL.lower() or url.hostname.endswith("ollama.com"):
        raise RuntimeError("Choose a locally installed model on your own Ollama server.")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


# Keep requests direct, even if the operating system has a proxy configured.
client = build_opener(ProxyHandler({}), NoRedirect())


def request_json(path, payload=None):
    check_config()
    body = json.dumps(payload).encode() if payload else None
    req = Request(BASE_URL + path, body, {"Content-Type": "application/json"})
    try:
        with client.open(req, timeout=180 if body else 4) as response:
            return json.load(response)
    except HTTPError as error:
        if error.code == 404:
            raise RuntimeError(f"Check your Ollama address and run ollama pull {MODEL}.") from error
        raise RuntimeError(f"Ollama returned HTTP {error.code}. Check the Ollama log.") from error
    except TimeoutError as error:
        raise RuntimeError("Ollama timed out. Try a smaller model.") from error
    except (URLError, OSError) as error:
        raise RuntimeError("Cannot reach Ollama. Start Ollama and check the connection.") from error
    except ValueError as error:
        raise RuntimeError("The server did not return valid Ollama JSON.") from error


def status():
    local = urlsplit(BASE_URL).hostname in ("localhost", "127.0.0.1", "::1")
    try:
        models = request_json("/api/tags")["models"]
        names = {item["name"] for item in models if not item.get("remote_model")}
        ready = MODEL in names or MODEL + ":latest" in names
        detail = "Ready" if ready else f"Install the model with ollama pull {MODEL}"
    except RuntimeError as error:
        ready, detail = False, str(error)
    except (KeyError, TypeError, AttributeError):
        ready, detail = False, "Unexpected model list. Check the server address."
    return dict(ready=ready, detail=detail, model=MODEL, local=local)


def chat(system, prompt, schema=None):
    payload = {
        "model": MODEL,
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": prompt}],
        "stream": False,
        "options": {"temperature": 0.15, "num_ctx": 8192, "num_predict": 1600},
    }
    if schema:
        payload["format"] = schema
    reply = request_json("/api/chat", payload)
    try:
        if reply.get("done_reason") == "length":
            raise RuntimeError("The model ran out of space. Try a shorter passage or another model.")
        answer = reply["message"]["content"].strip()
        if answer:
            return answer
    except (KeyError, TypeError, AttributeError):
        pass
    raise RuntimeError("Ollama returned an empty or unexpected answer. Please retry.")
